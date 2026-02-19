#!/usr/bin/env python3
"""
Multi-Image Sanity Test for SAM-3D-Body

This script uploads different images and verifies that the model produces
significantly different 3D meshes for different inputs (sanity check).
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
TEST_IMAGES = [
    "/home/pj/Desktop/Monocular_3D_human_body/1000000058.jpg",
    "/home/pj/Desktop/Monocular_3D_human_body/WhatsApp Image 2026-02-07 at 12.27.01 PM.jpeg",
]
POLL_INTERVAL = 2  # Seconds between status checks
MAX_WAIT_TIME = 120  # Maximum seconds to wait for processing


def upload_image(image_path):
    """Upload an image and return the session ID."""
    print(f"📤 Uploading: {Path(image_path).name}")
    
    if not os.path.exists(image_path):
        raise FileNotFoundError(f"Image not found: {image_path}")
    
    with open(image_path, 'rb') as f:
        files = {'image': f}
        response = requests.post(f"{API_BASE_URL}/api/process", files=files)
    
    if response.status_code not in [200, 202]:
        raise Exception(f"Upload failed: {response.status_code} - {response.text}")
    
    data = response.json()
    session_id = data.get('session_id')
    
    if not session_id:
        raise Exception("No session_id returned from server")
    
    print(f"✅ Session: {session_id[:16]}...")
    return session_id


def wait_for_processing(session_id, max_wait=MAX_WAIT_TIME):
    """Poll session status until processing completes."""
    print(f"⏳ Processing...", end='', flush=True)
    
    start_time = time.time()
    
    while time.time() - start_time < max_wait:
        response = requests.get(f"{API_BASE_URL}/api/sessions/{session_id}")
        
        if response.status_code == 404:
            raise Exception(f"Session {session_id} not found")
        
        if response.status_code != 200:
            raise Exception(f"Status check failed: {response.status_code}")
        
        data = response.json()
        status = data.get('status')
        
        if status == 'completed':
            elapsed = time.time() - start_time
            print(f" ✅ Done ({elapsed:.1f}s)")
            return data
        
        if status == 'failed':
            error = data.get('error', 'Unknown error')
            raise Exception(f"Processing failed: {error}")
        
        print('.', end='', flush=True)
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
    
    print(f"📊 Vertices: {len(vertices):,} (shape: {vertices_array.shape})")
    print(f"   First: [{vertices_array[0, 0]:.6f}, {vertices_array[0, 1]:.6f}, {vertices_array[0, 2]:.6f}]")
    print(f"   Last:  [{vertices_array[-1, 0]:.6f}, {vertices_array[-1, 1]:.6f}, {vertices_array[-1, 2]:.6f}]")
    
    return vertices_array


def compare_different_images(vertices_list, image_names):
    """Compare vertices from different images to verify they're different."""
    print(f"\n{'='*70}")
    print("📊 MULTI-IMAGE COMPARISON ANALYSIS")
    print(f"{'='*70}\n")
    
    num_images = len(vertices_list)
    
    if num_images < 2:
        print("⚠️  Need at least 2 images to compare")
        return
    
    # Compare all pairs
    comparison_count = 0
    all_comparisons_pass = True
    
    for i in range(num_images):
        for j in range(i + 1, num_images):
            comparison_count += 1
            
            img1 = image_names[i]
            img2 = image_names[j]
            v1 = vertices_list[i]
            v2 = vertices_list[j]
            
            print(f"{'─'*70}")
            print(f"COMPARISON {comparison_count}: {img1} vs {img2}")
            print(f"{'─'*70}")
            
            # Check if same shape
            if v1.shape != v2.shape:
                print(f"✅ DIFFERENT MESH TOPOLOGIES:")
                print(f"   Image 1: {v1.shape[0]:,} vertices")
                print(f"   Image 2: {v2.shape[0]:,} vertices")
                print(f"   → This is NORMAL (different people/poses have different mesh complexity)")
                print(f"   → Sanity check: PASSED ✅\n")
                continue
            
            # Same shape, compare coordinates
            print(f"ℹ️  Same vertex count: {v1.shape[0]:,}")
            
            # Calculate differences
            diff = np.abs(v1 - v2)
            max_diff = np.max(diff)
            mean_diff = np.mean(diff)
            median_diff = np.median(diff)
            
            # Count significantly different values
            significant_threshold = 0.001  # 1mm
            sig_different = np.sum(diff > significant_threshold)
            total_values = diff.size
            percent_different = (sig_different / total_values) * 100
            
            print(f"\n📐 Coordinate Differences:")
            print(f"   Max:    {max_diff:.6f} m  ({max_diff*100:.2f} cm)")
            print(f"   Mean:   {mean_diff:.6f} m  ({mean_diff*100:.2f} cm)")
            print(f"   Median: {median_diff:.6f} m  ({median_diff*100:.2f} cm)")
            print(f"   Values > 1mm: {sig_different:,}/{total_values:,} ({percent_different:.1f}%)")
            
            # Sanity check thresholds
            MIN_MEAN_DIFF = 0.01  # 1 cm average difference
            MIN_MAX_DIFF = 0.05   # 5 cm maximum difference
            MIN_PERCENT_DIFF = 50  # At least 50% of values should differ
            
            passed = True
            reasons = []
            
            if mean_diff < MIN_MEAN_DIFF:
                passed = False
                reasons.append(f"mean diff too small ({mean_diff*100:.2f} cm < {MIN_MEAN_DIFF*100} cm)")
            
            if max_diff < MIN_MAX_DIFF:
                passed = False
                reasons.append(f"max diff too small ({max_diff*100:.2f} cm < {MIN_MAX_DIFF*100} cm)")
            
            if percent_different < MIN_PERCENT_DIFF:
                passed = False
                reasons.append(f"too few differences ({percent_different:.1f}% < {MIN_PERCENT_DIFF}%)")
            
            print(f"\n🎯 Sanity Check:")
            if passed:
                print(f"   ✅ PASSED - Images produce significantly different meshes")
                print(f"   → Model is working correctly (different inputs → different outputs)")
            else:
                print(f"   ❌ FAILED - Differences too small!")
                print(f"   Reasons:")
                for reason in reasons:
                    print(f"      • {reason}")
                print(f"   → Model might be returning similar/cached meshes")
                all_comparisons_pass = False
            
            # Show most different vertices
            print(f"\n   Top 5 most different vertices:")
            flat_diff = diff.flatten()
            largest_indices = np.argsort(flat_diff)[-5:][::-1]
            
            for idx in largest_indices:
                vertex_idx = idx // 3
                coord_idx = idx % 3
                coord_name = ['X', 'Y', 'Z'][coord_idx]
                
                v1_val = v1.flatten()[idx]
                v2_val = v2.flatten()[idx]
                diff_val = abs(v1_val - v2_val)
                
                print(f"      • Vertex {vertex_idx}, {coord_name}: {diff_val:.6f} m "
                      f"({v1_val:.4f} → {v2_val:.4f})")
            
            print()
    
    # Final verdict
    print(f"{'='*70}")
    print("🎯 FINAL VERDICT")
    print(f"{'='*70}\n")
    
    if all_comparisons_pass:
        print("✅ SANITY CHECK PASSED!")
        print("   → All image pairs produce significantly different meshes")
        print("   → Model correctly distinguishes between different inputs")
        print("   → Pipeline is working as expected")
    else:
        print("⚠️  SANITY CHECK FAILED!")
        print("   → Some images produced similar meshes (unexpected)")
        print("   → Model might be returning cached or default meshes")
        print("   → Investigate model inference logic")
    
    print()


def main():
    """Main test function."""
    print(f"\n{'='*70}")
    print("🧪 SAM-3D-Body Multi-Image Sanity Test")
    print(f"{'='*70}\n")
    
    # Check if server is running
    try:
        response = requests.get(f"{API_BASE_URL}/api/health", timeout=5)
        if response.status_code != 200:
            raise Exception("Health check failed")
        print(f"✅ Server running at {API_BASE_URL}\n")
    except Exception as e:
        print(f"❌ Cannot connect to server: {e}")
        print(f"   Make sure backend is running (python app.py)")
        return 1
    
    # Check test images exist
    print(f"🖼️  Test Images:")
    for i, img_path in enumerate(TEST_IMAGES, 1):
        if not os.path.exists(img_path):
            print(f"   {i}. ❌ NOT FOUND: {Path(img_path).name}")
            print(f"      Path: {img_path}")
            return 1
        else:
            size_mb = os.path.getsize(img_path) / (1024 * 1024)
            print(f"   {i}. ✅ {Path(img_path).name} ({size_mb:.1f} MB)")
    
    print()
    
    # Process all images
    vertices_list = []
    image_names = []
    
    for i, image_path in enumerate(TEST_IMAGES, 1):
        print(f"\n{'─'*70}")
        print(f"IMAGE {i}/{len(TEST_IMAGES)}: {Path(image_path).name}")
        print(f"{'─'*70}\n")
        
        try:
            # Upload image
            session_id = upload_image(image_path)
            
            # Wait for processing
            session_data = wait_for_processing(session_id)
            
            # Extract vertices
            vertices = extract_vertices(session_data)
            vertices_list.append(vertices)
            image_names.append(Path(image_path).name)
            
        except Exception as e:
            print(f"\n❌ Failed to process {Path(image_path).name}: {e}")
            return 1
    
    # Compare all pairs
    compare_different_images(vertices_list, image_names)
    
    # Save results
    output_dir = Path("multi_image_test_results")
    output_dir.mkdir(exist_ok=True)
    
    for i, (name, vertices) in enumerate(zip(image_names, vertices_list), 1):
        clean_name = name.replace(' ', '_').replace('.jpg', '').replace('.jpeg', '')
        output_file = output_dir / f"{clean_name}.npy"
        np.save(output_file, vertices)
        print(f"💾 Saved: {output_file}")
    
    print(f"\n✅ Test completed!\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
