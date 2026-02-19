"""
Pipeline Logger for SAM-3D-Body

This module provides comprehensive logging of all pipeline components,
including inputs, outputs, and intermediate results.

Enable logging: export PIPELINE_LOGGING=true
"""

import os
import json
import cv2
import numpy as np
from pathlib import Path
from datetime import datetime
from typing import Any, Dict, Optional


class PipelineLogger:
    """Logger for SAM-3D-Body processing pipeline."""
    
    def __init__(self, session_id: str, enabled: bool = None):
        """
        Initialize pipeline logger.
        
        Args:
            session_id: Unique session identifier
            enabled: Override environment variable (default: check PIPELINE_LOGGING)
        """
        if enabled is None:
            enabled = os.getenv('PIPELINE_LOGGING', 'false').lower() == 'true'
        
        self.session_id = session_id
        self.enabled = enabled
        self.log_dir = Path("pipeline_logs") / f"session_{session_id}"
        self.step_counter = 0
        
        if self.enabled:
            self.log_dir.mkdir(parents=True, exist_ok=True)
            print(f"[PipelineLogger] Logging enabled: {self.log_dir}")
    
    def _make_serializable(self, obj: Any) -> Any:
        """Convert object to JSON-serializable format."""
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        elif isinstance(obj, np.integer):
            return int(obj)
        elif isinstance(obj, np.floating):
            return float(obj)
        elif isinstance(obj, dict):
            return {key: self._make_serializable(value) for key, value in obj.items()}
        elif isinstance(obj, (list, tuple)):
            return [self._make_serializable(item) for item in obj]
        else:
            return obj
    
    def log_image(self, image: np.ndarray, filename: str, description: str = ""):
        """Save image to log directory."""
        if not self.enabled:
            return
        
        filepath = self.log_dir / filename
        try:
            cv2.imwrite(str(filepath), image)
            print(f"[PipelineLogger] Saved image: {filename} {description}")
        except Exception as e:
            print(f"[PipelineLogger] Failed to save image {filename}: {e}")
    
    def log_json(self, data: Dict, filename: str, description: str = ""):
        """Save JSON data to log directory."""
        if not self.enabled:
            return
        
        filepath = self.log_dir / filename
        try:
            serializable_data = self._make_serializable(data)
            with open(filepath, 'w') as f:
                json.dump(serializable_data, f, indent=2)
            print(f"[PipelineLogger] Saved JSON: {filename} {description}")
        except Exception as e:
            print(f"[PipelineLogger] Failed to save JSON {filename}: {e}")
    
    def log_numpy(self, array: np.ndarray, filename: str, description: str = ""):
        """Save numpy array as .npy file."""
        if not self.enabled:
            return
        
        filepath = self.log_dir / filename
        try:
            np.save(filepath, array)
            print(f"[PipelineLogger] Saved numpy: {filename} (shape: {array.shape}) {description}")
        except Exception as e:
            print(f"[PipelineLogger] Failed to save numpy {filename}: {e}")
    
    def log_text(self, text: str, filename: str, description: str = ""):
        """Save text to log directory."""
        if not self.enabled:
            return
        
        filepath = self.log_dir / filename
        try:
            with open(filepath, 'w') as f:
                f.write(text)
            print(f"[PipelineLogger] Saved text: {filename} {description}")
        except Exception as e:
            print(f"[PipelineLogger] Failed to save text {filename}: {e}")
    
    def log_step(self, step_name: str, data: Dict, description: str = ""):
        """Log a pipeline step with auto-incrementing counter."""
        if not self.enabled:
            return
        
        self.step_counter += 1
        filename = f"{self.step_counter:02d}_{step_name}.json"
        self.log_json(data, filename, f"({description})")
    
    def log_metadata(self, **kwargs):
        """Log session metadata."""
        if not self.enabled:
            return
        
        metadata = {
            'session_id': self.session_id,
            'timestamp': datetime.now().isoformat(),
            **kwargs
        }
        self.log_json(metadata, "00_metadata.json", "(session info)")
    
    def create_summary(self):
        """Create human-readable summary of pipeline execution."""
        if not self.enabled:
            return
        
        summary_lines = [
            "="*80,
            f"SAM-3D-Body Pipeline Execution Summary",
            "="*80,
            f"Session ID: {self.session_id}",
            f"Timestamp: {datetime.now().isoformat()}",
            f"Log Directory: {self.log_dir}",
            "",
            "Pipeline Steps:",
            ""
        ]
        
        # List all files in log directory
        for filepath in sorted(self.log_dir.glob("*")):
            if filepath.name == "debug_summary.txt":
                continue
            
            size_kb = filepath.stat().st_size / 1024
            summary_lines.append(f"  {filepath.name:<40} ({size_kb:>8.2f} KB)")
        
        summary_lines.extend([
            "",
            "="*80,
            f"Total files: {len(list(self.log_dir.glob('*'))) - 1}",
            "="*80,
        ])
        
        summary_text = "\n".join(summary_lines)
        self.log_text(summary_text, "debug_summary.txt", "(execution summary)")
        
        return summary_text
