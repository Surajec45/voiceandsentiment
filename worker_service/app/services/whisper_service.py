"""Faster-Whisper service with production optimizations"""
from faster_whisper import WhisperModel
import numpy as np
from typing import Optional, Dict
import time

from app.config import settings
from app.preprocessing.vad import get_vad_processor
from app.preprocessing.audio import get_audio_preprocessor


class WhisperService:
    """
    Production Whisper service using Faster-Whisper (CTranslate2).
    
    Key optimizations:
    - Model loaded once at startup
    - FP16 mixed precision
    - INT8 encoder quantization
    - KV-cache enabled
    - Hallucination filtering
    """
    
    def __init__(self):
        """Load Whisper model once at startup"""
        print(f"Loading Whisper model: {settings.whisper_model_size}")
        print(f"Device: {settings.whisper_device}, Compute: {settings.whisper_compute_type}")
        
        self.model = WhisperModel(
            settings.whisper_model_size,
            device=settings.whisper_device,
            compute_type=settings.whisper_compute_type,
            download_root=None,  # Use default cache
            local_files_only=False
        )
        
        self.vad = get_vad_processor()
        self.preprocessor = get_audio_preprocessor()
        
        # Warm-up inference
        print("Performing warm-up inference...")
        dummy_audio = np.zeros(16000, dtype=np.float32)  # 1 second of silence
        _ = list(self.model.transcribe(dummy_audio, beam_size=1))
        print("✓ Whisper model ready")
    
    def transcribe(
        self,
        audio: np.ndarray,
        language: Optional[str] = None,
        beam_size: Optional[int] = None
    ) -> Dict:
        """
        Transcribe audio with production optimizations.
        
        Args:
            audio: Audio array (16kHz mono)
            language: Force language (e.g., 'en', 'es')
            beam_size: Beam size for decoding (default from config)
        
        Returns:
            Dict with transcription results and metadata
        """
        beam_size = beam_size or settings.whisper_beam_size
        
        # Run transcription
        segments, info = self.model.transcribe(
            audio,
            language=language if language else None,
            beam_size=beam_size,
            vad_filter=False,  # We do VAD separately
            without_timestamps=False,
            word_timestamps=False
        )
        
        # Collect segments
        transcription_segments = []
        total_text = []
        total_logprob = 0.0
        segment_count = 0
        no_speech_count = 0
        
        for segment in segments:
            # Hallucination filtering
            if segment.no_speech_prob > settings.no_speech_threshold:
                no_speech_count += 1
                continue  # Skip this segment (likely hallucinated)
            
            if segment.avg_logprob < settings.min_logprob:
                continue  # Skip low-confidence segments
            
            # Check compression ratio for repetitive text
            if hasattr(segment, 'compression_ratio'):
                if segment.compression_ratio > settings.max_compression_ratio:
                    continue  # Skip repetitive segments
            
            transcription_segments.append({
                "start": segment.start,
                "end": segment.end,
                "text": segment.text,
                "confidence": np.exp(segment.avg_logprob) if segment.avg_logprob else None
            })
            
            total_text.append(segment.text)
            total_logprob += segment.avg_logprob
            segment_count += 1
        
        # Combine text
        final_text = " ".join(total_text).strip()
        
        # Calculate average confidence
        avg_confidence = None
        if segment_count > 0:
            avg_logprob = total_logprob / segment_count
            avg_confidence = float(np.exp(avg_logprob))
        
        return {
            "text": final_text,
            "language": info.language if hasattr(info, 'language') else language or "unknown",
            "language_probability": float(info.language_probability) if hasattr(info, 'language_probability') else None,
            "duration": float(info.duration) if hasattr(info, 'duration') else None,
            "segments": transcription_segments,
            "segment_count": segment_count,
            "no_speech_count": no_speech_count,
            "confidence": avg_confidence
        }
    
    def transcribe_file(
        self,
        file_path: str,
        language: Optional[str] = None
    ) -> Dict:
        """
        Complete transcription pipeline with VAD and chunking.
        
        Args:
            file_path: Path to audio file
            language: Optional language hint
        
        Returns:
            Transcription results with metadata
        """
        start_time = time.time()
        
        # 1. Preprocess audio
        audio, sr, duration = self.preprocessor.preprocess_for_whisper(file_path)
        
        # 2. Apply VAD to filter silence
        speech_audio, speech_segments = self.vad.filter_silence(audio, sr)
        
        if len(speech_audio) == 0:
            # No speech detected
            return {
                "text": "",
                "language": language or "unknown",
                "duration": duration,
                "confidence": 0.0,
                "no_speech_detected": True,
                "processing_time_ms": (time.time() - start_time) * 1000
            }
        
        # 3. Chunk audio if it's long
        if len(speech_audio) / sr > settings.chunk_length_seconds:
            chunks = self.preprocessor.chunk_audio(speech_audio, sr)
        else:
            chunks = [(speech_audio, 0.0, len(speech_audio) / sr)]
        
        # 4. Transcribe chunks
        all_segments = []
        all_text = []
        
        for chunk_audio, start_offset, end_offset in chunks:
            result = self.transcribe(chunk_audio, language=language)
            
            # Adjust timestamps based on chunk offset
            for seg in result.get("segments", []):
                seg["start"] += start_offset
                seg["end"] += start_offset
                all_segments.extend(result.get("segments", []))
            
            if result["text"]:
                all_text.append(result["text"])
        
        processing_time_ms = (time.time() - start_time) * 1000
        
        return {
            "text": " ".join(all_text),
            "language": language or "auto-detected",
            "duration": duration,
            "confidence": None,  # Could aggregate from segments
            "segments": all_segments,
            "chunk_count": len(chunks),
            "processing_time_ms": processing_time_ms
        }


# Global Whisper service instance (loaded once)
_whisper_service = None


def get_whisper_service() -> WhisperService:
    """Get global Whisper service instance"""
    global _whisper_service
    if _whisper_service is None:
        _whisper_service = WhisperService()
    return _whisper_service
