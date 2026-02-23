# Copyright (c) Meta Platforms, Inc. and affiliates.
from typing import Optional, Union

import cv2

import numpy as np
import torch

from sam_3d_body.data.transforms import (
    Compose,
    GetBBoxCenterScale,
    TopdownAffine,
    VisionTransformWrapper,
)

from sam_3d_body.data.utils.io import load_image
from sam_3d_body.data.utils.prepare_batch import prepare_batch
from sam_3d_body.utils import recursive_to
from torchvision.transforms import ToTensor


class SAM3DBodyEstimator:
    def __init__(
        self,
        sam_3d_body_model,
        model_cfg,
        human_detector=None,
        human_segmentor=None,
        fov_estimator=None,
    ):
        self.device = sam_3d_body_model.device
        self.model, self.cfg = sam_3d_body_model, model_cfg
        self.detector = human_detector
        self.sam = human_segmentor
        self.fov_estimator = fov_estimator
        self.thresh_wrist_angle = 1.4

        # For mesh visualization
        self.faces = self.model.head_pose.faces.cpu().numpy()

        if self.detector is None:
            print("No human detector is used...")
        if self.sam is None:
            print("Mask-condition inference is not supported...")
        if self.fov_estimator is None:
            print("No FOV estimator... Using the default FOV!")

        self.transform = Compose(
            [
                GetBBoxCenterScale(),
                TopdownAffine(input_size=self.cfg.MODEL.IMAGE_SIZE, use_udp=False),
                VisionTransformWrapper(ToTensor()),
            ]
        )
        self.transform_hand = Compose(
            [
                GetBBoxCenterScale(padding=0.9),
                TopdownAffine(input_size=self.cfg.MODEL.IMAGE_SIZE, use_udp=False),
                VisionTransformWrapper(ToTensor()),
            ]
        )

    @torch.no_grad()
    def process_one_image(
        self,
        img: Union[str, np.ndarray],
        bboxes: Optional[np.ndarray] = None,
        masks: Optional[np.ndarray] = None,
        cam_int: Optional[np.ndarray] = None,
        det_cat_id: int = 0,
        bbox_thr: float = 0.5,
        nms_thr: float = 0.3,
        use_mask: bool = False,
        inference_type: str = "full",
    ):
        """
        Perform model prediction in top-down format: assuming input is a full image.

        Args:
            img: Input image (path or numpy array)
            bboxes: Optional pre-computed bounding boxes
            masks: Optional pre-computed masks (numpy array). If provided, SAM2 will be skipped.
            det_cat_id: Detection category ID
            bbox_thr: Bounding box threshold
            nms_thr: NMS threshold
            inference_type:
                - full: full-body inference with both body and hand decoders
                - body: inference with body decoder only (still full-body output)
                - hand: inference with hand decoder only (only hand output)
        """

        # clear all cached results
        self.batch = None
        self.image_embeddings = None
        self.output = None
        self.prev_prompt = []
        torch.cuda.empty_cache()

        if type(img) == str:
            img = load_image(img, backend="cv2", image_format="bgr")
            image_format = "bgr"
        else:
            print("####### Please make sure the input image is in RGB format")
            image_format = "rgb"
        height, width = img.shape[:2]

        if bboxes is not None:
            boxes = bboxes.reshape(-1, 4)
            self.is_crop = True
        elif self.detector is not None:
            if image_format == "rgb":
                img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
                image_format = "bgr"
            print("Running object detector...")
            boxes = self.detector.run_human_detection(
                img,
                det_cat_id=det_cat_id,
                bbox_thr=bbox_thr,
                nms_thr=nms_thr,
                default_to_full_image=False,
            )
            print("Found boxes:", boxes)
            
            # Log VitDet output
            if hasattr(self, '_pipeline_logger') and self._pipeline_logger.enabled:
                self._pipeline_logger.log_step("vitdet_detector", {
                    'num_detections': len(boxes),
                    'bboxes': boxes.tolist(),
                    'detection_threshold': bbox_thr,
                    'nms_threshold': nms_thr
                }, "VitDet human detection")
            
            self.is_crop = True
        else:
            boxes = np.array([0, 0, width, height]).reshape(1, 4)
            self.is_crop = False

        # If there are no detected humans, don't run prediction
        if len(boxes) == 0:
            return []

        # The following models expect RGB images instead of BGR
        if image_format == "bgr":
            img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

        # Handle masks - either provided externally or generated via SAM2
        masks_score = None
        if masks is not None:
            # Use provided masks - ensure they match the number of detected boxes
            print(f"Using provided masks: {masks.shape}")
            assert (
                bboxes is not None
            ), "Mask-conditioned inference requires bboxes input!"
            masks = masks.reshape(-1, height, width, 1).astype(np.uint8)
            masks_score = np.ones(
                len(masks), dtype=np.float32
            )  # Set high confidence for provided masks
            use_mask = True
        elif use_mask and self.sam is not None:
            print("Running SAM to get mask from bbox...")
            # Generate masks using SAM2
            masks, masks_score = self.sam.run_sam(img, boxes)
            
            # Log SAM output
            if hasattr(self, '_pipeline_logger') and self._pipeline_logger.enabled:
                self._pipeline_logger.log_step("sam2_segmentor", {
                    'num_masks': len(masks) if masks is not None else 0,
                    'masks_shape': masks.shape if masks is not None else None,
                    'masks_scores': masks_score.tolist() if masks_score is not None else None
                }, "SAM 2.1 segmentation")
        else:
            masks, masks_score = None, None

        #################### Construct batch data samples ####################
        batch = prepare_batch(img, self.transform, boxes, masks, masks_score)

        #################### Run model inference on an image ####################
        batch = recursive_to(batch, "cuda")
        self.model._initialize_batch(batch)

        # Handle camera intrinsics
        # - either provided externally or generated via default FOV estimator
        if cam_int is not None:
            print("Using provided camera intrinsics...")
            cam_int = cam_int.to(batch["img"])
            batch["cam_int"] = cam_int.clone()
        elif self.fov_estimator is not None:
            print("Running FOV estimator ...")
            input_image = batch["img_ori"][0].data
            cam_int = self.fov_estimator.get_cam_intrinsics(input_image).to(
                batch["img"]
            )
            batch["cam_int"] = cam_int.clone()
            
            # Log MoGe2 output
            if hasattr(self, '_pipeline_logger') and self._pipeline_logger.enabled:
                intrinsics_np = cam_int.cpu().numpy()[0]  # Remove batch dim
                self._pipeline_logger.log_step("moge2_fov_estimator", {
                    'camera_intrinsics_matrix': intrinsics_np.tolist(),
                    'focal_length_x': float(intrinsics_np[0, 0]),
                    'focal_length_y': float(intrinsics_np[1, 1]),
                    'principal_point_x': float(intrinsics_np[0, 2]),
                    'principal_point_y': float(intrinsics_np[1, 2])
                }, "MoGe2 camera intrinsics")
        else:
            cam_int = batch["cam_int"].clone()

        outputs = self.model.run_inference(
            img,
            batch,
            inference_type=inference_type,
            transform_hand=self.transform_hand,
            thresh_wrist_angle=self.thresh_wrist_angle,
        )
        if inference_type == "full":
            pose_output, batch_lhand, batch_rhand, _, _ = outputs
        else:
            pose_output = outputs

        out = pose_output["mhr"]
        out = recursive_to(out, "cpu")
        out = recursive_to(out, "numpy")
        
        # Log MHR model outputs
        if hasattr(self, '_pipeline_logger') and self._pipeline_logger.enabled:
            mhr_log_data = {
                'num_persons': batch["img"].shape[1],
                'output_keys': list(out.keys()),
                'persons': []
            }
            
            for idx in range(batch["img"].shape[1]):
                person_data = {
                    'person_id': idx + 1,
                    'vertices_shape': list(out["pred_vertices"][idx].shape),
                    'num_vertices': int(out["pred_vertices"][idx].shape[0]),
                    'keypoints_3d_shape': list(out["pred_keypoints_3d"][idx].shape),
                    'num_keypoints': int(out["pred_keypoints_3d"][idx].shape[0]),
                    'joint_coords_shape': list(out["pred_joint_coords"][idx].shape),
                    'num_joints': int(out["pred_joint_coords"][idx].shape[0]),
                    'focal_length': float(out["focal_length"][idx]),
                    'camera_translation': out["pred_cam_t"][idx].tolist(),
                    'global_rotation': out["global_rot"][idx].tolist(),
                    'parameters': {
                        'body_pose_shape': list(out["body_pose"][idx].shape),
                        'hand_pose_shape': list(out["hand"][idx].shape),
                        'scale_params_shape': list(out["scale"][idx].shape),
                        'shape_params_shape': list(out["shape"][idx].shape),
                        'expression_params_shape': list(out["face"][idx].shape),
                    }
                }
                mhr_log_data['persons'].append(person_data)
            
            self._pipeline_logger.log_step("mhr_model_output", mhr_log_data, "MHR parametric body model")
            
            # Save detailed MHR parameters for first person
            if batch["img"].shape[1] > 0:
                detailed_params = {
                    'person_1_parameters': {
                        'body_pose': out["body_pose"][0].tolist(),
                        'hand_pose': out["hand"][0].tolist(),
                        'scale': out["scale"][0].tolist(),
                        'shape': out["shape"][0].tolist(),
                        'face_expression': out["face"][0].tolist(),
                        'global_rotation': out["global_rot"][0].tolist(),
                    },
                    'person_1_outputs': {
                        'keypoints_3d': out["pred_keypoints_3d"][0].tolist(),
                        'keypoints_2d': out["pred_keypoints_2d"][0].tolist(),
                        'camera_translation': out["pred_cam_t"][0].tolist(),
                        'focal_length': float(out["focal_length"][0]),
                    }
                }
                self._pipeline_logger.log_json(
                    detailed_params,
                    "04_mhr_detailed_params.json",
                    "(detailed MHR parameters for person 1)"
                )
        
        all_out = []
        for idx in range(batch["img"].shape[1]):
            all_out.append(
                {
                    "bbox": batch["bbox"][0, idx].cpu().numpy(),
                    "focal_length": out["focal_length"][idx],
                    "pred_keypoints_3d": out["pred_keypoints_3d"][idx],
                    "pred_keypoints_2d": out["pred_keypoints_2d"][idx],
                    "pred_vertices": out["pred_vertices"][idx],
                    "pred_cam_t": out["pred_cam_t"][idx],
                    "pred_pose_raw": out["pred_pose_raw"][idx],
                    "global_rot": out["global_rot"][idx],
                    "body_pose_params": out["body_pose"][idx],
                    "hand_pose_params": out["hand"][idx],
                    "scale_params": out["scale"][idx],
                    "shape_params": out["shape"][idx],
                    "expr_params": out["face"][idx],
                    "mask": masks[idx] if masks is not None else None,
                    "pred_joint_coords": out["pred_joint_coords"][idx],
                    "pred_global_rots": out["joint_global_rots"][idx],
                }
            )

            if inference_type == "full":
                all_out[-1]["lhand_bbox"] = np.array(
                    [
                        (
                            batch_lhand["bbox_center"].flatten(0, 1)[idx][0]
                            - batch_lhand["bbox_scale"].flatten(0, 1)[idx][0] / 2
                        ).item(),
                        (
                            batch_lhand["bbox_center"].flatten(0, 1)[idx][1]
                            - batch_lhand["bbox_scale"].flatten(0, 1)[idx][1] / 2
                        ).item(),
                        (
                            batch_lhand["bbox_center"].flatten(0, 1)[idx][0]
                            + batch_lhand["bbox_scale"].flatten(0, 1)[idx][0] / 2
                        ).item(),
                        (
                            batch_lhand["bbox_center"].flatten(0, 1)[idx][1]
                            + batch_lhand["bbox_scale"].flatten(0, 1)[idx][1] / 2
                        ).item(),
                    ]
                )
                all_out[-1]["rhand_bbox"] = np.array(
                    [
                        (
                            batch_rhand["bbox_center"].flatten(0, 1)[idx][0]
                            - batch_rhand["bbox_scale"].flatten(0, 1)[idx][0] / 2
                        ).item(),
                        (
                            batch_rhand["bbox_center"].flatten(0, 1)[idx][1]
                            - batch_rhand["bbox_scale"].flatten(0, 1)[idx][1] / 2
                        ).item(),
                        (
                            batch_rhand["bbox_center"].flatten(0, 1)[idx][0]
                            + batch_rhand["bbox_scale"].flatten(0, 1)[idx][0] / 2
                        ).item(),
                        (
                            batch_rhand["bbox_center"].flatten(0, 1)[idx][1]
                            + batch_rhand["bbox_scale"].flatten(0, 1)[idx][1] / 2
                        ).item(),
                    ]
                )

        return all_out
