# Complete Running Commands for 8GB GPUs

This guide provides all commands needed to run SAM 3D Body Editor on an 8GB GPU using **Lightweight Mode**.

---

## 🚀 Quick Start (Copy-Paste Ready)

### 1. Initial Setup (One-time only)

```bash
# Navigate to project directory
cd /home/pj/Desktop/Monocular_3D_human_body

# Create conda environment with Python 3.10
conda create -n sam_3d_body python=3.10 -y

# Activate environment
conda activate sam_3d_body

# Install Python dependencies
pip install -r requirements.txt

# Install frontend dependencies
cd frontend
npm install
cd ..
```

---

## 🎮 Running the Application

You need **TWO terminals** running simultaneously.

### Terminal 1: Backend Server (Flask)

```bash
# Navigate to project folder
cd /home/pj/Desktop/Monocular_3D_human_body

# Activate conda environment
conda activate sam_3d_body

# Enable LIGHTWEIGHT MODE for 8GB GPU
export LIGHTWEIGHT_MODE=true

# Start backend server
python app.py
```

**Expected output:**
```
Loading SAM-3D-Body model...
[LIGHTWEIGHT MODE] Disabling FOV estimator to save VRAM
Model loaded successfully!
 * Running on http://0.0.0.0:5000
```

---

### Terminal 2: Frontend Dev Server (React)

```bash
# Navigate to frontend folder
cd /home/pj/Desktop/Monocular_3D_human_body/frontend

# Start Vite dev server
npm run dev
```

**Expected output:**
```
VITE v5.x.x ready in xxx ms

➜  Local:   http://localhost:5173/
➜  Network: http://192.168.x.x:5173/
```

---

## 🌐 Access the Application

Open your browser and go to:
```
http://localhost:5173
```

---

## 🛑 Stopping the Application

**Terminal 1 (Backend):**
```bash
# Press Ctrl+C
```

**Terminal 2 (Frontend):**
```bash
# Press Ctrl+C
```

---

## 📊 Memory Usage Comparison

| Mode | VRAM Usage | Components Loaded |
|------|------------|-------------------|
| **Standard** | ~6-8GB | SAM-3D-Body + VitDet + MoGe2 |
| **Lightweight** | ~4-5GB | SAM-3D-Body + VitDet only |

**What's disabled in Lightweight Mode:**
- MoGe2 FOV estimator (uses default focal length instead)
- Reduces VRAM by ~2-3GB

---

## 🔧 Alternative: All-in-One Command

Create a script to run both servers:

```bash
# Create launcher script
cat > run_lightweight.sh << 'EOF'
#!/bin/bash
cd /home/pj/Desktop/Monocular_3D_human_body

# Activate conda
source $(conda info --base)/etc/profile.d/conda.sh
conda activate sam_3d_body

# Enable lightweight mode
export LIGHTWEIGHT_MODE=true

# Start backend in background
python app.py &
BACKEND_PID=$!

# Wait for backend to initialize
sleep 10

# Start frontend
cd frontend
npm run dev

# Cleanup on exit
trap "kill $BACKEND_PID" EXIT
EOF

chmod +x run_lightweight.sh
```

**Run it:**
```bash
./run_lightweight.sh
```

---

## 🐛 Troubleshooting

### If you see "CUDA out of memory":
```bash
# Close other GPU applications
# Or reduce batch processing (it processes one person at a time already)
```

### If conda environment fails to activate:
```bash
# Initialize conda for bash
conda init bash
# Restart terminal
source ~/.bashrc
```

### If frontend port 5173 is busy:
```bash
# Edit frontend/vite.config.js and change port to 5174
# Or kill the process using the port
lsof -ti:5173 | xargs kill -9
```

---

## 📝 Environment Variables Reference

| Variable | Value | Effect |
|----------|-------|--------|
| `LIGHTWEIGHT_MODE` | `true` | Disables MoGe2, saves ~2-3GB VRAM |
| `SESSION_DB_PATH` | `/custom/path.db` | Custom session database location |

---

## ✅ Success Checklist

- [ ] Conda environment created and activated
- [ ] Dependencies installed (Python + Node.js)
- [ ] Backend running on port 5000
- [ ] Frontend running on port 5173
- [ ] Can access http://localhost:5173 in browser
- [ ] LIGHTWEIGHT_MODE enabled for 8GB GPU
