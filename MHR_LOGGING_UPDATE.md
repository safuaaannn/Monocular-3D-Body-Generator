# MHR Logging Update

## What's New

Added comprehensive logging for the **MHR (MakeHuman Research) parametric body model**.

### New Log Files Created

When you run with `PIPELINE_LOGGING=true`, you'll now see:

#### `04_mhr_model_output.json` - Summary
```json
{
  "num_persons": 1,
  "output_keys": ["pred_vertices", "pred_keypoints_3d", "body_pose", ...],
  "persons": [{
    "person_id": 1,
    "vertices_shape": [18439, 3],
    "num_vertices": 18439,
    "keypoints_3d_shape": [70, 3],
    "num_keypoints": 70,
    "joint_coords_shape": [127, 3],
    "num_joints": 127,
    "focal_length": 2560.0,
    "camera_translation": [x, y, z],
    "global_rotation": [rotation matrix],
    "parameters": {
      "body_pose_shape": [63],
      "hand_pose_shape": [90],
      "scale_params_shape": [1],
      "shape_params_shape": [10],
      "expression_params_shape": [50]
    }
  }]
}
```

#### `04_mhr_detailed_params.json` - Full Parameters
```json
{
  "person_1_parameters": {
    "body_pose": [63 values],        // Body pose parameters
    "hand_pose": [90 values],         // Hand pose parameters  
    "scale": [1 value],               // Scale parameter
    "shape": [10 values],             // Shape (body type) parameters
    "face_expression": [50 values],   // Facial expression parameters
    "global_rotation": [3x3 matrix]   // Global rotation
  },
  "person_1_outputs": {
    "keypoints_3d": [[x,y,z], ...],   // 70 3D keypoints
    "keypoints_2d": [[x,y], ...],     // 70 2D projections
    "camera_translation": [x,y,z],    // Camera position
    "focal_length": 2560.0            // Focal length
  }
}
```

### What These Parameters Mean

**MHR Input Parameters:**
- **body_pose (63 params):** Joint angles for body skeleton (21 joints × 3 axis)
- **hand_pose (90 params):** Joint angles for both hands (15 joints per hand × 2 hands × 3 axis)
- **scale (1 param):** Overall body scale
- **shape (10 params):** Body shape variations (body type, proportions)
- **face_expression (50 params):** Facial expression blend shapes

**MHR Outputs:**
-vertices:** 18,439 3D points forming the body mesh
- **keypoints_3d:** 70 MHR70 anatomical landmarks
- **joint_coords:** 127 skeleton joint positions

### Test It

```bash
# Make sure logging is enabled
export PIPELINE_LOGGING=true

# Restart backend
python app.py

# Upload an image

# Check logs
ls pipeline_logs/session_*/
cat pipeline_logs/session_*/04_mhr_model_output.json | jq
cat pipeline_logs/session_*/04_mhr_detailed_params.json | jq
```

### Expected Output

You'll now see these files in your pipeline logs:
```
pipeline_logs/session_<id>/
├── 00_metadata.json
├── 01_input_image.jpg
├── 01_preprocessing.json
├── 02_preprocessed_image.jpg
├── 02_vitdet_detector.json
├── 03_sam3d_output.json
├── 04_mhr_model_output.json     ← NEW!
├── 04_mhr_detailed_params.json  ← NEW!
├── 08_rigging_person_1.json
└── debug_summary.txt
```

The MHR parameters show you exactly what inputs the parametric model used to generate the 3D mesh!
