import math
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Tuple

import numpy as np


class MeasurementError(RuntimeError):
    """Raised when a measurement cannot be derived from the provided rig."""


@dataclass(frozen=True)
class MeasurementMeta:
    key: str
    unit: str
    scales_with_height: bool
    category: str  # e.g. "vertical", "girth", "width", "special", "angle"


MEASUREMENT_META: Dict[str, MeasurementMeta] = {
    "body_height": MeasurementMeta("body_height", "cm", True, "vertical"),
    "eye_height": MeasurementMeta("eye_height", "cm", True, "vertical"),
    "cervicale_height": MeasurementMeta("cervicale_height", "cm", True, "vertical"),
    "waist_height": MeasurementMeta("waist_height", "cm", True, "vertical"),
    "hip_height": MeasurementMeta("hip_height", "cm", True, "vertical"),
    "inside_leg_height": MeasurementMeta("inside_leg_height", "cm", True, "vertical"),
    "knee_height": MeasurementMeta("knee_height", "cm", True, "vertical"),
    "head_girth": MeasurementMeta("head_girth", "cm", True, "girth"),
    "neck_girth": MeasurementMeta("neck_girth", "cm", True, "girth"),
    "bust_girth": MeasurementMeta("bust_girth", "cm", True, "girth"),
    "underbust_girth": MeasurementMeta("underbust_girth", "cm", True, "girth"),
    "waist_girth": MeasurementMeta("waist_girth", "cm", True, "girth"),
    "trouser_waist_girth": MeasurementMeta("trouser_waist_girth", "cm", True, "girth"),
    "seat_girth": MeasurementMeta("seat_girth", "cm", True, "girth"),
    "hip_girth": MeasurementMeta("hip_girth", "cm", True, "girth"),
    "thigh_girth": MeasurementMeta("thigh_girth", "cm", True, "girth"),
    "knee_girth": MeasurementMeta("knee_girth", "cm", True, "girth"),
    "calf_girth": MeasurementMeta("calf_girth", "cm", True, "girth"),
    "ankle_girth": MeasurementMeta("ankle_girth", "cm", True, "girth"),
    "upper_arm_girth": MeasurementMeta("upper_arm_girth", "cm", True, "girth"),
    "wrist_girth": MeasurementMeta("wrist_girth", "cm", True, "girth"),
    "shoulder_width": MeasurementMeta("shoulder_width", "cm", True, "width"),
    "shoulder_breadth_exact": MeasurementMeta("shoulder_breadth_exact", "cm", True, "width"),
    "back_width": MeasurementMeta("back_width", "cm", True, "width"),
    "chest_width": MeasurementMeta("chest_width", "cm", True, "width"),
    "chest_girth": MeasurementMeta("chest_girth", "cm", True, "girth"),
    "shoulder_girth": MeasurementMeta("shoulder_girth", "cm", True, "girth"),
    "arm_length": MeasurementMeta("arm_length", "cm", True, "special"),
    "total_crotch_length": MeasurementMeta("total_crotch_length", "cm", True, "special"),
    "shoulder_slope": MeasurementMeta("shoulder_slope", "deg", False, "angle"),
}


def _vector_map(names: Iterable[str], positions: np.ndarray) -> Dict[str, np.ndarray]:
    mapping: Dict[str, np.ndarray] = {}
    for idx, name in enumerate(names):
        if idx >= positions.shape[0]:
            break
        mapping[name] = positions[idx]
    return mapping


def _keypoint_map(keypoints: Iterable[Dict[str, Iterable[float]]]) -> Dict[str, np.ndarray]:
    mapping: Dict[str, np.ndarray] = {}
    for entry in keypoints:
        name = entry.get("name")
        pos = entry.get("position")
        if name is None or pos is None:
            continue
        arr = np.asarray(pos, dtype=np.float32)
        if arr.shape == (3,):
            mapping[name] = arr
    return mapping


def _average_points(points: Iterable[Optional[np.ndarray]]) -> Optional[np.ndarray]:
    valid = [p for p in points if p is not None]
    if not valid:
        return None
    stacked = np.stack(valid, axis=0)
    return stacked.mean(axis=0)


def _average_values(values: Iterable[Optional[float]]) -> Optional[float]:
    valid: List[float] = []
    for value in values:
        if value is None:
            continue
        try:
            scalar = float(value)
        except (TypeError, ValueError):
            continue
        if math.isnan(scalar):
            continue
        valid.append(scalar)
    if not valid:
        return None
    return sum(valid) / len(valid)


def _coalesce_points(*points: Optional[np.ndarray]) -> Optional[np.ndarray]:
    for point in points:
        if point is not None:
            return point
    return None


def _convex_hull(points: np.ndarray) -> Optional[np.ndarray]:
    """2D convex hull using Andrew's monotone chain algorithm."""
    if points.shape[0] < 3:
        return None

    pts = np.unique(points, axis=0)
    if pts.shape[0] < 3:
        return None

    pts = pts[np.lexsort((pts[:, 1], pts[:, 0]))]

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower: List[np.ndarray] = []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)

    upper: List[np.ndarray] = []
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)

    hull = np.array(lower[:-1] + upper[:-1], dtype=np.float32)
    if hull.shape[0] < 3:
        return None
    return hull


def _perimeter_from_points(points: np.ndarray) -> Optional[float]:
    hull = _convex_hull(points)
    if hull is None:
        return None
    shifted = np.roll(hull, -1, axis=0)
    return float(np.linalg.norm(hull - shifted, axis=1).sum())


def _ellipse_perimeter(a: float, b: float) -> float:
    if a <= 0 or b <= 0:
        return 0.0
    # Ramanujan approximation
    h = ((a - b) ** 2) / ((a + b) ** 2)
    return math.pi * (a + b) * (1 + (3 * h) / (10 + math.sqrt(4 - 3 * h)))


def _section_points(
    vertices: np.ndarray,
    target_y: float,
    thickness: float,
    x_bounds: Optional[Tuple[float, float]] = None,
) -> np.ndarray:
    mask = np.abs(vertices[:, 1] - target_y) <= thickness
    if x_bounds is not None:
        mask &= (vertices[:, 0] >= x_bounds[0]) & (vertices[:, 0] <= x_bounds[1])
    return vertices[mask]


def _section_circumference(
    vertices: np.ndarray,
    target_y: float,
    base_thickness: float = 0.015,
    x_bounds: Optional[Tuple[float, float]] = None,
) -> Optional[float]:
    """Approximate circumference of a horizontal body slice."""
    thickness = base_thickness
    for _ in range(3):
        slice_vertices = _section_points(vertices, target_y, thickness, x_bounds)
        if slice_vertices.shape[0] >= 12:
            # Use XZ projection
            girth = _perimeter_from_points(slice_vertices[:, [0, 2]])
            if girth:
                return girth
        thickness *= 1.5

    # Fallback to ellipse approximation with bounding box
    slice_vertices = _section_points(vertices, target_y, thickness, x_bounds)
    if slice_vertices.shape[0] < 4:
        return None
    width = float(slice_vertices[:, 0].max() - slice_vertices[:, 0].min())
    depth = float(slice_vertices[:, 2].max() - slice_vertices[:, 2].min())
    a = max(width, depth) / 2
    b = min(width, depth) / 2
    if a <= 0 or b <= 0:
        return None
    return _ellipse_perimeter(a, b)


def _arm_center_at_y(
    shoulder: np.ndarray,
    elbow: np.ndarray,
    target_y: float,
) -> Optional[np.ndarray]:
    """Interpolate along the arm bone (shoulder→elbow) to find the arm
    center XZ position at height target_y. Returns None if target_y is
    outside the shoulder–elbow segment."""
    dy = elbow[1] - shoulder[1]
    if abs(dy) < 1e-6:
        return None
    t = (target_y - shoulder[1]) / dy
    if not (0.0 <= t <= 1.0):
        return None
    return shoulder + t * (elbow - shoulder)


def _torso_girth(
    vertices: np.ndarray,
    target_y: float,
    base_thickness: float = 0.015,
    x_bounds: Optional[Tuple[float, float]] = None,
    arm_exclusion_centers: Optional[List[np.ndarray]] = None,
    arm_radius: float = 0.12,
) -> Optional[float]:
    """Circumference of a horizontal torso slice with per-arm exclusion.
    Vertices within arm_radius of any arm_exclusion_center (in XZ) are
    removed before computing the convex-hull perimeter."""
    thickness = base_thickness
    for _ in range(3):
        pts = _section_points(vertices, target_y, thickness, x_bounds)
        if pts.shape[0] >= 12:
            # Apply per-arm exclusion
            if arm_exclusion_centers:
                xz = pts[:, [0, 2]]
                keep = np.ones(len(pts), dtype=bool)
                for center in arm_exclusion_centers:
                    if center is not None:
                        d = np.linalg.norm(xz - center[[0, 2]], axis=1)
                        keep &= d > arm_radius
                pts = pts[keep]
            if pts.shape[0] >= 8:
                girth = _perimeter_from_points(pts[:, [0, 2]])
                if girth:
                    return girth
        thickness *= 1.5

    # Fallback: ellipse from bounding box of full slice (no arm exclusion)
    pts = _section_points(vertices, target_y, thickness, x_bounds)
    if pts.shape[0] < 4:
        return None
    width = float(pts[:, 0].max() - pts[:, 0].min())
    depth = float(pts[:, 2].max() - pts[:, 2].min())
    a = max(width, depth) / 2
    b = min(width, depth) / 2
    if a <= 0 or b <= 0:
        return None
    return _ellipse_perimeter(a, b)


def _tilted_plane_circumference(
    vertices: np.ndarray,
    plane_points: List[np.ndarray],
    base_thickness: float = 0.025,
) -> Optional[float]:
    """Circumference via a tilted plane.
    plane_points must be [left_shoulder, right_shoulder, left_axilla, right_axilla]
    """
    valid = [p for p in plane_points if p is not None]
    if len(valid) < 4:
        return None

    # Points are expected in order: LS, RS, LA, RA
    ls, rs, la, ra = valid[0], valid[1], valid[2], valid[3]

    # Center of the plane
    centroid = (ls + rs + la + ra) / 4.0

    # Explicitly construct the plane vectors to avoid vertical slice issue
    # u_vec: left to right
    u_vec = rs - ls
    
    # v_vec: from shoulders down to armpits
    shoulder_center = (ls + rs) / 2.0
    axilla_center = (la + ra) / 2.0
    v_vec = axilla_center - shoulder_center

    # The normal of the tilted plane
    normal = np.cross(u_vec, v_vec)
    normal = normal / (np.linalg.norm(normal) + 1e-12)

    # Ensure normal points generally "up" (+Y)
    if normal[1] < 0:
        normal = -normal

    # Build local 2D axes on the plane (u_vec is horizontal-ish)
    u_axis = u_vec / (np.linalg.norm(u_vec) + 1e-12)
    v_axis = np.cross(normal, u_axis)
    v_axis = v_axis / (np.linalg.norm(v_axis) + 1e-12)

    # --- Select vertices near the plane ---
    thickness = base_thickness
    for _ in range(3):
        signed_dist = (vertices - centroid) @ normal
        mask = np.abs(signed_dist) <= thickness
        selected = vertices[mask]
        if selected.shape[0] >= 12:
            # Project to 2D
            relative = selected - centroid
            coords_2d = np.column_stack([
                relative @ u_axis,
                relative @ v_axis,
            ])
            girth = _perimeter_from_points(coords_2d)
            if girth is not None:
                return girth
        thickness *= 1.5

    return None


def _scan_min_circumference(
    vertices: np.ndarray,
    start_y: float,
    end_y: float,
    steps: int = 25,
    x_bounds: Optional[Tuple[float, float]] = None,
) -> Optional[Tuple[float, float]]:
    if steps <= 0:
        return None
    y0, y1 = (start_y, end_y) if start_y <= end_y else (end_y, start_y)
    ys = np.linspace(y0, y1, steps)
    best: Optional[Tuple[float, float]] = None
    for y in ys:
        girth = _section_circumference(vertices, float(y), x_bounds=x_bounds)
        if girth is None:
            continue
        if best is None or girth < best[1]:
            best = (float(y), float(girth))
    return best


def _limb_girth(
    vertices: np.ndarray,
    center_point: Optional[np.ndarray],
    target_y: float,
    radius: float,
    thickness: float = 0.02,
) -> Optional[float]:
    if center_point is None:
        return None
    slice_vertices = _section_points(vertices, target_y, thickness)
    if slice_vertices.shape[0] < 6:
        return None
    horizontal = slice_vertices[:, [0, 2]]
    center = center_point[[0, 2]]
    radial_mask = np.linalg.norm(horizontal - center, axis=1) <= radius
    selected = slice_vertices[radial_mask][:, [0, 2]]
    if selected.shape[0] < 4:
        return None
    return _perimeter_from_points(selected)


def _waist_front_back(vertices: np.ndarray, waist_y: float) -> Tuple[Optional[np.ndarray], Optional[np.ndarray]]:
    waist_slice = _section_points(vertices, waist_y, 0.02)
    if waist_slice.shape[0] == 0:
        return None, None
    front_idx = int(np.argmax(waist_slice[:, 2]))
    back_idx = int(np.argmin(waist_slice[:, 2]))
    return waist_slice[front_idx], waist_slice[back_idx]


def _axilla_points(vertices: np.ndarray, level_y: float, center_x: float, side: str) -> Tuple[Optional[np.ndarray], Optional[np.ndarray]]:
    candidates = _section_points(vertices, level_y, 0.025)
    if candidates.shape[0] == 0:
        return None, None
    if side == "left":
        side_mask = candidates[:, 0] >= center_x
    else:
        side_mask = candidates[:, 0] <= center_x
    side_points = candidates[side_mask]
    if side_points.shape[0] == 0:
        return None, None
    front = side_points[int(np.argmax(side_points[:, 2]))]
    back = side_points[int(np.argmin(side_points[:, 2]))]
    return front, back


def _crotch_point(
    vertices: np.ndarray,
    hip_center: Optional[np.ndarray],
    actual_height_m: float,
    ground_y: float,
) -> Optional[np.ndarray]:
    """Find the crotch / perineum point using a top-down bifurcation scan.

    Scans downward from above the hip (54 % stature) to 32 % stature.
    At each horizontal slice the inner edges of the left and right halves are
    compared.  While the gap between them is ≤ 1.5 cm the two legs are still
    merged (pelvis floor / perineum region).  The *lowest* such merged level
    is the crotch.  A vertex at that Y in the narrow medial band is returned.

    Falls back to a tight search window 0–10 cm below the hip joints when the
    bifurcation scan finds nothing.
    """
    if hip_center is None:
        return None

    x_center = float(hip_center[0])

    # ── Primary: top-down bifurcation scan ────────────────────────────────
    # Crotch is anatomically at 44–47 % stature; scan 32–54 % to bracket it.
    y_hi = ground_y + 0.54 * actual_height_m
    y_lo = ground_y + 0.32 * actual_height_m
    scan_ys = np.linspace(y_hi, y_lo, 80)   # ~0.3 cm per step

    last_merged_y: Optional[float] = None
    for y in scan_ys:
        slice_pts = vertices[np.abs(vertices[:, 1] - float(y)) < 0.015]
        if slice_pts.shape[0] < 8:
            continue
        # ±20 cm X window excludes arms hanging at hip level
        inner = slice_pts[np.abs(slice_pts[:, 0] - x_center) < 0.20]
        if inner.shape[0] < 6:
            continue

        left_half  = inner[inner[:, 0] <  x_center]
        right_half = inner[inner[:, 0] >= x_center]
        if left_half.shape[0] == 0 or right_half.shape[0] == 0:
            continue

        # Lateral gap between inner edges of the two halves.
        # gap ≤ 0 → merged (one body); gap > 0 → separate legs.
        gap = float(right_half[:, 0].min()) - float(left_half[:, 0].max())
        if gap < 0.015:   # ≤ 1.5 cm counts as "still merged"
            last_merged_y = float(y)

    if last_merged_y is not None:
        crotch_slice = vertices[np.abs(vertices[:, 1] - last_merged_y) < 0.025]
        inner = crotch_slice[np.abs(crotch_slice[:, 0] - x_center) < 0.12]
        if inner.shape[0] > 0:
            return inner[int(np.argmin(inner[:, 1]))]

    # ── Fallback: tight window just below the hip joints ──────────────────
    # The perineum sits 3–8 cm below the acetabulum.
    y_tight_hi = float(hip_center[1]) + 0.01
    y_tight_lo = float(hip_center[1]) - 0.10
    tight_mask = (
        (vertices[:, 1] >= y_tight_lo)
        & (vertices[:, 1] <= y_tight_hi)
        & (np.abs(vertices[:, 0] - x_center) < 0.08)
    )
    candidates = vertices[tight_mask]
    if candidates.shape[0] > 0:
        return candidates[int(np.argmin(candidates[:, 1]))]

    return None


def _landmark_to_list(point: Optional[np.ndarray]) -> Optional[List[float]]:
    if point is None:
        return None
    return point.astype(float).round(6).tolist()


def compute_measurements(person_rig: Dict, target_height_cm: Optional[float] = None) -> Dict[str, object]:
    """Compute anthropometric measurements for a reconstructed person."""
    mesh = person_rig.get("mesh") or {}
    skeleton = person_rig.get("skeleton") or {}

    vertices = np.asarray(mesh.get("vertices"), dtype=np.float32)
    joint_positions = np.asarray(skeleton.get("joint_positions"), dtype=np.float32)
    joint_names = skeleton.get("joint_names") or []
    keypoints = person_rig.get("keypoints") or []

    if vertices.size == 0:
        raise MeasurementError("Mesh vertices are missing")

    ground_y = float(vertices[:, 1].min())
    head_idx = int(np.argmax(vertices[:, 1]))
    head_vertex = vertices[head_idx]
    actual_height_m = float(head_vertex[1] - ground_y)
    if actual_height_m <= 0:
        raise MeasurementError("Invalid reconstructed height")

    actual_height_cm = actual_height_m * 100.0
    if target_height_cm is None:
        target_height_cm = actual_height_cm

    target_height_cm = float(target_height_cm)
    if target_height_cm <= 0:
        raise MeasurementError("Target height must be positive")

    scale_factor = float(target_height_cm) / actual_height_cm

    joint_map = _vector_map(joint_names, joint_positions) if joint_positions.size else {}
    keypoint_map = _keypoint_map(keypoints)

    neck_point = _coalesce_points(keypoint_map.get("neck"), joint_map.get("neck"))
    left_shoulder = _coalesce_points(keypoint_map.get("left_shoulder"), joint_map.get("left_shoulder"))
    right_shoulder = _coalesce_points(keypoint_map.get("right_shoulder"), joint_map.get("right_shoulder"))
    left_acromion = _coalesce_points(keypoint_map.get("left_acromion"), left_shoulder)
    right_acromion = _coalesce_points(keypoint_map.get("right_acromion"), right_shoulder)
    left_hip = _coalesce_points(keypoint_map.get("left_hip"), joint_map.get("left_hip"))
    right_hip = _coalesce_points(keypoint_map.get("right_hip"), joint_map.get("right_hip"))
    left_knee = _coalesce_points(keypoint_map.get("left_knee"), joint_map.get("left_knee"))
    right_knee = _coalesce_points(keypoint_map.get("right_knee"), joint_map.get("right_knee"))
    left_ankle = _coalesce_points(keypoint_map.get("left_ankle"), joint_map.get("left_ankle"))
    right_ankle = _coalesce_points(keypoint_map.get("right_ankle"), joint_map.get("right_ankle"))
    left_elbow = _coalesce_points(keypoint_map.get("left_elbow"), joint_map.get("left_elbow"))
    right_elbow = _coalesce_points(keypoint_map.get("right_elbow"), joint_map.get("right_elbow"))
    left_wrist = _coalesce_points(keypoint_map.get("left_wrist"), joint_map.get("left_wrist"))
    right_wrist = _coalesce_points(keypoint_map.get("right_wrist"), joint_map.get("right_wrist"))
    eye_point = _average_points([
        keypoint_map.get("left_eye"),
        keypoint_map.get("right_eye"),
        keypoint_map.get("nose"),
    ])

    hip_center = _average_points([left_hip, right_hip])
    shoulder_center = _average_points([left_shoulder, right_shoulder])
    acromion_center = _average_points([left_acromion, right_acromion])
    torso_upper_y = float(acromion_center[1]) if acromion_center is not None else float(shoulder_center[1]) if shoulder_center is not None else float(head_vertex[1] * 0.85)
    hip_level_y = float(hip_center[1]) if hip_center is not None else float(ground_y + actual_height_m * 0.45)
    torso_span = max(torso_upper_y - hip_level_y, actual_height_m * 0.1)
    bust_level_y = torso_upper_y - 0.22 * torso_span
    underbust_level_y = bust_level_y - 0.05 * torso_span

    # Compute torso X-bounds to exclude arm vertices from torso girths
    torso_x_bounds: Optional[Tuple[float, float]] = None
    _x_ref_left = _coalesce_points(left_acromion, left_shoulder)
    _x_ref_right = _coalesce_points(right_acromion, right_shoulder)
    if _x_ref_left is not None and _x_ref_right is not None:
        _x_min = float(min(_x_ref_left[0], _x_ref_right[0]))
        _x_max = float(max(_x_ref_left[0], _x_ref_right[0]))
        _x_pad = (_x_max - _x_min) * 0.05
        torso_x_bounds = (_x_min - _x_pad, _x_max + _x_pad)

    knee_center = _average_points([left_knee, right_knee])
    if knee_center is not None:
        knee_level_y = float(knee_center[1])
    else:
        knee_level_y = ground_y + actual_height_m * 0.26

    ankle_center = _average_points([left_ankle, right_ankle])
    if ankle_center is not None:
        ankle_level_y = float(ankle_center[1])
    else:
        ankle_level_y = ground_y + actual_height_m * 0.05

    # Per-arm exclusion centers: interpolate arm bone at scan height range midpoint
    _arm_scan_mid_y = (hip_level_y + 0.03 + torso_upper_y - 0.05) / 2.0
    _left_arm_excl_mid  = _arm_center_at_y(left_shoulder,  left_elbow,  _arm_scan_mid_y)  if left_shoulder  is not None and left_elbow  is not None else None
    _right_arm_excl_mid = _arm_center_at_y(right_shoulder, right_elbow, _arm_scan_mid_y) if right_shoulder is not None and right_elbow is not None else None
    _arm_excl_centers_torso = [c for c in [_left_arm_excl_mid, _right_arm_excl_mid] if c is not None]

    def _torso_circ(y: float, thickness: float = 0.015) -> Optional[float]:
        """Convenience: torso circumference at y with full arm-chain exclusion.

        Uses the full shoulder→elbow→wrist chain (plus extrapolation) so that
        arm exclusion works at ALL scan levels, including waist levels that sit
        below the elbow where shoulder→elbow interpolation alone returns None.
        """
        lc = _full_arm_center_at_y(left_shoulder,  left_elbow,  left_wrist,  y)
        rc = _full_arm_center_at_y(right_shoulder, right_elbow, right_wrist, y)
        centers = [c for c in [lc, rc] if c is not None]
        return _torso_girth(vertices, y, thickness, x_bounds=torso_x_bounds, arm_exclusion_centers=centers)

    def _wide_circ(y: float, thickness: float = 0.020) -> Optional[float]:
        """Like _torso_circ but with NO shoulder-width X-clip.

        Used for seat / lower-pelvis scans where the hips/buttocks can exceed
        biacromial shoulder breadth.  arm_radius=0.15 m catches forearm+hand
        which hang at approximately this height in a standard anatomical pose.
        """
        lc = _full_arm_center_at_y(left_shoulder,  left_elbow,  left_wrist,  y)
        rc = _full_arm_center_at_y(right_shoulder, right_elbow, right_wrist, y)
        centers = [c for c in [lc, rc] if c is not None]
        return _torso_girth(vertices, y, thickness, x_bounds=None,
                            arm_exclusion_centers=centers, arm_radius=0.15)

    def _full_arm_center_at_y(
        shoulder: Optional[np.ndarray],
        elbow: Optional[np.ndarray],
        wrist: Optional[np.ndarray],
        y: float,
        wrist_fallback_radius: float = 0.15,
    ) -> Optional[np.ndarray]:
        """Find arm-bone centre at height y, walking the full shoulder→elbow→wrist
        chain, then extrapolating if needed.

        Steps:
          1. shoulder→elbow linear interpolation (t in [0,1])
          2. elbow→wrist linear interpolation (t in [0,1])
          3. wrist positional fallback (within wrist_fallback_radius vertically)
          4. Extrapolate shoulder→elbow beyond the elbow (t in (1, 2]) so that
             waist/hip-level arms are found even when the wrist joint is absent.
        """
        # 1. Upper arm segment (shoulder → elbow)
        if shoulder is not None and elbow is not None:
            c = _arm_center_at_y(shoulder, elbow, y)
            if c is not None:
                return c
        # 2. Forearm segment (elbow → wrist)
        if elbow is not None and wrist is not None:
            c = _arm_center_at_y(elbow, wrist, y)
            if c is not None:
                return c
        # 3. Wrist fallback: wrist joint is close enough vertically
        if wrist is not None and abs(float(wrist[1]) - y) < wrist_fallback_radius:
            return wrist
        # 4. Extrapolate shoulder→elbow direction past the elbow.
        #    At waist level the elbow is typically just above (t ≈ 1.1–1.3),
        #    and at hip level t ≈ 1.5–1.8 — both within the 2× cap.
        if shoulder is not None and elbow is not None:
            dy = float(elbow[1]) - float(shoulder[1])
            if abs(dy) > 1e-6:
                t = (y - float(shoulder[1])) / dy
                if 1.0 < t <= 2.0:
                    return shoulder + t * (elbow - shoulder)
        return None

    # Waist scan using arm-exclusion circumference.
    #
    # Anchor on absolute stature, NOT skeleton-relative proportions.
    # "Just above the navel" corresponds to the ISO 7250 definition:
    # minimum circumference between the last rib and the iliac crest.
    #   60 % ≈ navel level    (floor; iliac-crest region is below this)
    #   68 % ≈ lower-rib      (ceiling; well below underbust at ~73–74 %)
    # Minimum scan in [60 %, 68 %]:
    #   – lean/athletic body → minimum at natural waist indentation (~61–63 %)
    #   – overweight body    → minimum at above-belly zone (~65–68 %, just
    #                          below lower ribs) — the ISO-compliant waist
    # Full arm-chain exclusion (_full_arm_center_at_y) now covers all Y levels
    # in this range, including those below the elbow where the old
    # shoulder→elbow-only code produced no exclusion centre.
    _waist_lo_y = ground_y + 0.60 * actual_height_m
    _waist_hi_y = ground_y + 0.68 * actual_height_m
    _ys = np.linspace(_waist_lo_y, _waist_hi_y, 30)
    waist_scan: Optional[Tuple[float, float]] = None
    for _y in _ys:
        _g = _torso_circ(float(_y), 0.015)
        if _g is not None and (waist_scan is None or _g < waist_scan[1]):
            waist_scan = (float(_y), float(_g))
    waist_level_y = float(waist_scan[0]) if waist_scan else float((_waist_lo_y + _waist_hi_y) * 0.5)

    # ── Trouser-waist scan: minimum girth in [60 %, 63 %] of stature ──
    # 60 % ≈ navel / lower-iliac region (just below the natural waist indentation)
    # 63 % ≈ upper iliac crest — where a trouser/jean waistband actually rests.
    # Scanning for the minimum gives the tightest band in this zone, which is
    # the value size charts use for "trouser waist".
    # Uses _torso_circ (shoulder-width X-clip + full arm-chain exclusion).
    _tw_lo_y = ground_y + 0.60 * actual_height_m
    _tw_hi_y = ground_y + 0.63 * actual_height_m
    trouser_waist_scan: Optional[Tuple[float, float]] = None
    for _y in np.linspace(_tw_lo_y, _tw_hi_y, 30):
        _g = _torso_circ(float(_y), 0.015)
        if _g is not None and (trouser_waist_scan is None or _g < trouser_waist_scan[1]):
            trouser_waist_scan = (float(_y), float(_g))
    trouser_waist_level_y = (
        float(trouser_waist_scan[0]) if trouser_waist_scan
        else float((_tw_lo_y + _tw_hi_y) * 0.5)
    )

    # ── Seat scan: minimum girth in [55 %, 57 %] of stature ──
    # 55 % ≈ sub-iliac / upper greater-trochanter zone
    # 57 % ≈ trochanter level — widest cross-section that a trouser leg must clear.
    # Uses _wide_circ (NO shoulder-width X-clip) because the pelvis/buttocks
    # routinely exceed shoulder breadth; arm_radius=0.15 m catches forearm+hand.
    _seat_lo_y = ground_y + 0.55 * actual_height_m
    _seat_hi_y = ground_y + 0.57 * actual_height_m
    seat_scan: Optional[Tuple[float, float]] = None
    for _y in np.linspace(_seat_lo_y, _seat_hi_y, 20):
        _g = _wide_circ(float(_y), 0.020)
        if _g is not None and (seat_scan is None or _g < seat_scan[1]):
            seat_scan = (float(_y), float(_g))
    seat_level_y = (
        float(seat_scan[0]) if seat_scan
        else float((_seat_lo_y + _seat_hi_y) * 0.5)
    )

    # ── Hip girth scan: maximum girth in [50 %, 57 %] of stature ──
    #
    # ISO 7250-1 definition: "maximum horizontal girth around the hips and
    # buttocks".  This maximum occurs at the greater-trochanter level
    # (≈ 52–55 % of stature from the ground), NOT at the hip joint
    # (≈ 47–50 %, which is at crotch height where the body cross-section
    # begins to split into two separate leg tubes).
    #
    # Unlike the waist (scan for MINIMUM), we scan for the MAXIMUM girth.
    # Arm exclusion is applied dynamically at each Y level via _wide_circ
    # (full shoulder→elbow→wrist chain, arm_radius=0.15 m, no X-clip).
    _hip_girth_lo_y = ground_y + 0.50 * actual_height_m
    _hip_girth_hi_y = ground_y + 0.57 * actual_height_m
    hip_girth_scan: Optional[Tuple[float, float]] = None
    for _y in np.linspace(_hip_girth_lo_y, _hip_girth_hi_y, 30):
        _g = _wide_circ(float(_y), 0.020)
        if _g is not None and (hip_girth_scan is None or _g > hip_girth_scan[1]):
            hip_girth_scan = (float(_y), float(_g))
    hip_girth_level_y = (
        float(hip_girth_scan[0]) if hip_girth_scan
        else float((_hip_girth_lo_y + _hip_girth_hi_y) * 0.5)
    )

    thigh_level_y = hip_level_y - 0.25 * (hip_level_y - knee_level_y)
    calf_level_y = knee_level_y - 0.45 * (knee_level_y - ankle_level_y)

    crotch_point = _crotch_point(vertices, hip_center, actual_height_m, ground_y)
    inside_leg = (crotch_point[1] - ground_y) if crotch_point is not None else actual_height_m * 0.46

    torso_center_x = hip_center[0] if hip_center is not None else 0.0
    axilla_level_y     = hip_level_y + 0.70 * (torso_upper_y - hip_level_y)  # armpit — chest_width
    chest_girth_level_y = hip_level_y + 0.74 * (torso_upper_y - hip_level_y)  # nipple line — chest_girth
    left_axilla_front, left_axilla_back = _axilla_points(vertices, axilla_level_y, torso_center_x, "left")
    right_axilla_front, right_axilla_back = _axilla_points(vertices, axilla_level_y, torso_center_x, "right")


    waist_front, waist_back = _waist_front_back(vertices, waist_level_y)

    head_length = float(head_vertex[1] - neck_point[1]) if neck_point is not None else actual_height_m * 0.13
    head_girth_level = float(head_vertex[1] - 0.12 * head_length)
    neck_level_y = float(neck_point[1] - 0.01) if neck_point is not None else torso_upper_y - 0.05

    thigh_girth_left = _limb_girth(vertices, left_knee, thigh_level_y, radius=0.22)
    thigh_girth_right = _limb_girth(vertices, right_knee, thigh_level_y, radius=0.22)
    knee_girth_left = _limb_girth(vertices, left_knee, knee_level_y, radius=0.18, thickness=0.015)
    knee_girth_right = _limb_girth(vertices, right_knee, knee_level_y, radius=0.18, thickness=0.015)
    calf_center_left = _average_points([left_knee, left_ankle])
    calf_center_right = _average_points([right_knee, right_ankle])
    calf_girth_left = _limb_girth(vertices, calf_center_left, calf_level_y, radius=0.16)
    calf_girth_right = _limb_girth(vertices, calf_center_right, calf_level_y, radius=0.16)
    ankle_girth_left = _limb_girth(vertices, left_ankle, ankle_level_y, radius=0.12, thickness=0.012)
    ankle_girth_right = _limb_girth(vertices, right_ankle, ankle_level_y, radius=0.12, thickness=0.012)

    upper_arm_center_left = _average_points([left_shoulder, left_elbow])
    upper_arm_center_right = _average_points([right_shoulder, right_elbow])
    shoulder_ref = left_shoulder if left_shoulder is not None else right_shoulder if right_shoulder is not None else acromion_center
    elbow_ref = left_elbow if left_elbow is not None else right_elbow
    if shoulder_ref is not None and elbow_ref is not None:
        upper_arm_level_y = float(shoulder_ref[1] - 0.4 * (shoulder_ref[1] - elbow_ref[1]))
    else:
        upper_arm_level_y = torso_upper_y - 0.2 * torso_span
    upper_arm_girth_left = _limb_girth(vertices, upper_arm_center_left, upper_arm_level_y, radius=0.13)
    upper_arm_girth_right = _limb_girth(vertices, upper_arm_center_right, upper_arm_level_y, radius=0.13)

    wrist_center = _average_points([left_wrist, right_wrist])
    if wrist_center is not None:
        wrist_level_y = float(wrist_center[1])
    else:
        wrist_level_y = upper_arm_level_y - 0.25
    wrist_girth_left = _limb_girth(vertices, left_wrist, wrist_level_y, radius=0.08, thickness=0.01)
    wrist_girth_right = _limb_girth(vertices, right_wrist, wrist_level_y, radius=0.08, thickness=0.01)

    arm_length = None
    if left_shoulder is not None and left_elbow is not None and left_wrist is not None:
        arm_length = float(np.linalg.norm(left_shoulder - left_elbow) + np.linalg.norm(left_elbow - left_wrist))
    elif right_shoulder is not None and right_elbow is not None and right_wrist is not None:
        arm_length = float(np.linalg.norm(right_shoulder - right_elbow) + np.linalg.norm(right_elbow - right_wrist))

    def _surface_distance(vertices: np.ndarray, pt_a: np.ndarray, pt_b: np.ndarray, y_tolerance: float = 0.02, side: str = "back") -> Optional[float]:
        """Calculates arc length over the skin surface between two points at roughly the same height.

        Approach: X-bin the horizontal slice, pick the most-posterior (back) or
        most-anterior (front) vertex per bin, then sum arc length left→right.
        This keeps the path strictly on the skin surface instead of cutting
        through the interior of the mesh.
        """
        base_y = float((pt_a[1] + pt_b[1]) / 2)

        # Widen the Y slice until we have enough surface vertices.
        tol = y_tolerance
        slice_pts: Optional[np.ndarray] = None
        for _ in range(4):
            sp = _section_points(vertices, base_y, tol)
            if sp.shape[0] >= 10:
                slice_pts = sp
                break
            tol *= 1.5
        if slice_pts is None:
            return None

        centroid_z = float(np.mean(slice_pts[:, 2]))

        # --- Strictly split the slice into back / front halves ---
        # Body convention: front = high Z, back = low Z.
        # Using only Z < centroid_z (no tolerance offset) keeps us on the
        # posterior skin and avoids leaking front-torso vertices in.
        if side == "back":
            half_mask = slice_pts[:, 2] < centroid_z
        else:
            half_mask = slice_pts[:, 2] > centroid_z

        half_pts = slice_pts[half_mask]
        if half_pts.shape[0] < 5:
            # Tiny tolerance fallback — still strictly on the correct side
            threshold = centroid_z + 0.01 if side == "back" else centroid_z - 0.01
            half_mask = slice_pts[:, 2] < threshold if side == "back" else slice_pts[:, 2] > threshold
            half_pts = slice_pts[half_mask]

        if half_pts.shape[0] < 3:
            return None

        # --- Z outlier rejection ---
        # Using absolute argmin/argmax to select the most-posterior vertex per bin
        # would pick any artifact/noise vertex that happens to sit far behind the body,
        # creating a sharp Z spike that can add 20–50 cm to the arc.
        # Clip vertices beyond 2.5σ from the half's mean Z to remove these outliers.
        z_vals = half_pts[:, 2]
        z_mean = float(np.mean(z_vals))
        z_std = float(np.std(z_vals)) + 1e-6  # avoid division by zero
        if side == "back":
            # Discard vertices that are anomalously far behind the body (very negative Z)
            z_clip = z_mean - 2.5 * z_std
            half_pts = half_pts[half_pts[:, 2] >= z_clip]
        else:
            # Discard vertices that are anomalously far in front
            z_clip = z_mean + 2.5 * z_std
            half_pts = half_pts[half_pts[:, 2] <= z_clip]

        if half_pts.shape[0] < 3:
            return None

        # Restrict to the lateral (X) range spanned by the two landmarks.
        min_x = min(float(pt_a[0]), float(pt_b[0]))
        max_x = max(float(pt_a[0]), float(pt_b[0]))
        range_mask = (half_pts[:, 0] >= min_x) & (half_pts[:, 0] <= max_x)
        half_pts = half_pts[range_mask]

        if half_pts.shape[0] < 2:
            return abs(float(pt_a[0]) - float(pt_b[0]))

        # --- X-bin and pick the skin-surface vertex per bin ---
        # Use the median Z of the most-posterior 30% of each bin rather than the
        # absolute argmin. This is robust against any remaining local outliers that
        # survived the global clip above.
        n_bins = min(30, half_pts.shape[0])
        x_edges = np.linspace(min_x, max_x, n_bins + 1)
        surface_pts: List[np.ndarray] = []
        for i in range(n_bins):
            bin_mask = (half_pts[:, 0] >= x_edges[i]) & (half_pts[:, 0] < x_edges[i + 1])
            bin_pts = half_pts[bin_mask]
            if bin_pts.shape[0] == 0:
                continue
            # Sort by Z: for "back", ascending (most posterior first).
            sorted_z_idx = np.argsort(bin_pts[:, 2]) if side == "back" else np.argsort(bin_pts[:, 2])[::-1]
            n_posterior = max(1, int(len(sorted_z_idx) * 0.30))
            posterior_cluster = bin_pts[sorted_z_idx[:n_posterior]]
            # Pick the cluster vertex closest to the cluster's median Z — avoids the extreme
            target_z = float(np.median(posterior_cluster[:, 2]))
            best_idx = int(np.argmin(np.abs(posterior_cluster[:, 2] - target_z)))
            surface_pts.append(posterior_cluster[best_idx])

        if len(surface_pts) < 2:
            return abs(float(pt_a[0]) - float(pt_b[0]))

        surface_arr = np.array(surface_pts)  # (K, 3)
        surface_arr = surface_arr[np.argsort(surface_arr[:, 0])]  # sort left → right

        # Arc length in the X-Z plane (horizontal surface curve).
        diffs = np.diff(surface_arr[:, [0, 2]], axis=0)
        return float(np.linalg.norm(diffs, axis=1).sum())

    shoulder_width = None
    if left_acromion is not None and right_acromion is not None:
        # Lateral (X-only) distance between the two acromion tips.
        # This is the ISO biacromial breadth — the most reliable axis from
        # monocular reconstruction (depth / Z is unreliable and inflates the arc).
        lateral_span = abs(float(left_acromion[0]) - float(right_acromion[0]))

        # Surface arc along the back (X-Z plane).
        arc = _surface_distance(vertices, left_acromion, right_acromion, side="back")

        if arc is not None:
            # Physically, the back surface at shoulder height is nearly flat
            # laterally: the arc is at most 15–20% longer than the lateral span.
            # Monocular depth (Z) is unreliable and can inflate the arc by 50%+.
            # Cap the arc to lateral × 1.20 so that Z-axis errors don't dominate.
            shoulder_width = min(arc, lateral_span * 1.20)
        else:
            shoulder_width = lateral_span

    back_width = None
    if left_axilla_back is not None and right_axilla_back is not None:
        back_arc = _surface_distance(vertices, left_axilla_back, right_axilla_back, side="back")
        back_lateral = abs(float(left_axilla_back[0]) - float(right_axilla_back[0]))
        if back_arc is not None:
            back_width = min(back_arc, back_lateral * 1.20)
        else:
            back_width = back_lateral
    elif left_shoulder is not None and right_shoulder is not None:
        back_arc = _surface_distance(vertices, left_shoulder, right_shoulder, side="back")
        back_lateral = abs(float(left_shoulder[0]) - float(right_shoulder[0]))
        if back_arc is not None:
            back_width = min(back_arc, back_lateral * 1.20)
        else:
            back_width = back_lateral

    # Keep a pure Euclidean straight-line version for "exact" reference
    shoulder_breadth_exact = None
    if left_acromion is not None and right_acromion is not None:
        shoulder_breadth_exact = float(np.linalg.norm(left_acromion - right_acromion))

    chest_width = None
    if left_axilla_front is not None and right_axilla_front is not None:
        chest_width = float(np.linalg.norm(left_axilla_front[[0, 2]] - right_axilla_front[[0, 2]]))

    # chest_girth is now computed inline in raw_measurements via _torso_circ (per-arm exclusion applied)

    total_crotch_length = None
    if waist_front is not None and waist_back is not None and crotch_point is not None:
        total_crotch_length = float(
            np.linalg.norm(waist_front - crotch_point) + np.linalg.norm(crotch_point - waist_back)
        )

    shoulder_slope = None
    if neck_point is not None and left_acromion is not None:
        vec = left_acromion - neck_point
        horizontal = vec.copy()
        horizontal[1] = 0
        lateral = float(np.linalg.norm(horizontal))
        if lateral > 1e-6:
            shoulder_slope = math.degrees(math.atan2(abs(vec[1]), lateral))

    raw_measurements: Dict[str, Optional[float]] = {
        "body_height": actual_height_m,
        "eye_height": (eye_point[1] - ground_y) if eye_point is not None else None,
        "cervicale_height": (neck_point[1] - ground_y) if neck_point is not None else None,
        "waist_height": waist_level_y - ground_y,
        "hip_height": hip_level_y - ground_y,
        "inside_leg_height": inside_leg,
        "knee_height": knee_level_y - ground_y,
        "head_girth": _section_circumference(vertices, head_girth_level, 0.01),
        "neck_girth": _section_circumference(vertices, neck_level_y, 0.01),
        "bust_girth": _torso_circ(bust_level_y, 0.02),
        "underbust_girth": _torso_circ(underbust_level_y, 0.02),
        "waist_girth": waist_scan[1] if waist_scan else _torso_circ(waist_level_y, 0.02),
        # Trouser waist: minimum in [60 %, 63 %] of stature (iliac crest zone).
        "trouser_waist_girth": trouser_waist_scan[1] if trouser_waist_scan else _torso_circ(trouser_waist_level_y, 0.015),
        # Seat girth: minimum in [55 %, 57 %] of stature (trochanter zone).
        "seat_girth": seat_scan[1] if seat_scan else _wide_circ(seat_level_y, 0.020),
        # Hip girth: maximum in [50 %, 57 %] of stature (greater-trochanter zone).
        # ISO 7250-1: maximum horizontal girth around the hips and buttocks.
        "hip_girth": hip_girth_scan[1] if hip_girth_scan else _wide_circ(hip_girth_level_y, 0.020),
        "thigh_girth": _average_values([thigh_girth_left, thigh_girth_right]),
        "knee_girth": _average_values([knee_girth_left, knee_girth_right]),
        "calf_girth": _average_values([calf_girth_left, calf_girth_right]),
        "ankle_girth": _average_values([ankle_girth_left, ankle_girth_right]),
        "upper_arm_girth": _average_values([upper_arm_girth_left, upper_arm_girth_right]),
        "wrist_girth": _average_values([wrist_girth_left, wrist_girth_right]),
        "shoulder_width": shoulder_width,
        "shoulder_breadth_exact": shoulder_breadth_exact,
        "back_width": back_width,
        "chest_width": chest_width,
        "chest_girth": _torso_circ(chest_girth_level_y, 0.02),
        "shoulder_girth": _torso_circ(
            float(_average_points([left_acromion, right_acromion])[1]) 
            if left_acromion is not None and right_acromion is not None 
            else torso_upper_y, 
            0.03
        ),
        "arm_length": arm_length,
        "total_crotch_length": total_crotch_length,
        "shoulder_slope": shoulder_slope,
    }

    scaled_measurements: Dict[str, float] = {}
    for key, value in raw_measurements.items():
        if value is None:
            continue
        meta = MEASUREMENT_META.get(key)
        if meta is None:
            continue
        if meta.unit == "deg" or not meta.scales_with_height:
            scaled_measurements[key] = round(float(value), 2)
        else:
            scaled_measurements[key] = round(float(value) * scale_factor * 100.0, 2)

    landmarks = {
        "head_top": _landmark_to_list(head_vertex),
        "cervicale": _landmark_to_list(neck_point),
        "neck_side_left": _landmark_to_list(_average_points([neck_point, left_acromion])),
        "neck_side_right": _landmark_to_list(_average_points([neck_point, right_acromion])),
        "acromion_left": _landmark_to_list(left_acromion),
        "acromion_right": _landmark_to_list(right_acromion),
        "axilla_left_front": _landmark_to_list(left_axilla_front),
        "axilla_left_back": _landmark_to_list(left_axilla_back),
        "axilla_right_front": _landmark_to_list(right_axilla_front),
        "axilla_right_back": _landmark_to_list(right_axilla_back),
        "bust_point_left": _landmark_to_list(_average_points([left_axilla_front, waist_front])),
        "bust_point_right": _landmark_to_list(_average_points([right_axilla_front, waist_front])),
        "waist_level": round(float(waist_level_y), 5),
        "trouser_waist_level": round(float(trouser_waist_level_y), 5),
        "seat_level": round(float(seat_level_y), 5),
        "hip_level": round(float(hip_level_y), 5),
        "hip_girth_level": round(float(hip_girth_level_y), 5),
        "crotch": _landmark_to_list(crotch_point),
        "inseam_level": round(float(crotch_point[1]) if crotch_point is not None else ground_y + actual_height_m * 0.46, 5),
        "lateral_malleolus_left": _landmark_to_list(left_ankle),
        "lateral_malleolus_right": _landmark_to_list(right_ankle),
    }

    schema = {
        key: {
            "unit": meta.unit,
            "category": meta.category,
            "scales_with_height": meta.scales_with_height,
        }
        for key, meta in MEASUREMENT_META.items()
    }

    return {
        "actual_height_cm": round(actual_height_cm, 2),
        "target_height_cm": round(target_height_cm, 2),
        "scale_factor": round(scale_factor, 4),
        "measurements": scaled_measurements,
        "landmarks": landmarks,
        "metadata": {
            "waist_level_y": round(float(waist_level_y), 5),
            "trouser_waist_level_y": round(float(trouser_waist_level_y), 5),
            "seat_level_y": round(float(seat_level_y), 5),
            "hip_level_y": round(float(hip_level_y), 5),
            "hip_girth_level_y": round(float(hip_girth_level_y), 5),
            "bust_level_y": round(float(bust_level_y), 5),
            "inseam_level_y": round(float(crotch_point[1]) if crotch_point is not None else ground_y + actual_height_m * 0.46, 5),
        },
        "schema": schema,
    }

