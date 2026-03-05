"""Batch transcription for processing multiple audio files efficiently"""
from typing import List, Dict, Tuple
import numpy as np
import time

from app.config import settings
from app.services.whisper_service import get_whisper_service
from app.preprocessing.audio import get_audio_preprocessor
from app.preprocessing.vad import get_vad_processor


class BatchTranscriptionProcessor:
    """Process multiple audio files in batches for memory efficiency"""
    
    def __init__(self, batch_size: int = 4):
        """
        Initialize batch processor.
        
        Args:
            batch_size: Number of audio files to process simultaneously
                       Adjust based on GPU memory (default 4 for 24GB GPU)
        """
        self.batch_size = batch_size
        self.whisper = get_whisper_service()
        self.preprocessor = get_audio_preprocessor()
        self.vad = get_vad_processor()
    
    def process_batch(
        self,
        job_ids: List[str],
        file_paths: List[str],
        languages: List[str] = None
    ) -> List[Dict]:
        """
        Process multiple audio files in parallel batches.
        
        Memory efficient: Process `batch_size` files at a time instead of all at once.
        Useful for bulk operations or multiple submissions.
        
        Example:
        --------
        processor = BatchTranscriptionProcessor(batch_size=4)
        results = processor.process_batch(
            job_ids=["job1", "job2", "job3"],
            file_paths=["/path/to/audio1.mp3", "/path/to/audio2.mp3", "/path/to/audio3.mp3"],
            languages=["en", "en", "es"]
        )
        
        Args:
            job_ids: List of job IDs
            file_paths: List of audio file paths
            languages: Optional list of language hints
        
        Returns:
            List of transcription results with job_ids
        """
        if len(job_ids) != len(file_paths):
            raise ValueError("job_ids and file_paths must have same length")
        
        languages = languages or [None] * len(file_paths)
        results = []
        
        # Process in batches
        for i in range(0, len(file_paths), self.batch_size):
            batch_end = min(i + self.batch_size, len(file_paths))
            batch_job_ids = job_ids[i:batch_end]
            batch_files = file_paths[i:batch_end]
            batch_langs = languages[i:batch_end]
            
            print(f"[BATCH] Processing {len(batch_job_ids)} files (batch {i // self.batch_size + 1})")
            batch_start = time.time()
            
            # Preprocess all audio in batch
            batch_audio = []
            for file_path in batch_files:
                audio, sr, duration = self.preprocessor.preprocess_for_whisper(file_path)
                batch_audio.append((audio, sr, duration))
            
            # Process batch
            for job_id, (audio, sr, duration), lang in zip(batch_job_ids, batch_audio, batch_langs):
                # Apply VAD
                speech_audio, _ = self.vad.filter_silence(audio, sr)
                
                if len(speech_audio) == 0:
                    result = {
                        "job_id": job_id,
                        "text": "",
                        "language": lang or "unknown",
                        "duration": duration,
                        "no_speech_detected": True
                    }
                else:
                    result = self.whisper.transcribe(speech_audio, language=lang)
                    result["job_id"] = job_id
                    result["duration"] = duration
                
                results.append(result)
            
            batch_time = time.time() - batch_start
            print(f"[BATCH] Completed in {batch_time:.2f}s")
        
        return results


class BatchSentimentProcessor:
    """Process multiple texts in batches for sentiment analysis"""
    
    def __init__(self):
        """Initialize batch sentiment processor"""
        from app.services.sentiment_service import get_sentiment_service
        self.sentiment = get_sentiment_service()
    
    def process_batch(self, job_ids: List[str], texts: List[str]) -> List[Dict]:
        """
        Process multiple texts in batch using vectorized inference.
        
        Much faster than processing one-by-one since transformers can
        batch multiple sequences together on GPU.
        
        Example:
        --------
        processor = BatchSentimentProcessor()
        results = processor.process_batch(
            job_ids=["job1", "job2", "job3"],
            texts=["This is great!", "This is awful", "Not bad"]
        )
        
        Args:
            job_ids: List of job IDs
            texts: List of texts to analyze
        
        Returns:
            List of sentiment analysis results with job_ids
        """
        if len(job_ids) != len(texts):
            raise ValueError("job_ids and texts must have same length")
        
        print(f"[BATCH SENTIMENT] Processing {len(texts)} texts")
        start_time = time.time()
        
        # Use batch inference from sentiment service
        results_data = self.sentiment.analyze_batch(texts)
        
        results = []
        for job_id, text, sentiment in zip(job_ids, texts, results_data):
            results.append({
                "job_id": job_id,
                "text": text,
                "label": sentiment["label"],
                "score": sentiment["score"]
            })
        
        elapsed = time.time() - start_time
        print(f"[BATCH SENTIMENT] Completed {len(results)} in {elapsed:.2f}s")
        
        return results


# Global batch processors
_batch_transcription = None
_batch_sentiment = None


def get_batch_transcription_processor(batch_size: int = 4) -> BatchTranscriptionProcessor:
    """Get batch transcription processor"""
    global _batch_transcription
    if _batch_transcription is None:
        _batch_transcription = BatchTranscriptionProcessor(batch_size)
    return _batch_transcription


def get_batch_sentiment_processor() -> BatchSentimentProcessor:
    """Get batch sentiment processor"""
    global _batch_sentiment
    if _batch_sentiment is None:
        _batch_sentiment = BatchSentimentProcessor()
    return _batch_sentiment