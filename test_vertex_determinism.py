#!/usr/bin/env python3
"""
Test script to verify if SAM-3D-Body produces deterministic vertices.

This script uploads the same image multiple times and compares the resulting
3D mesh vertices to check if they are identical or vary across runs.
"""

import os
import sys
import time
import json
import requests
import numpy as np
from pathlib import Path


# Configuration
API_BASE_URL = "http://localhost:5000"
TEST_IMAGE_PATH = "/home/pj/Desktop/Monocular_3D_human_body/1000000058.jpg"
NUM_ITERATIONS = 3  # How many times to upload the same image
POLL_INTERVAL = 2  # Seconds between status checks
MAX_WAIT_TIME = 120  # Maximum seconds to wait for processing


def upload_image(image_path):
    """Upload an image and return the session ID."""
    print(f"📤 Uploading image: {Path(image_path).name}")
    
    with open(image_path, 'rb') as f:
        files = {'image': f}
        response = requests.post(f"{API_BASE_URL}/api/process", files=files)
    
    if response.status_code not in [200, 202]:
        raise Exception(f"Upload failed: {response.status_code} - {response.text}")
    
    data = response.json()
    session_id = data.get('session_id')
    
    if not session_id:
        raise Exception("No session_id returned from server")
    
    print(f"✅ Session created: {session_id}")
    return session_id


def wait_for_processing(session_id, max_wait=MAX_WAIT_TIME):
    """Poll session status until processing completes."""
    print(f"⏳ Waiting for processing to complete...")
    
    start_time = time.time()
    
    while time.time() - start_time < max_wait:
        response = requests.get(f"{API_BASE_URL}/api/sessions/{session_id}")
        
        if response.status_code == 404:
            raise Exception(f"Session {session_id} not found")
        
        if response.status_code != 200:
            raise Exception(f"Status check failed: {response.status_code}")
        
        data = response.json()
        status = data.get('status')
        
        print(f"   Status: {status}")
        
        if status == 'completed':
            print(f"✅ Processing completed in {time.time() - start_time:.1f}s")
            return data
        
        if status == 'failed':
            error = data.get('error', 'Unknown error')
            raise Exception(f"Processing failed: {error}")
        
        time.sleep(POLL_INTERVAL)
    
    raise Exception(f"Timeout after {max_wait}s")


def extract_vertices(session_data):
    """Extract vertex array from session data."""
    rig_data = session_data.get('rig_data', [])
    
    if not rig_data:
        raise Exception("No rig_data in session")
    
    # Get first person's mesh vertices
    person_0 = rig_data[0]
    mesh = person_0.get('mesh', {})
    vertices = mesh.get('vertices', [])
    
    if not vertices:
        raise Exception("No vertices in mesh data")
    
    # Convert to numpy array
    vertices_array = np.array(vertices, dtype=np.float64)
    
    print(f"📊 Extracted {len(vertices)} vertices (shape: {vertices_array.shape})")
    
    return vertices_array


def compare_vertices(vertices_list):
    """Compare multiple vertex arrays and report differences."""
    print(f"\n{'='*60}")
    print("📊 VERTEX COMPARISON ANALYSIS")
    print(f"{'='*60}\n")
    
    num_runs = len(vertices_list)
    
    if num_runs < 2:
        print("⚠️  Need at least 2 runs to compare")
        return
    
    # Use first run as reference
    reference = vertices_list[0]
    
    print(f"Reference: Run 1")
    print(f"Vertex count: {len(reference)}")
    print(f"Shape: {reference.shape}")
    print(f"First vertex: {reference[0]}")
    print(f"Last vertex: {reference[-1]}\n")
    
    # Compare each subsequent run to reference
    all_identical = True
    
    for i in range(1, num_runs):
        current = vertices_list[i]
        
        print(f"{'─'*60}")
        print(f"Comparing Run 1 vs Run {i+1}:")
        print(f"{'─'*60}")
        
        # Check shape
        if current.shape != reference.shape:
            print(f"❌ SHAPE MISMATCH: {reference.shape} vs {current.shape}")
            all_identical = False
            continue
        
        # Calculate differences
        diff = np.abs(reference - current)
        max_diff = np.max(diff)
        mean_diff = np.mean(diff)
        
        # Check if identical
        if max_diff == 0:
            print(f"✅ IDENTICAL: All {len(reference)} vertices match exactly!")
        else:
            all_identical = False
            
            # Analyze differences
            num_different = np.sum(diff > 0)
            percent_different = (num_different / diff.size) * 100
            
            print(f"❌ DIFFERENCES DETECTED:")
            print(f"   Max difference: {max_diff:.10f} meters ({max_diff*100:.6f} cm)")
            print(f"   Mean difference: {mean_diff:.10f} meters ({mean_diff*100:.6f} cm)")
            print(f"   Different values: {num_different}/{diff.size} ({percent_different:.2f}%)")
            
            # Find vertices with largest differences
            flat_diff = diff.flatten()
            largest_indices = np.argsort(flat_diff)[-5:][::-1]
            
            print(f"\n   Top 5 largest differences:")
            for idx in largest_indices:
                vertex_idx = idx // 3
                coord_idx = idx % 3
                coord_name = ['X', 'Y', 'Z'][coord_idx]
                
                ref_val = reference.flatten()[idx]
                cur_val = current.flatten()[idx]
                diff_val = abs(ref_val - cur_val)
                
                print(f"   • Vertex {vertex_idx}, {coord_name}: {diff_val:.10f} m "
                      f"({ref_val:.6f} → {cur_val:.6f})")
        
        print()
    
    # Final verdict
    print(f"{'='*60}")
    print("🎯 FINAL VERDICT")
    print(f"{'='*60}\n")
    
    if all_identical:
        print("✅ DETERMINISTIC: All runs produced identical vertices!")
        print("   → Model output is perfectly reproducible")
        print("   → Measurements will be consistent for the same image")
    else:
        print("⚠️  NON-DETERMINISTIC: Vertices vary across runs")
        print("   → Check if differences are due to:")
        print("      - Floating-point precision (acceptable if < 0.1mm)")
        print("      - Random seeds in model (needs investigation)")
        print("      - GPU non-determinism (minor, may be acceptable)")
    
    print()


def main():
    """Main test function."""
    print(f"\n{'='*60}")
    print("🧪 SAM-3D-Body Vertex Determinism Test")
    print(f"{'='*60}\n")
    
    # Check if test image exists
    if not os.path.exists(TEST_IMAGE_PATH):
        print(f"❌ Test image not found: {TEST_IMAGE_PATH}")
        print(f"   Please update TEST_IMAGE_PATH in the script")
        return 1
    
    # Check if server is running
    try:
        response = requests.get(f"{API_BASE_URL}/api/health", timeout=5)
        if response.status_code != 200:
            raise Exception("Health check failed")
        print(f"✅ Server is running at {API_BASE_URL}\n")
    except Exception as e:
        print(f"❌ Cannot connect to server: {e}")
        print(f"   Make sure backend is running (python app.py)")
        return 1
    
    # Run multiple uploads
    vertices_list = []
    session_ids = []
    
    for i in range(NUM_ITERATIONS):
        print(f"\n{'─'*60}")
        print(f"RUN {i+1}/{NUM_ITERATIONS}")
        print(f"{'─'*60}\n")
        
        try:
            # Upload image
            session_id = upload_image(TEST_IMAGE_PATH)
            session_ids.append(session_id)
            
            # Wait for processing
            session_data = wait_for_processing(session_id)
            
            # Extract vertices
            vertices = extract_vertices(session_data)
            vertices_list.append(vertices)
            
            print(f"✅ Run {i+1} completed successfully\n")
            
        except Exception as e:
            print(f"❌ Run {i+1} failed: {e}")
            return 1
    
    # Compare all vertex arrays
    compare_vertices(vertices_list)
    
    # Save results for manual inspection
    output_dir = Path("vertex_test_results")
    output_dir.mkdir(exist_ok=True)
    
    for i, (session_id, vertices) in enumerate(zip(session_ids, vertices_list), 1):
        output_file = output_dir / f"run_{i}_{session_id[:8]}.npy"
        np.save(output_file, vertices)
        print(f"💾 Saved: {output_file}")
    
    print(f"\n✅ Test completed! Check results above.\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
