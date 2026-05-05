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
        self.target_sample_rate = sample_rate
        self.sample_rate = sample_rate
        self.max_seconds = max_seconds
        self.max_samples = max_seconds * sample_rate
        self.rms_threshold = rms_threshold
        self._chunks: deque[np.ndarray] = deque()
        self._chunk_samples = 0
        self._lock = threading.Lock()
        self._stream = None
        self.speech_started = False
        self.last_voice_activity_monotonic = 0.0
        self.noise_floor_rms = max(rms_threshold * 0.5, 1e-4)
        self.noise_floor_alpha = 0.03
        self.noise_floor_multiplier = 2.6
        self.min_voiced_chunks = 2
        self._voiced_streak = 0

    def start(self, device_name: str = "default") -> None:
        """Start microphone stream."""
        if sd is None:
            raise RuntimeError("sounddevice is required for recording")

        self.speech_started = False
        self.last_voice_activity_monotonic = 0.0
        self.noise_floor_rms = max(self.rms_threshold * 0.5, 1e-4)
        self._voiced_streak = 0
        with self._lock:
            self._chunks.clear()
            self._chunk_samples = 0

        def callback(indata: np.ndarray, frames: int, _time: object, status: object) -> None:
            if status:
                return
            chunk = np.copy(indata[:, 0])
            self._process_chunk(chunk, observed_at=time.monotonic())
            with self._lock:
                self._chunks.append(chunk)
                self._chunk_samples += frames
                while self._chunk_samples > self.max_samples and self._chunks:
                    removed = self._chunks.popleft()
                    self._chunk_samples -= len(removed)

        device = None if device_name == "default" else device_name
        chosen_sample_rate = self.target_sample_rate

        if device is not None:
            try:
                sd.check_input_settings(
                    device=device,
                    samplerate=chosen_sample_rate,
                    channels=1,
                    dtype="float32",
                )
            except Exception:
                info = sd.query_devices(device, "input")
                fallback_rate = float(info.get("default_samplerate", chosen_sample_rate))
                chosen_sample_rate = int(max(fallback_rate, 8_000))

        self.sample_rate = int(chosen_sample_rate)
        self.max_samples = self.max_seconds * self.sample_rate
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
        self.noise_floor_rms = max(self.rms_threshold * 0.5, 1e-4)
        self._voiced_streak = 0

    def has_recent_voice_activity(self, within_seconds: float) -> bool:
        """Return True when speech energy was observed within the configured window."""
        if self.last_voice_activity_monotonic <= 0.0:
            return False
        return (time.monotonic() - self.last_voice_activity_monotonic) <= within_seconds

    def _process_chunk(self, chunk: np.ndarray, observed_at: float) -> None:
        """Update speech activity state from a single audio chunk."""
        rms = self._rms(chunk)
        threshold = max(self.rms_threshold, self.noise_floor_rms * self.noise_floor_multiplier)
        if rms >= threshold:
            self._voiced_streak += 1
            if self._voiced_streak >= self.min_voiced_chunks:
                self.speech_started = True
                self.last_voice_activity_monotonic = observed_at
            return

        self._voiced_streak = 0
        alpha = self.noise_floor_alpha
        self.noise_floor_rms = ((1.0 - alpha) * self.noise_floor_rms) + (alpha * rms)
        self.noise_floor_rms = max(self.noise_floor_rms, 1e-4)

    @staticmethod
    def _rms(chunk: np.ndarray) -> float:
        """Compute RMS for a mono chunk."""
        if len(chunk) == 0:
            return 0.0
        return float(np.sqrt(np.mean(np.square(chunk))))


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

