# Pipeline Logging - Usage Instructions

## 🎯 Overview

The pipeline logging system captures all inputs and outputs from every component in the SAM-3D-Body processing pipeline.

---

## 🚀 How to Enable Logging

### Method 1: Environment Variable (Recommended)

**Linux/Mac:**
```bash
export PIPELINE_LOGGING=true
python app.py
```

**Windows:**
```cmd
set PIPELINE_LOGGING=true
python app.py
```

### Method 2: Permanent (Edit Code)

Edit `app.py` around line 18:
```python
# Add this line after imports
os.environ['PIPELINE_LOGGING'] = 'true'
```

---

## 📂 Output Location

Logs are saved to:
```
pipeline_logs/
└── session_<session_id>/
    ├── 00_metadata.json
    ├── 01_input_image.jpg
    ├── 02_preprocessed_image.jpg (if resized)
    ├── 01_preprocessing.json
    ├── 02_vitdet_detector.json
    ├── 03_moge2_fov_estimator.json
    ├── 04_sam2_segmentor.json (if used)
    ├── 05_sam3d_output.json
    ├── 08_rigging_person_1.json
    ├── debug_summary.txt
    └── error.json (if failed)
```

---

## 🧪 Test the Logging

**Step 1: Enable logging**
```bash
export PIPELINE_LOGGING=true
```

**Step 2: Start backend**
```bash
cd /home/pj/Desktop/Monocular_3D_human_body
conda activate sam_3d_body
export LIGHTWEIGHT_MODE=true
python app.py
```

**Step 3: Upload an image**

Use the web interface at `http://localhost:5000` or run:
```bash
curl -X POST -F "image=@1000000058.jpg" http://localhost:5000/api/process
```

**Step 4: Check logs**
```bash
ls -la pipeline_logs/session_*/
cat pipeline_logs/session_*/debug_summary.txt
```

---

## 📋 What's Logged

### 00_metadata.json
```json
{
  "session_id": "abc-123",
  "timestamp": "2026-02-18T01:30:00",
  "image_path": "/path/to/image.jpg",
  "original_size": [3072, 4096],
  "image_filename": "1000000058.jpg"
}
```

### 02_vitdet_detector.json
```json
{
  "num_detections": 1,
  "bboxes": [[388.68, 600.09, 903.08, 1867.46]],
  "detection_threshold": 0.5,
  "nms_threshold": 0.3
}
```

### 03_moge2_fov_estimator.json
```json
{
  "camera_intrinsics_matrix": [[fx, 0, cx], [0, fy, cy], [0, 0, 1]],
  "focal_length_x": 1234.56,
  "focal_length_y": 1234.56,
  "principal_point_x": 768.0,
  "principal_point_y": 1024.0
}
```

### 05_sam3d_output.json
```json
{
  "num_persons": 1,
  "persons": [{
    "vertices_shape": [18439, 3],
    "keypoints_3d_shape": [70, 3],
    "focal_length": 1234.56,
    "bbox": [388.68, 600.09, 903.08, 1867.46]
  }]
}
```

### 08_rigging_person_1.json
Complete rigged mesh with:
- Vertices
- Faces
- Skeleton (joints, parents, offsets)
- Skin weights
- Keypoints
- Metadata

---

## 🔍 Viewing Logs

**Quick summary:**
```bash
cat pipeline_logs/session_*/debug_summary.txt
```

**Specific component:**
```bash
cat pipeline_logs/session_*/03_moge2_fov_estimator.json | jq
```

**All components:**
```bash
find pipeline_logs -name "*.json" -exec echo "File: {}" \; -exec cat {} \; -exec echo "" \;
```

---

## 🧹 Cleanup Old Logs

```bash
# Delete logs older than 7 days
find pipeline_logs -type d -mtime +7 -exec rm -rf {} +

# Delete all logs
rm -rf pipeline_logs
```

---

## ⚙️ Disable Logging

```bash
export PIPELINE_LOGGING=false
python app.py
```

Or restart without the environment variable.

---

## 💡 Tips

1. **Large files:** Rig JSON files can be 5-10 MB each
2. **Performance:** Logging adds ~5-10% overhead
3. **Privacy:** Logs contain full images - secure appropriately
4. **Debugging:** Check logs when pipel fails to see where it stopped

---

## Example: Analyze a Failed Session

```bash
# Find failed session
grep -r "error" pipeline_logs/*/error.json

# View error details
cat pipeline_logs/session_abc123/error.json

# Check what component failed
ls -lt pipeline_logs/session_abc123/

# Last successful step is the highest numbered file
# Missing file indicates where pipeline failed
```

---

✅ Logging is now fully integrated! Enable it to debug and understand your pipeline.
