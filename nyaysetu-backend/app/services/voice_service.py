"""
NyayaSetu Voice Service — Transcribe audio using OpenAI Whisper (local model).
No API key needed — runs entirely offline using whisper base model.
Handles WAV natively; other formats require ffmpeg.
"""
import os
import logging
import tempfile
import wave
import struct
import numpy as np

logger = logging.getLogger(__name__)

_model = None

SUPPORTED_FORMATS = ['.wav', '.mp3', '.m4a', '.ogg', '.flac', '.webm', '.mp4']
# WAV can be processed without ffmpeg; others need it
NATIVE_FORMATS = ['.wav']


def _get_model():
    """Lazy-load Whisper model (downloads on first use)."""
    global _model
    if _model is None:
        import whisper
        logger.info("Loading Whisper base model...")
        _model = whisper.load_model("base")
        logger.info("Whisper model loaded.")
    return _model


def _wav_to_numpy(wav_path: str) -> np.ndarray:
    """Convert WAV file to float32 numpy array at 16kHz (Whisper's expected format)."""
    with wave.open(wav_path, 'rb') as wf:
        n_channels = wf.getnchannels()
        sample_width = wf.getsampwidth()
        frame_rate = wf.getframerate()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)

    if sample_width == 2:
        fmt = f"<{n_frames * n_channels}h"
        samples = struct.unpack(fmt, raw)
        audio = np.array(samples, dtype=np.float32) / 32768.0
    elif sample_width == 1:
        samples = np.frombuffer(raw, dtype=np.uint8).astype(np.float32)
        audio = (samples - 128.0) / 128.0
    else:
        raise ValueError(f"Unsupported sample width: {sample_width}")

    # Convert stereo to mono
    if n_channels > 1:
        audio = audio.reshape(-1, n_channels).mean(axis=1)

    # Resample to 16kHz if needed
    if frame_rate != 16000:
        import scipy.signal
        num_samples = int(len(audio) * 16000 / frame_rate)
        audio = scipy.signal.resample(audio, num_samples)

    return audio.astype(np.float32)


async def transcribe_audio(file_bytes: bytes, filename: str) -> dict:
    """
    Transcribe audio file to text using Whisper.
    Returns dict with 'success', 'text', 'language'.
    """
    try:
        ext = os.path.splitext(filename)[1].lower()
        if ext not in SUPPORTED_FORMATS:
            return {
                "success": False,
                "error": f"Unsupported audio format: {ext}. Use: {', '.join(SUPPORTED_FORMATS)}",
                "text": ""
            }

        # Write to temp file
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
            tmp.write(file_bytes)
            tmp_path = tmp.name

        try:
            model = _get_model()

            if ext in NATIVE_FORMATS:
                # Process WAV natively without ffmpeg
                audio_np = _wav_to_numpy(tmp_path)
                result = model.transcribe(audio_np, fp16=False)
            else:
                # For non-WAV formats, try ffmpeg-based loading
                try:
                    result = model.transcribe(tmp_path, fp16=False)
                except FileNotFoundError:
                    return {
                        "success": False,
                        "error": f"Format {ext} requires ffmpeg which is not installed. Please use .wav format, or install ffmpeg.",
                        "text": ""
                    }

            text = result.get("text", "").strip()
            language = result.get("language", "unknown")

            if not text:
                return {
                    "success": False,
                    "error": "No speech detected in audio.",
                    "text": ""
                }

            return {
                "success": True,
                "text": text,
                "language": language
            }

        finally:
            os.unlink(tmp_path)

    except Exception as e:
        logger.error(f"Voice transcription failed: {e}")
        return {
            "success": False,
            "error": f"Transcription failed: {type(e).__name__}: {str(e)}",
            "text": ""
        }
