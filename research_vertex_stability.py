import os
import time
import requests
import numpy as np
import json
from pathlib import Path

# Configuration
API_BASE_URL = "http://localhost:5000"
TEST_IMAGES = [
    "test1.jpeg",
    "test2.jpeg",
    "test3.jpeg",
    "test4.jpg"
]

# Stable Keypoints to use as Anchors (MHR70 names)
ANCHOR_KEYPOINTS = [
    "nose",
    "left_eye",
    "right_eye",
    "left_shoulder",
    "right_shoulder",
    "left_elbow",
    "right_elbow",
    "left_wrist",
    "right_wrist",
    "left_hip",
    "right_hip",
    "left_knee",
    "right_knee",
    "left_ankle",
    "right_ankle"
]

# MHR70 Keypoint Names (ordered list matching the 70 keypoints output)
MHR70_NAMES = [
    'nose', 'left_eye', 'right_eye', 'left_ear', 'right_ear', 
    'left_shoulder', 'right_shoulder', 'left_elbow', 'right_elbow', 
    'left_hip', 'right_hip', 'left_knee', 'right_knee', 
    'left_ankle', 'right_ankle', 'left_big_toe', 'left_small_toe', 'left_heel', 
    'right_big_toe', 'right_small_toe', 'right_heel', 
    'right_thumb4', 'right_thumb3', 'right_thumb2', 'right_thumb_third_joint', 
    'right_forefinger4', 'right_forefinger3', 'right_forefinger2', 'right_forefinger_third_joint', 
    'right_middle_finger4', 'right_middle_finger3', 'right_middle_finger2', 'right_middle_finger_third_joint', 
    'right_ring_finger4', 'right_ring_finger3', 'right_ring_finger2', 'right_ring_finger_third_joint', 
    'right_pinky_finger4', 'right_pinky_finger3', 'right_pinky_finger2', 'right_pinky_finger_third_joint', 
    'right_wrist', 
    'left_thumb4', 'left_thumb3', 'left_thumb2', 'left_thumb_third_joint', 
    'left_forefinger4', 'left_forefinger3', 'left_forefinger2', 'left_forefinger_third_joint', 
    'left_middle_finger4', 'left_middle_finger3', 'left_middle_finger2', 'left_middle_finger_third_joint', 
    'left_ring_finger4', 'left_ring_finger3', 'left_ring_finger2', 'left_ring_finger_third_joint', 
    'left_pinky_finger4', 'left_pinky_finger3', 'left_pinky_finger2', 'left_pinky_finger_third_joint', 
    'left_wrist', 
    'left_olecranon', 'right_olecranon', 
    'left_cubital_fossa', 'right_cubital_fossa', 
    'left_acromion', 'right_acromion', 'neck'
]

def upload_and_wait(image_path):
    """Uploads an image and waits for processing to complete."""
    print(f"📤 Uploading {image_path}...")
    with open(image_path, 'rb') as f:
        response = requests.post(f"{API_BASE_URL}/api/process", files={'image': f})
    
    if response.status_code != 202:
        print(f"❌ Upload failed: {response.text}")
        return None
    
    session_id = response.json()['session_id']
    print(f"   Session ID: {session_id}")
    
    # Poll for status
    for _ in range(60):  # Wait up to 120s
        time.sleep(2)
        status_resp = requests.get(f"{API_BASE_URL}/api/sessions/{session_id}")
        data = status_resp.json()
        status = data.get('status')
        
        if status == 'completed':
            print("   ✅ Processing complete.")
            return data.get('rig_data', [])
        elif status == 'failed':
            print(f"   ❌ Processing failed: {data.get('error')}")
            return None
            
    print("   ❌ Timeout waiting for processing.")
    return None

def find_nearest_vertex(vertices, target_point):
    """Finds the index of the vertex closest to the target point."""
    distances = np.linalg.norm(vertices - target_point, axis=1)
    min_idx = np.argmin(distances)
    return min_idx, distances[min_idx]

def run_research():
    results = {}
    
    # 1. Process all images
    for img_name in TEST_IMAGES:
        if not os.path.exists(img_name):
            print(f"⚠️ Image {img_name} not found. Skipping.")
            continue
            
        rig_data = upload_and_wait(img_name)
        if not rig_data:
            continue
            
        # Assume 1 person per image
        person_data = rig_data[0]
        
        # Extract vertices
        if 'mesh' in person_data and 'vertices' in person_data['mesh']:
            vertices = np.array(person_data['mesh']['vertices'])
        else:
            print(f"❌ Missing vertices in {img_name}")
            continue

        # Extract Keypoints (List of dicts -> Dict Name:Pos)
        if 'keypoints' in person_data:
            kp_list = person_data['keypoints']
            keypoints_dict = {item['name']: np.array(item['position']) for item in kp_list}
        else:
            print(f"❌ Missing keypoints in {img_name}")
            continue

        results[img_name] = {
            'vertices': vertices,
            'keypoint_map': keypoints_dict
        }

    if not results:
        print("❌ No results obtained.")
        return

    # 2. Analyze Stability
    print("\n🔬 ANALYSIS: VERTEX SEMANTIC STABILITY")
    print("=" * 60)
    
    ref_img = TEST_IMAGES[0]
    if ref_img not in results:
        print(f"❌ Reference image {ref_img} failed processing.")
        return

    ref_data = results[ref_img]
    ref_vertices = ref_data['vertices']
    ref_kp_map = ref_data['keypoint_map']
    
    # Identify "Anchor Vertices" in Reference Image
    anchor_vertex_indices = {}
    
    print(f"\n1️⃣ Establishing Benchmarks using {ref_img}...")
    for kp_name in ANCHOR_KEYPOINTS:
        if kp_name not in ref_kp_map:
            continue
        
        kp_pos = ref_kp_map[kp_name]
        
        # Find closest vertex in Reference Image
        v_idx, dist = find_nearest_vertex(ref_vertices, kp_pos)
        anchor_vertex_indices[kp_name] = v_idx
        
        print(f"   • {kp_name:15s} → Closest Vertex Index: {v_idx:5d} (Dist: {dist*100:.2f} cm)")

    # 3. Test Stability on Other Images
    print("\n2️⃣ Testing Stability on Other Images...")
    
    stability_scores = []
    
    print(f"{'Image':<20} | {'Keypoint':<15} | {'V_Index':<8} | {'Dist to KP (cm)':<15} | {'Verdict'}")
    print("-" * 80)
    
    for img_name in TEST_IMAGES[1:]:
        if img_name not in results:
            continue
            
        test_data = results[img_name]
        test_vertices = test_data['vertices']
        test_kp_map = test_data['keypoint_map']
        
        for kp_name, v_idx in anchor_vertex_indices.items():
            if kp_name not in test_kp_map:
                continue
                
            target_kp_pos = test_kp_map[kp_name]
            
            # Where is Vertex[v_idx] in this new image?
            if v_idx >= len(test_vertices):
                print(f"❌ Vertex index {v_idx} out of bounds for {img_name}")
                continue
                
            actual_v_pos = test_vertices[v_idx]
            
            # Distance from this specific vertex to the Keypoint
            distance = np.linalg.norm(actual_v_pos - target_kp_pos)
            
            # Threshold: < 2cm is Excellent, < 5cm is Acceptable, > 5cm is Unstable
            if distance < 0.02:
                verdict = "✅ STABLE"
                stability_scores.append(1)
            elif distance < 0.05:
                verdict = "⚠️ OKAY"
                stability_scores.append(0.5)
            else:
                verdict = "❌ UNSTABLE"
                stability_scores.append(0)
                
            print(f"{img_name:<20} | {kp_name:<15} | {v_idx:<8d} | {distance*100:6.2f} cm        | {verdict}")

    # 4. Final Conclusion
    avg_score = np.mean(stability_scores) if stability_scores else 0
    print("\n" + "=" * 60)
    print("🏁 FINAL CONCLUSION")
    print("=" * 60)
    
    if avg_score > 0.9:
        print("✅ VERTEX TOPOLOGY IS STABLE")
        print("   Research confirms: Vertex indices consistently map to the same anatomical locations.")
        print("   You CAN rely on vertex indices to track body parts.")
    elif avg_score > 0.6:
        print("⚠️ VERTEX TOPOLOGY IS MOSTLY STABLE")
        print("   Vertices stay roughly in the same area, but drift slightly (2-5cm).")
        print("   Okay for general regions, risky for precise landmarks.")
    else:
        print("❌ VERTEX TOPOLOGY IS UNSTABLE")
        print("   Vertex indices DO NOT consistently map to the same body parts.")
        print("   Do NOT rely on vertex indices. Use Keypoints instead.")

if __name__ == "__main__":
    run_research()
