"""Faster-Whisper service with production optimizations"""
from faster_whisper import WhisperModel
import logging
import numpy as np
from typing import Optional, Dict
import time
import os
import subprocess
import shutil
from pathlib import Path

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
    - Hallucination filtering
    """
    
    def __init__(self):
        """Load Whisper model once at startup"""
        self.log = logging.getLogger(__name__)
        
        # Ensure model is in CTranslate2 format
        model_path = self._ensure_model_converted(settings.whisper_model_size)
        
        print(f"Loading Whisper model: {settings.whisper_model_size}")
        print(f"Device: {settings.whisper_device}, Compute: {settings.whisper_compute_type}")
        
        compute_type = settings.whisper_compute_type
        if settings.whisper_device == "cpu" and compute_type == "float16":
            self.log.warning("float16 is not supported on CPU. Falling back to float32 to avoid NaN results.")
            compute_type = "float32"

        self.model = WhisperModel(
            model_path,
            device=settings.whisper_device,
            compute_type=compute_type,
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
        beam_size: Optional[int] = None,
        task: Optional[str] = None
    ) -> Dict:
        """
        Transcribe audio with production optimizations.
        
        Args:
            audio: Audio array (16kHz mono)
            language: Force language (e.g., 'en', 'es')
            beam_size: Beam size for decoding (default from config)
            task: Task to perform ('transcribe' or 'translate')
        
        Returns:
            Dict with transcription results and metadata
        """
        beam_size = beam_size or settings.whisper_beam_size
        task = task or settings.whisper_task
        
        # Run transcription
        segments, info = self.model.transcribe(
            audio,
            language=language if language else None,
            task=task,
            beam_size=beam_size,
            vad_filter=True,  # Let Whisper handle VAD internally for better stitching
            vad_parameters=dict(min_silence_duration_ms=500),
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
        language: Optional[str] = None,
        task: Optional[str] = None
    ) -> Dict:
        """
        Transcription pipeline using Whisper's native VAD and windowing.
        
        Args:
            file_path: Path to audio file
            language: Optional language hint
            task: Optional task ('transcribe' or 'translate')
        
        Returns:
            Transcription results with metadata
        """
        task = task or settings.whisper_task
        start_time = time.time()
        
        # 1. Preprocess audio (Load & Normalize)
        self.log.info(f"Preprocessing audio file: {file_path}")
        audio, sr, duration = self.preprocessor.preprocess_for_whisper(file_path)
        self.log.info(f"Audio loaded: {duration:.2f}s, sr={sr}")
        
        if len(audio) == 0:
            self.log.warning(f"Audio file is empty: {file_path}")
            return {
                "text": "",
                "segments": [],
                "duration": 0.0,
                "processing_time_ms": 0.0
            }

        # 2. Transcribe using native windowing and VAD
        # vad_filter=True uses Silero VAD internally in faster-whisper
        self.log.info("Running transcription with native windowing...")
        
        # We use our own transcribe method which wraps model.transcribe
        # but we need to ensure it uses VAD correctly here.
        result = self.transcribe(
            audio, 
            language=language, 
            task=task,
            beam_size=settings.whisper_beam_size
        )
        
        processing_time_ms = (time.time() - start_time) * 1000
        result["processing_time_ms"] = processing_time_ms
        
        return result

    def _ensure_model_converted(self, model_name: str) -> str:
        """
        Checks if model needs conversion to CTranslate2 format.
        If yes, performs conversion and returns path to converted model.
        """
        if "/" not in model_name:
            # Standard Faster-Whisper models (e.g., "base", "medium")
            return model_name
            
        # For Hugging Face models, check if model.bin exists
        # We store converted models in /app/.cache/ct2_conversions
        safe_name = model_name.replace("/", "--")
        cache_dir = Path("/app/.cache/ct2_conversions") / safe_name
        model_bin = cache_dir / "model.bin"
        config_json = cache_dir / "preprocessor_config.json"
        
        if model_bin.exists() and config_json.exists():
            self.log.info(f"Using pre-converted model from {cache_dir}")
            return str(cache_dir)
            
        if not model_bin.exists() or not config_json.exists():
            self.log.info(f"Model conversion required or incomplete for {model_name}. Cleaning cache and re-converting...")
            if cache_dir.exists():
                shutil.rmtree(cache_dir)
            cache_dir.mkdir(parents=True, exist_ok=True)
            
            try:
                # Run the conversion tool
                # Requires ct2-transformers-converter (part of ctranslate2)
                # Note: config.json is generated by the tool, so we don't copy it manually.
                cmd = [
                    "ct2-transformers-converter",
                    "--model", model_name,
                    "--output_dir", str(cache_dir),
                    "--copy_files", "tokenizer.json", "tokenizer_config.json", "vocab.json", "preprocessor_config.json",
                    "--quantization", settings.encoder_quantization,
                    "--force"
                ]
                self.log.info(f"Running conversion: {' '.join(cmd)}")
                subprocess.run(cmd, check=True, capture_output=True, text=True)
                self.log.info(f"✓ Model conversion complete: {cache_dir}")
                return str(cache_dir)
                
            except subprocess.CalledProcessError as e:
                self.log.error(f"Conversion failed: {e.stderr}")
                return model_name
            except Exception as e:
                self.log.error(f"Unexpected error during conversion: {e}")
                return model_name
        
        self.log.info(f"Using pre-converted model from {cache_dir}")
        return str(cache_dir)


# Global Whisper service instance (loaded once)
_whisper_service = None


def get_whisper_service() -> WhisperService:
    """Get global Whisper service instance"""
    global _whisper_service
    if _whisper_service is None:
        _whisper_service = WhisperService()
    return _whisper_service
