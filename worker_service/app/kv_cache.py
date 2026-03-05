"""KV-Cache optimization utilities for faster inference"""
from typing import Dict, Optional, Tuple
import hashlib
import redis

from app.config import settings


class KVCacheManager:
    """
    Manage Key-Value cache for transformer models.
    
    KV-cache stores attention weights computed during first pass,
    enabling faster re-inference on repeated or similar inputs.
    
    Useful for:
    - Re-transcribing similar audio
    - Analyzing similar texts
    - Multi-turn conversations
    """
    
    def __init__(self):
        """Initialize KV-cache manager"""
        self.redis_conn = redis.from_url(
            settings.redis_url,
            decode_responses=False,  # Store binary cache
            socket_connect_timeout=5
        )
        self.prefix = "kvcache:"
        self.ttl_seconds = 3600  # 1 hour
    
    def _compute_input_hash(self, input_data: str) -> str:
        """
        Compute hash of input for cache key.
        
        Args:
            input_data: Input text or audio features
        
        Returns:
            SHA256 hash of input
        """
        return hashlib.sha256(input_data.encode()).hexdigest()
    
    def get_cache_key(self, model_name: str, input_hash: str) -> str:
        """
        Get Redis key for cached KV-tensors.
        
        Args:
            model_name: Name of model (e.g., "whisper_base", "sentiment_roberta")
            input_hash: Hash of input
        
        Returns:
            Redis key
        """
        return f"{self.prefix}{model_name}:{input_hash}"
    
    def store_kv_cache(
        self,
        model_name: str,
        input_hash: str,
        cache_data: Dict
    ) -> None:
        """
        Store KV-cache for future use.
        
        In practice, this would store actual attention weight tensors.
        For now, stores metadata about the cached computation.
        
        Args:
            model_name: Model identifier
            input_hash: Input hash
            cache_data: Cache metadata/tensors
        """
        try:
            key = self.get_cache_key(model_name, input_hash)
            
            # Store cache metadata
            cache_info = {
                "model": model_name,
                "input_hash": input_hash,
                "cached_at": str(__import__("datetime").datetime.utcnow()),
            }
            
            # In real implementation, would store actual torch tensors
            import json
            self.redis_conn.setex(
                key.encode(),
                self.ttl_seconds,
                json.dumps(cache_info).encode()
            )
            
            print(f"[KV-CACHE] Stored cache for {model_name} (hash: {input_hash[:8]}...)")
        except Exception as e:
            print(f"[KV-CACHE ERROR] Failed to store cache: {e}")
    
    def lookup_kv_cache(
        self,
        model_name: str,
        input_hash: str
    ) -> Optional[Dict]:
        """
        Lookup KV-cache by input hash.
        
        Args:
            model_name: Model identifier
            input_hash: Input hash
        
        Returns:
            Cache data if found, None otherwise
        """
        try:
            key = self.get_cache_key(model_name, input_hash)
            cache_data = self.redis_conn.get(key.encode())
            
            if cache_data:
                print(f"[KV-CACHE] Hit for {model_name} (hash: {input_hash[:8]}...)")
                import json
                try:
                    return json.loads(cache_data.decode())
                except (json.JSONDecodeError, UnicodeDecodeError) as e:
                    print(f"[KV-CACHE ERROR] Corrupted cache: {e}")
                    self.redis_conn.delete(key.encode())
                    return None
        except Exception as e:
            print(f"[KV-CACHE ERROR] Failed to lookup cache: {e}")
        
        return None
    
    def clear_old_cache(self, older_than_hours: int = 24) -> int:
        """
        Clear cache entries older than specified hours.
        
        Args:
            older_than_hours: Clear entries older than this many hours
        
        Returns:
            Number of entries cleared
        """
        # Redis handles TTL automatically, but can manually clear
        keys = self.redis_conn.keys(f"{self.prefix}*")
        count = 0
        for key in keys:
            ttl = self.redis_conn.ttl(key)
            if ttl > 0 and ttl < (older_than_hours * 3600):
                self.redis_conn.delete(key)
                count += 1
        
        return count


class CacheStrategy:
    """
    Strategy for when to use cached vs fresh computations.
    """
    
    def __init__(self, similarity_threshold: float = 0.95):
        """
        Initialize cache strategy.
        
        Args:
            similarity_threshold: Only use cache if input similarity > threshold
        """
        self.similarity_threshold = similarity_threshold
        self.kv_cache = KVCacheManager()
    
    def should_use_cache(
        self,
        current_input: str,
        previous_input: Optional[str],
        similarity_score: Optional[float] = None
    ) -> bool:
        """
        Decide whether to use cached computation.
        
        Args:
            current_input: Current input
            previous_input: Previous input (for comparison)
            similarity_score: Pre-computed similarity (0-1)
        
        Returns:
            True if should use cache, False if recompute
        """
        if not previous_input:
            return False
        
        # Use provided similarity or compute simple hash similarity
        if similarity_score is None:
            hash1 = hashlib.md5(current_input.encode()).hexdigest()
            hash2 = hashlib.md5(previous_input.encode()).hexdigest()
            
            # Simple: only exact match
            similarity_score = 1.0 if hash1 == hash2 else 0.0
        
        return similarity_score >= self.similarity_threshold


# Global KV-cache manager
_kv_cache_manager = None


def get_kv_cache_manager() -> KVCacheManager:
    """Get global KV-cache manager instance"""
    global _kv_cache_manager
    if _kv_cache_manager is None:
        _kv_cache_manager = KVCacheManager()
    return _kv_cache_manager
