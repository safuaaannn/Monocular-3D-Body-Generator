# Vertex Determinism Test - Instructions

## ✅ Test Script Created

I've created a test script: `test_vertex_determinism.py`

This script will:
1. Upload the same image 3 times to the backend
2. Extract vertex arrays from each session
3. Compare them numerically to check if they're identical
4. Report the results with detailed analysis

---

## 🚀 How to Run the Test

### Step 1: Start the Backend Server

**Open a terminal and run:**

```bash
cd /home/pj/Desktop/Monocular_3D_human_body
conda activate sam_3d_body
export LIGHTWEIGHT_MODE=true
python app.py
```

**Wait for:**
```
Model loaded successfully!
* Running on http://127.0.0.1:5000
```

---

### Step 2: Run the Test Script

**Open a second terminal and run:**

```bash
cd /home/pj/Desktop/Monocular_3D_human_body
python test_vertex_determinism.py
```

---

## 📊 What the Test Does

```
🧪 SAM-3D-Body Vertex Determinism Test
============================================================

RUN 1/3
────────────────────────────────────────────────────────────
📤 Uploading image: 1000000058.jpg
✅ Session created: abc123...
⏳ Waiting for processing to complete...
   Status: processing
   Status: completed
✅ Processing completed in 25.3s
📊 Extracted 10475 vertices (shape: (10475, 3))
✅ Run 1 completed successfully

RUN 2/3
────────────────────────────────────────────────────────────
📤 Uploading image: 1000000058.jpg
✅ Session created: def456...
...

RUN 3/3
────────────────────────────────────────────────────────────
...

============================================================
📊 VERTEX COMPARISON ANALYSIS
============================================================

Comparing Run 1 vs Run 2:
────────────────────────────────────────────────────────────
✅ IDENTICAL: All 10475 vertices match exactly!

Comparing Run 1 vs Run 3:
────────────────────────────────────────────────────────────
✅ IDENTICAL: All 10475 vertices match exactly!

============================================================
🎯 FINAL VERDICT
============================================================

✅ DETERMINISTIC: All runs produced identical vertices!
   → Model output is perfectly reproducible
   → Measurements will be consistent for the same image
```

---

## 📁 Output Files

The test will save vertex arrays to: `vertex_test_results/`

```
vertex_test_results/
├── run_1_abc123.npy  (vertices from run 1)
├── run_2_def456.npy  (vertices from run 2)
└── run_3_xyz789.npy  (vertices from run 3)
```

You can load these later for manual inspection:

```python
import numpy as np

vertices_1 = np.load('vertex_test_results/run_1_abc123.npy')
vertices_2 = np.load('vertex_test_results/run_2_def456.npy')

# Check if identical
print(np.array_equal(vertices_1, vertices_2))
```

---

## 🔍 Expected Results

### Scenario 1: Perfectly Deterministic (Most Likely)

```
✅ IDENTICAL: All 10475 vertices match exactly!
Max difference: 0.0000000000 meters
```

**Meaning:** SAM-3D-Body is perfectly reproducible!

---

### Scenario 2: Minor Numerical Differences

```
⚠️  DIFFERENCES DETECTED:
Max difference: 0.0000000123 meters (0.000001 cm)
Mean difference: 0.0000000005 meters
Different values: 523/31425 (1.66%)
```

**Meaning:** Floating-point precision variations (acceptable, < 0.1mm)

---

### Scenario 3: Significant Randomness (Unlikely)

```
❌ DIFFERENCES DETECTED:
Max difference: 0.0150000000 meters (1.5 cm)
Mean difference: 0.0025000000 meters (0.25 cm)
Different values: 15000/31425 (47.77%)
```

**Meaning:** Model has significant randomness (needs investigation)

---

## ⚙️ Configuration

Edit the script to change test parameters:

```python
# In test_vertex_determinism.py (lines 15-18)

TEST_IMAGE_PATH = "/home/pj/Desktop/Monocular_3D_human_body/1000000058.jpg"
NUM_ITERATIONS = 3  # Change to 5 for more thorough testing
POLL_INTERVAL = 2   # Seconds between status checks
MAX_WAIT_TIME = 120 # Maximum wait time (seconds)
```

---

## 🐛 Troubleshooting

### "Cannot connect to server"
- Make sure backend is running: `python app.py`
- Check if port 5000 is in use: `lsof -i:5000`

### "Test image not found"
- Update `TEST_IMAGE_PATH` in the script
- Use any image from your collection

### "Timeout after 120s"
- Increase `MAX_WAIT_TIME` in the script
- Or use a smaller/simpler image

---

## 🎯 Why This Matters

**If deterministic:**
- ✅ Same photo → same measurements (reproducible)
- ✅ Good for quality assurance
- ✅ Good for A/B testing
- ✅ Scientific validity

**If non-deterministic:**
- ⚠️  Measurements might vary slightly
- ⚠️  Need to average multiple runs
- ⚠️  Less predictable for users

---

Ready to run! Just start the backend and execute the test script. 🚀
