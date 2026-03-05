"""Sentiment analysis service with batching"""
from transformers import pipeline
from typing import List, Dict
import torch

from app.config import settings


class SentimentService:
    """Sentiment analysis service with batch inference"""
    
    def __init__(self):
        """Load sentiment model once at startup"""
        print(f"Loading sentiment model: {settings.sentiment_model}")
        
        device = 0 if torch.cuda.is_available() and settings.whisper_device == "cuda" else -1
        
        self.pipeline = pipeline(
            "sentiment-analysis",
            model=settings.sentiment_model,
            device=device,
            framework="pt"
        )
        
        print("✓ Sentiment model ready")
    
    def analyze(self, text: str) -> Dict:
        """
        Analyze sentiment of single text.
        
        Args:
            text: Text to analyze
        
        Returns:
            Dict with label and score
        """
        if not text or len(text.strip()) == 0:
            return {
                "label": "neutral",
                "score": 0.0
            }
        
        # Truncate if too long
        max_length = 512
        if len(text) > max_length:
            text = text[:max_length]
        
        result = self.pipeline(text)[0]
        
        return {
            "label": result["label"].lower(),
            "score": float(result["score"])
        }
    
    def analyze_batch(self, texts: List[str]) -> List[Dict]:
        """
        Analyze sentiment of multiple texts (batch inference).
        
        Args:
            texts: List of texts
        
        Returns:
            List of results
        """
        if not texts:
            return []
        
        # Filter and truncate
        processed_texts = []
        for text in texts:
            if not text or len(text.strip()) == 0:
                processed_texts.append("")
            else:
                processed_texts.append(text[:512])
        
        results = self.pipeline(processed_texts)
        
        return [
            {
                "label": r["label"].lower(),
                "score": float(r["score"])
            }
            for r in results
        ]


# Global sentiment service instance
_sentiment_service = None


def get_sentiment_service() -> SentimentService:
    """Get global sentiment service instance"""
    global _sentiment_service
    if _sentiment_service is None:
        _sentiment_service = SentimentService()
    return _sentiment_service
