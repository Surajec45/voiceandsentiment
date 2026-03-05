"""Voice Activity Detection using Silero VAD"""
import torch
import torchaudio
from typing import List, Tuple
import numpy as np

from app.config import settings


class VADProcessor:
    """Voice Activity Detection processor using Silero VAD"""
    
    def __init__(self):
        """Initialize Silero VAD model"""
        self.model, utils = torch.hub.load(
            repo_or_dir='snakers4/silero-vad',
            model='silero_vad',
            force_reload=False,
            onnx=False
        )
        
        self.get_speech_timestamps = utils[0]
        self.threshold = settings.vad_threshold
        self.min_speech_duration_ms = settings.vad_min_speech_duration_ms
        self.min_silence_duration_ms = settings.vad_min_silence_duration_ms
    
    def detect_speech_segments(
        self,
        audio: np.ndarray,
        sample_rate: int
    ) -> List[Tuple[float, float]]:
        """
        Detect speech segments in audio.
        
        Args:
            audio: Audio array
            sample_rate: Sample rate of audio
        
        Returns:
            List of (start_time, end_time) tuples in seconds
        """
        # Convert to torch tensor
        if isinstance(audio, np.ndarray):
            audio_tensor = torch.from_numpy(audio).float()
        else:
            audio_tensor = audio
        
        # Get speech timestamps
        speech_timestamps = self.get_speech_timestamps(
            audio_tensor,
            self.model,
            threshold=self.threshold,
            sampling_rate=sample_rate,
            min_speech_duration_ms=self.min_speech_duration_ms,
            min_silence_duration_ms=self.min_silence_duration_ms,
            return_seconds=False
        )
        
        # Convert to seconds
        segments = []
        for timestamp in speech_timestamps:
            start_sec = timestamp['start'] / sample_rate
            end_sec = timestamp['end'] / sample_rate
            segments.append((start_sec, end_sec))
        
        return segments
    
    def filter_silence(
        self,
        audio: np.ndarray,
        sample_rate: int
    ) -> Tuple[np.ndarray, List[Tuple[float, float]]]:
        """
        Filter out silence from audio, return only speech segments.
        
        Args:
            audio: Audio array
            sample_rate: Sample rate
        
        Returns:
            Tuple of (filtered_audio, speech_segments)
        """
        speech_segments = self.detect_speech_segments(audio, sample_rate)
        
        if not speech_segments:
            # No speech detected
            return np.array([]), []
        
        # Concatenate all speech segments
        speech_audio_segments = []
        for start, end in speech_segments:
            start_idx = int(start * sample_rate)
            end_idx = int(end * sample_rate)
            speech_audio_segments.append(audio[start_idx:end_idx])
        
        filtered_audio = np.concatenate(speech_audio_segments)
        
        return filtered_audio, speech_segments


# Global VAD processor instance (loaded once)
_vad_processor = None


def get_vad_processor() -> VADProcessor:
    """Get global VAD processor instance"""
    global _vad_processor
    if _vad_processor is None:
        _vad_processor = VADProcessor()
    return _vad_processor
