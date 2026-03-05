"""Multi-GPU strategy for distributed inference"""
import os
from typing import List, Dict, Optional
import torch

from app.config import settings


class GPUManager:
    """Manage GPU allocation and load balancing across multiple GPUs"""
    
    def __init__(self):
        """Initialize GPU manager"""
        self.available_gpus = self._detect_gpus()
        self.current_gpu_idx = 0
    
    def _detect_gpus(self) -> List[int]:
        """
        Detect available GPUs.
        
        Returns:
            List of available GPU indices
        """
        if not torch.cuda.is_available():
            print("[GPU] CUDA not available, using CPU")
            return []
        
        num_gpus = torch.cuda.device_count()
        print(f"[GPU] Detected {num_gpus} GPU(s)")
        
        # Use CUDA_VISIBLE_DEVICES if specified
        if settings.cuda_visible_devices:
            visible_gpus = [int(x.strip()) for x in settings.cuda_visible_devices.split(",")]
            self.available_gpus = visible_gpus[:num_gpus]
            print(f"[GPU] Using GPUs: {self.available_gpus}")
        else:
            self.available_gpus = list(range(num_gpus))
        
        return self.available_gpus
    
    def get_next_gpu(self) -> int:
        """
        Get next GPU to use (round-robin).
        
        Distributes jobs across GPUs for load balancing.
        
        Returns:
            GPU index to use
        """
        if not self.available_gpus:
            return -1  # CPU
        
        gpu = self.available_gpus[self.current_gpu_idx]
        self.current_gpu_idx = (self.current_gpu_idx + 1) % len(self.available_gpus)
        return gpu
    
    def set_device(self, gpu_id: int) -> str:
        """
        Set current device and return device string.
        
        Args:
            gpu_id: GPU index or -1 for CPU
        
        Returns:
            Device string for PyTorch ("cuda:0", "cpu", etc.)
        """
        if gpu_id == -1 or not torch.cuda.is_available():
            torch.cuda.empty_cache()
            return "cpu"
        
        torch.cuda.set_device(gpu_id)
        return f"cuda:{gpu_id}"
    
    def get_gpu_memory_info(self, gpu_id: int) -> Dict[str, float]:
        """
        Get GPU memory usage.
        
        Args:
            gpu_id: GPU index
        
        Returns:
            Dict with used, total, and free memory in GB
        """
        if not torch.cuda.is_available() or gpu_id == -1:
            return {"used_gb": 0, "total_gb": 0, "free_gb": 0}
        
        torch.cuda.set_device(gpu_id)
        props = torch.cuda.get_device_properties(gpu_id)
        
        allocated = torch.cuda.memory_allocated(gpu_id) / 1e9
        reserved = torch.cuda.memory_reserved(gpu_id) / 1e9
        total = props.total_memory / 1e9
        
        return {
            "used_gb": allocated,
            "reserved_gb": reserved,
            "total_gb": total,
            "free_gb": total - allocated
        }
    
    def select_best_gpu(self) -> int:
        """
        Select GPU with most free memory.
        
        Useful for task scheduling.
        
        Returns:
            GPU index with most free memory
        """
        if not self.available_gpus:
            return -1
        
        best_gpu = self.available_gpus[0]
        max_free = self.get_gpu_memory_info(best_gpu)["free_gb"]
        
        for gpu_id in self.available_gpus[1:]:
            info = self.get_gpu_memory_info(gpu_id)
            if info["free_gb"] > max_free:
                best_gpu = gpu_id
                max_free = info["free_gb"]
        
        return best_gpu
    
    def batch_on_gpus(self, items: List, batch_per_gpu: int = 1) -> List[tuple]:
        """
        Distribute items across GPUs in batches.
        
        Useful for processing multiple jobs on multiple GPUs.
        
        Example:
        --------
        gpu_manager = GPUManager()
        jobs = ["job1", "job2", "job3", "job4"]
        allocation = gpu_manager.batch_on_gpus(jobs, batch_per_gpu=2)
        # Returns: [("job1", 0), ("job2", 0), ("job3", 1), ("job4", 1)]
        
        Args:
            items: List of items to distribute
            batch_per_gpu: Items per GPU per batch
        
        Returns:
            List of (item, gpu_id) tuples
        """
        if not self.available_gpus:
            return [(item, -1) for item in items]
        
        allocation = []
        gpu_idx = 0
        items_on_current_gpu = 0
        
        for item in items:
            allocation.append((item, self.available_gpus[gpu_idx]))
            items_on_current_gpu += 1
            
            if items_on_current_gpu >= batch_per_gpu:
                gpu_idx = (gpu_idx + 1) % len(self.available_gpus)
                items_on_current_gpu = 0
        
        return allocation
    
    def print_gpu_status(self):
        """Print status of all available GPUs"""
        if not self.available_gpus:
            print("[GPU] No GPUs available, using CPU")
            return
        
        print("[GPU] Status:")
        for gpu_id in self.available_gpus:
            info = self.get_gpu_memory_info(gpu_id)
            print(f"  GPU {gpu_id}: {info['used_gb']:.1f}GB / {info['total_gb']:.1f}GB "
                  f"(free: {info['free_gb']:.1f}GB)")


# Global GPU manager
_gpu_manager = None


def get_gpu_manager() -> GPUManager:
    """Get global GPU manager instance"""
    global _gpu_manager
    if _gpu_manager is None:
        _gpu_manager = GPUManager()
    return _gpu_manager
