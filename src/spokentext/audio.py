"""Microphone capture with rolling in-memory buffer."""

from __future__ import annotations

import threading
import time
from collections import deque

import numpy as np

try:
    import sounddevice as sd
except ImportError:  # pragma: no cover
    sd = None


class AudioRecorder:
    """Capture mono float audio and track whether speech has started."""

    def __init__(self, sample_rate: int = 16_000, max_seconds: int = 120, rms_threshold: float = 0.012):
        self.sample_rate = sample_rate
        self.max_samples = max_seconds * sample_rate
        self.rms_threshold = rms_threshold
        self._chunks: deque[np.ndarray] = deque()
        self._chunk_samples = 0
        self._lock = threading.Lock()
        self._stream = None
        self.speech_started = False
        self.last_voice_activity_monotonic = 0.0

    def start(self, device_name: str = "default") -> None:
        """Start microphone stream."""
        if sd is None:
            raise RuntimeError("sounddevice is required for recording")

        self.speech_started = False
        self.last_voice_activity_monotonic = 0.0
        with self._lock:
            self._chunks.clear()
            self._chunk_samples = 0

        def callback(indata: np.ndarray, frames: int, _time: object, status: object) -> None:
            if status:
                return
            chunk = np.copy(indata[:, 0])
            rms = float(np.sqrt(np.mean(np.square(chunk)))) if len(chunk) else 0.0
            if rms >= self.rms_threshold:
                self.speech_started = True
                self.last_voice_activity_monotonic = time.monotonic()
            with self._lock:
                self._chunks.append(chunk)
                self._chunk_samples += frames
                while self._chunk_samples > self.max_samples and self._chunks:
                    removed = self._chunks.popleft()
                    self._chunk_samples -= len(removed)

        device = None if device_name == "default" else device_name
        self._stream = sd.InputStream(
            samplerate=self.sample_rate,
            channels=1,
            dtype="float32",
            device=device,
            callback=callback,
            blocksize=1024,
        )
        self._stream.start()

    def snapshot(self) -> np.ndarray:
        """Get a copy of currently buffered audio."""
        with self._lock:
            if not self._chunks:
                return np.zeros(0, dtype=np.float32)
            return np.concatenate(list(self._chunks)).astype(np.float32, copy=False)

    def stop(self) -> np.ndarray:
        """Stop stream and return captured audio."""
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None
        return self.snapshot()

    def reset_utterance(self) -> None:
        """Reset rolling buffer so next speech starts from a clean context."""
        with self._lock:
            self._chunks.clear()
            self._chunk_samples = 0
        self.speech_started = False
        self.last_voice_activity_monotonic = 0.0

    def has_recent_voice_activity(self, within_seconds: float) -> bool:
        """Return True when speech energy was observed within the configured window."""
        if self.last_voice_activity_monotonic <= 0.0:
            return False
        return (time.monotonic() - self.last_voice_activity_monotonic) <= within_seconds


def list_input_devices() -> list[str]:
    """Return user-selectable input device names."""
    if sd is None:
        return ["default"]

    devices = ["default"]
    for info in sd.query_devices():
        max_input = int(info.get("max_input_channels", 0))
        if max_input > 0:
            devices.append(str(info.get("name", "unknown")))
    return devices

