"""Audio preprocessing utilities"""
import librosa
import numpy as np
from typing import List, Tuple
from pydub import AudioSegment

from app.config import settings


class AudioPreprocessor:
    """Audio preprocessing for Whisper"""
    
    def __init__(self):
        """Initialize preprocessor with settings"""
        self.target_sr = settings.target_sample_rate
        self.chunk_length = settings.chunk_length_seconds
        self.overlap = settings.chunk_overlap_seconds
    
    def load_audio(self, file_path: str) -> np.ndarray:
        """
        Load audio file, convert to mono, and resample to target rate.
        
        Handles multiple formats: WAV, MP3, FLAC, M4A, OGG
        Performs loading and resampling in one efficient pass.
        
        Args:
            file_path: Path to audio file
        
        Returns:
            Audio array at target sample rate (16kHz)
        """
        try:
            # Load directly at target sample rate (efficient single-pass)
            audio = librosa.load(file_path, sr=self.target_sr, mono=True)[0]
            return audio
        except Exception as e:
            # Fallback to pydub for difficult formats
            try:
                audio_segment = AudioSegment.from_file(file_path)
                
                # Convert to mono
                if audio_segment.channels > 1:
                    audio_segment = audio_segment.set_channels(1)
                
                # Resample to target rate
                audio_segment = audio_segment.set_frame_rate(self.target_sr)
                
                # Get numpy array
                samples = np.array(audio_segment.get_array_of_samples())
                
                # Universal normalization for any bit depth
                max_value = 2 ** (audio_segment.sample_width * 8 - 1)
                samples = samples / float(max_value)
                
                return samples
            except Exception as e2:
                raise RuntimeError(f"Failed to load audio: {e}, {e2}")
    
    # Removed resample() - now handled during load_audio() for efficiency
    
    def normalize_loudness(self, audio: np.ndarray) -> np.ndarray:
        """
        Normalize audio using RMS (Root Mean Square).
        
        RMS normalization is more robust than peak normalization because it
        normalizes based on average energy rather than the loudest sample.
        This prevents noise spikes (door slams, claps, etc.) from making
        the entire audio too quiet.
        
        Args:
            audio: Audio array
        
        Returns:
            Normalized audio
        """
        # Calculate RMS (root mean square) - average energy
        rms = np.sqrt(np.mean(audio ** 2))
        
        if rms > 1e-6:  # Avoid division by zero for silent audio
            # Target RMS: -20dB in linear scale (0.1)
            # This is a good loudness level for speech
            target_rms = 0.1
            gain = target_rms / rms
            
            # Apply gain
            audio = audio * gain
            
            # Soft clip using tanh to prevent harsh distortion
            # tanh smoothly compresses values beyond [-1, 1]
            audio = np.tanh(audio)
            
            # Scale to [-0.95, 0.95] to leave headroom
            audio = audio * 0.95
        
        return audio
    
    def chunk_audio(
        self,
        audio: np.ndarray,
        sample_rate: int
    ) -> List[Tuple[np.ndarray, float, float]]:
        """
        Split audio into chunks with overlap.
        
        Args:
            audio: Audio array
            sample_rate: Sample rate
        
        Returns:
            List of (chunk_audio, start_time, end_time)
        """
        chunk_samples = int(self.chunk_length * sample_rate)
        overlap_samples = int(self.overlap * sample_rate)
        step_samples = chunk_samples - overlap_samples
        
        chunks = []
        start = 0
        
        while start < len(audio): 
            
            end = min(start + chunk_samples, len(audio))
            chunk = audio[start:end]
            
            start_time = start / sample_rate
            end_time = end / sample_rate
            chunks.append((chunk, start_time, end_time))
            
            start += step_samples
        
        return chunks
    
    def preprocess_for_whisper(
        self,
        file_path: str
    ) -> Tuple[np.ndarray, int, float]:
        """
        Complete preprocessing pipeline for Whisper.
        
        Steps:
        1. Load audio (already resampled to 16kHz and mono)
        2. Normalize loudness
        
        Args:
            file_path: Path to audio file
        
        Returns:
            Tuple of (processed_audio, sample_rate, duration)
        """
        # Load audio (already at target_sr and mono)
        audio = self.load_audio(file_path)
        
        # Normalize loudness
        audio = self.normalize_loudness(audio)
        
        duration = len(audio) / self.target_sr
        
        return audio, self.target_sr, duration


# Global preprocessor instance
_audio_preprocessor = None


def get_audio_preprocessor() -> AudioPreprocessor:
    """Get global audio preprocessor instance"""
    global _audio_preprocessor
    if _audio_preprocessor is None:
        _audio_preprocessor = AudioPreprocessor()
    return _audio_preprocessor