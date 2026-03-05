"""Result caching layer using Redis for deduplication"""
import redis
import json
import hashlib
from typing import Optional, Dict
from datetime import datetime

from app.config import settings


class ResultCache:
    """
    Cache transcription and sentiment results to avoid reprocessing.
    
    When the same audio file or text is processed multiple times,
    return cached result instead of re-running expensive inference.
    """
    
    def __init__(self, ttl_hours: int = 24):
        """
        Initialize cache.
        
        Args:
            ttl_hours: Time-to-live for cached results in hours
        """
        self.redis_conn = redis.from_url(
            settings.redis_url,
            decode_responses=True,
            socket_connect_timeout=5
        )
        self.ttl_seconds = ttl_hours * 3600
    
    def _make_key(self, cache_type: str, data: str) -> str:
        """
        Create a cache key from data hash.
        
        Args:
            cache_type: "transcription" or "sentiment"
            data: Audio file path or text content
        
        Returns:
            Cache key
        """
        data_hash = hashlib.sha256(data.encode()).hexdigest()
        return f"cache:{cache_type}:{data_hash}"
    
    def get_transcription(self, file_path: str, language: Optional[str] = None) -> Optional[Dict]:
        """
        Get cached transcription result.
        
        Args:
            file_path: Path to audio file
            language: Language hint (part of cache key)
        
        Returns:
            Cached result or None if not found
        """
        try:
            # Include language in cache key so same audio in different languages
            # are cached separately
            key_data = f"{file_path}:{language or 'auto'}"
            key = self._make_key("transcription", key_data)
            
            result_json = self.redis_conn.get(key)
            if result_json:
                print(f"[CACHE HIT] Transcription found for {file_path}")
                try:
                    return json.loads(result_json)
                except json.JSONDecodeError as je:
                    print(f"[CACHE ERROR] Corrupted cache: {je}")
                    self.redis_conn.delete(key)
                    return None
        except Exception as e:
            print(f"[CACHE ERROR] Failed to get transcription: {e}")
        
        return None
    
    def set_transcription(
        self,
        file_path: str,
        language: Optional[str],
        result: Dict
    ) -> None:
        """
        Cache transcription result.
        
        Args:
            file_path: Path to audio file
            language: Language hint
            result: Transcription result
        """
        try:
            key_data = f"{file_path}:{language or 'auto'}"
            key = self._make_key("transcription", key_data)
            
            result_with_meta = {
                **result,
                "cached_at": datetime.utcnow().isoformat(),
                "cache_version": 1
            }
            
            self.redis_conn.setex(
                key,
                self.ttl_seconds,
                json.dumps(result_with_meta)
            )
            print(f"[CACHE SET] Cached transcription for {file_path}")
        except Exception as e:
            print(f"[CACHE ERROR] Failed to set transcription cache: {e}")
    
    def get_sentiment(self, text: str) -> Optional[Dict]:
        """
        Get cached sentiment result.
        
        Args:
            text: Text to analyze
        
        Returns:
            Cached result or None
        """
        try:
            key = self._make_key("sentiment", text)
            result_json = self.redis_conn.get(key)
            
            if result_json:
                print(f"[CACHE HIT] Sentiment found for text")
                try:
                    return json.loads(result_json)
                except json.JSONDecodeError as je:
                    print(f"[CACHE ERROR] Corrupted sentiment cache: {je}")
                    self.redis_conn.delete(key)
                    return None
        except Exception as e:
            print(f"[CACHE ERROR] Failed to get sentiment: {e}")
        
        return None
    
    def set_sentiment(self, text: str, result: Dict) -> None:
        """
        Cache sentiment result.
        
        Args:
            text: Text that was analyzed
            result: Sentiment result
        """
        try:
            key = self._make_key("sentiment", text)
            
            result_with_meta = {
                **result,
                "cached_at": datetime.utcnow().isoformat(),
                "cache_version": 1
            }
            
            self.redis_conn.setex(
                key,
                self.ttl_seconds,
                json.dumps(result_with_meta)
            )
            print(f"[CACHE SET] Cached sentiment result")
        except Exception as e:
            print(f"[CACHE ERROR] Failed to set sentiment cache: {e}")
    
    def invalidate_transcription(self, file_path: str, language: Optional[str] = None) -> None:
        """Invalidate cached transcription"""
        key_data = f"{file_path}:{language or 'auto'}"
        key = self._make_key("transcription", key_data)
        self.redis_conn.delete(key)
    
    def invalidate_sentiment(self, text: str) -> None:
        """Invalidate cached sentiment"""
        key = self._make_key("sentiment", text)
        self.redis_conn.delete(key)
    
    def get_cache_stats(self) -> Dict[str, int]:
        """Get cache statistics"""
        # Count cached items
        transcription_keys = self.redis_conn.keys("cache:transcription:*")
        sentiment_keys = self.redis_conn.keys("cache:sentiment:*")
        
        return {
            "transcription_cached": len(transcription_keys),
            "sentiment_cached": len(sentiment_keys),
            "total_cached": len(transcription_keys) + len(sentiment_keys)
        }


# Global cache instance
_result_cache = None


def get_result_cache(ttl_hours: int = 24) -> ResultCache:
    """Get global result cache instance"""
    global _result_cache
    if _result_cache is None:
        _result_cache = ResultCache(ttl_hours)
    return _result_cache
