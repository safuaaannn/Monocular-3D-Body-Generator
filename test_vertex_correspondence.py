#!/usr/bin/env python3
"""
Vertex Correspondence Test for SAM-3D-Body

This script verifies if the same vertex index maps to the same anatomical
body part across different images/meshes.
"""

import sys
import numpy as np
from pathlib import Path


# Configuration
MESH_DIR = Path("multi_image_test_results")
MESH_FILES = [
    "1000000058.npy",
    "WhatsApp_Image_2026-02-07_at_12.27.01_PM.npy",
]
NUM_SAMPLE_VERTICES = 100  # How many vertices to sample for testing
CORRESPONDENCE_THRESHOLD = 0.15  # 15% relative position difference = same body part


def load_mesh(filepath):
    """Load mesh vertices from .npy file."""
    if not filepath.exists():
        raise FileNotFoundError(f"Mesh file not found: {filepath}")
    
    vertices = np.load(filepath)
    print(f"✅ Loaded: {filepath.name}")
    print(f"   Vertices: {len(vertices):,} | Shape: {vertices.shape}")
    
    return vertices


def calculate_body_bounds(vertices):
    """Calculate height and bounding box of the mesh."""
    min_y = vertices[:, 1].min()  # Ground level
    max_y = vertices[:, 1].max()  # Head top
    height = max_y - min_y
    
    # Bounding box
    min_x = vertices[:, 0].min()
    max_x = vertices[:, 0].max()
    min_z = vertices[:, 2].min()
    max_z = vertices[:, 2].max()
    
    return {
        'height': height,
        'ground': min_y,
        'head': max_y,
        'bbox_x': (min_x, max_x),
        'bbox_z': (min_z, max_z),
    }


def normalize_vertex_position(vertex, bounds):
    """Normalize vertex position relative to body dimensions."""
    # Normalize Y (height) from 0 (ground) to 1 (head)
    norm_y = (vertex[1] - bounds['ground']) / bounds['height']
    
    # Normalize X (left-right) from -1 (left) to 1 (right)
    x_center = (bounds['bbox_x'][0] + bounds['bbox_x'][1]) / 2
    x_range = bounds['bbox_x'][1] - bounds['bbox_x'][0]
    norm_x = (vertex[0] - x_center) / (x_range / 2) if x_range > 0 else 0
    
    # Normalize Z (front-back) from -1 (back) to 1 (front)
    z_center = (bounds['bbox_z'][0] + bounds['bbox_z'][1]) / 2
    z_range = bounds['bbox_z'][1] - bounds['bbox_z'][0]
    norm_z = (vertex[2] - z_center) / (z_range / 2) if z_range > 0 else 0
    
    return np.array([norm_x, norm_y, norm_z])


def get_body_region_name(norm_position):
    """Determine anatomical region from normalized position."""
    x, y, z = norm_position
    
    # Vertical regions (based on Y coordinate)
    if y > 0.85:
        vertical = "Head/Upper Neck"
    elif y > 0.70:
        vertical = "Neck/Upper Chest"
    elif y > 0.55:
        vertical = "Mid Torso/Chest"
    elif y > 0.40:
        vertical = "Abdomen/Waist"
    elif y > 0.25:
        vertical = "Hip/Upper Thigh"
    elif y > 0.15:
        vertical = "Thigh/Knee"
    elif y > 0.05:
        vertical = "Lower Leg/Calf"
    else:
        vertical = "Ankle/Foot"
    
    # Horizontal regions (based on X coordinate)
    if abs(x) > 0.3:
        if x > 0:
            horizontal = "Left Arm/Side"
        else:
            horizontal = "Right Arm/Side"
    else:
        horizontal = "Center/Torso"
    
    # Depth (based on Z coordinate)
    if abs(z) > 0.4:
        depth = "Front" if z > 0 else "Back"
    else:
        depth = "Mid"
    
    return f"{vertical} ({horizontal}, {depth})"


def test_vertex_correspondence(meshes, mesh_names):
    """Test if corresponding vertices map to the same body parts."""
    print(f"\n{'='*80}")
    print("🔍 VERTEX CORRESPONDENCE ANALYSIS")
    print(f"{'='*80}\n")
    
    # Calculate bounds for each mesh
    bounds_list = []
    for i, mesh in enumerate(meshes):
        bounds = calculate_body_bounds(mesh)
        print(f"Mesh {i+1} ({mesh_names[i]}):")
        print(f"   Height: {bounds['height']:.3f} m ({bounds['height']*100:.1f} cm)")
        print(f"   Ground: Y = {bounds['ground']:.3f} m")
        print(f"   Head:   Y = {bounds['head']:.3f} m\n")
        bounds_list.append(bounds)
    
    # Sample vertex indices
    num_vertices = len(meshes[0])
    sample_indices = np.linspace(0, num_vertices - 1, NUM_SAMPLE_VERTICES, dtype=int)
    
    print(f"Sampling {NUM_SAMPLE_VERTICES} vertices (indices from 0 to {num_vertices-1})...\n")
    
    # Test correspondence
    correspondences = []
    
    print(f"{'─'*80}")
    print(f"COMPARING VERTEX POSITIONS (normalized by body dimensions)")
    print(f"{'─'*80}\n")
    
    for idx in sample_indices[:10]:  # Show first 10 in detail
        v1 = meshes[0][idx]
        v2 = meshes[1][idx]
        
        # Normalize positions
        norm1 = normalize_vertex_position(v1, bounds_list[0])
        norm2 = normalize_vertex_position(v2, bounds_list[1])
        
        # Calculate difference
        diff = np.linalg.norm(norm1 - norm2)
        
        # Get body regions
        region1 = get_body_region_name(norm1)
        region2 = get_body_region_name(norm2)
        
        # Check if same region
        is_corresponding = diff < CORRESPONDENCE_THRESHOLD
        correspondences.append(is_corresponding)
        
        # Display
        status = "✅" if is_corresponding else "❌"
        print(f"Vertex {idx:5d}:")
        print(f"   Mesh 1: [{v1[0]:7.3f}, {v1[1]:7.3f}, {v1[2]:7.3f}] → {region1}")
        print(f"   Mesh 2: [{v2[0]:7.3f}, {v2[1]:7.3f}, {v2[2]:7.3f}] → {region2}")
        print(f"   Normalized diff: {diff:.4f} {status}")
        print()
    
    # Process remaining vertices silently
    for idx in sample_indices[10:]:
        v1 = meshes[0][idx]
        v2 = meshes[1][idx]
        norm1 = normalize_vertex_position(v1, bounds_list[0])
        norm2 = normalize_vertex_position(v2, bounds_list[1])
        diff = np.linalg.norm(norm1 - norm2)
        is_corresponding = diff < CORRESPONDENCE_THRESHOLD
        correspondences.append(is_corresponding)
    
    # Calculate statistics
    total_tested = len(correspondences)
    num_corresponding = sum(correspondences)
    correspondence_rate = (num_corresponding / total_tested) * 100
    
    # Calculate average normalized difference
    all_diffs = []
    for idx in sample_indices:
        v1 = meshes[0][idx]
        v2 = meshes[1][idx]
        norm1 = normalize_vertex_position(v1, bounds_list[0])
        norm2 = normalize_vertex_position(v2, bounds_list[1])
        diff = np.linalg.norm(norm1 - norm2)
        all_diffs.append(diff)
    
    avg_diff = np.mean(all_diffs)
    median_diff = np.median(all_diffs)
    max_diff = np.max(all_diffs)
    
    # Results
    print(f"{'='*80}")
    print("📊 CORRESPONDENCE STATISTICS")
    print(f"{'='*80}\n")
    
    print(f"Vertices tested: {total_tested}")
    print(f"Corresponding vertices: {num_corresponding}/{total_tested} ({correspondence_rate:.1f}%)")
    print(f"\nNormalized position differences:")
    print(f"   Mean:   {avg_diff:.4f}")
    print(f"   Median: {median_diff:.4f}")
    print(f"   Max:    {max_diff:.4f}")
    print(f"   Threshold for correspondence: {CORRESPONDENCE_THRESHOLD:.4f}")
    
    # Final verdict
    print(f"\n{'='*80}")
    print("🎯 FINAL VERDICT")
    print(f"{'='*80}\n")
    
    if correspondence_rate >= 80:
        print("✅ STRONG VERTEX CORRESPONDENCE DETECTED!")
        print(f"   → {correspondence_rate:.1f}% of vertices map to the same body regions")
        print("   → Vertex indices have semantic meaning")
        print("   → Same index = same anatomical part across different meshes")
        print("\n💡 This means:")
        print("   • Vertex 0 always represents the same body part (e.g., head top)")
        print("   • Vertex 5000 always represents the same body part (e.g., left hip)")
        print("   • You can track specific body parts by vertex index")
    elif correspondence_rate >= 50:
        print("⚠️  PARTIAL VERTEX CORRESPONDENCE")
        print(f"   → {correspondence_rate:.1f}% of vertices map to similar body regions")
        print("   → Some semantic meaning, but not perfect")
        print("   → May vary slightly based on pose/body shape")
    else:
        print("❌ NO CLEAR VERTEX CORRESPONDENCE")
        print(f"   → Only {correspondence_rate:.1f}% of vertices map to same regions")
        print("   → Vertex indices may be random or pose-dependent")
        print("   → Cannot reliably track body parts by vertex index")
    
    print()


def main():
    """Main test function."""
    print(f"\n{'='*80}")
    print("🧪 SAM-3D-Body Vertex Correspondence Test")
    print(f"{'='*80}\n")
    
    # Check if mesh files exist
    mesh_paths = []
    for filename in MESH_FILES:
        filepath = MESH_DIR / filename
        if not filepath.exists():
            print(f"❌ Mesh file not found: {filepath}")
            print(f"   Run test_multi_image_sanity.py first to generate meshes")
            return 1
        mesh_paths.append(filepath)
    
    # Load meshes
    print("📂 Loading meshes...\n")
    meshes = []
    for path in mesh_paths:
        mesh = load_mesh(path)
        meshes.append(mesh)
    
    # Check if meshes have same vertex count
    vertex_counts = [len(m) for m in meshes]
    if len(set(vertex_counts)) > 1:
        print(f"\n❌ Meshes have different vertex counts: {vertex_counts}")
        print("   Cannot test correspondence with different topologies")
        return 1
    
    print(f"\n✅ Both meshes have {vertex_counts[0]:,} vertices\n")
    
    # Run correspondence test
    test_vertex_correspondence(meshes, [p.stem for p in mesh_paths])
    
    print(f"✅ Test completed!\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
