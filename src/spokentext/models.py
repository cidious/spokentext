"""Shared data models used across the app."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class SegmentMeta:
    """Metadata for a recognized segment used by hallucination guards."""

    text: str
    avg_logprob: float | None = None
    no_speech_prob: float | None = None
    compression_ratio: float | None = None


@dataclass(slots=True)
class ASRResult:
    """Final ASR output with optional per-segment metadata."""

    text: str
    segments: list[SegmentMeta]

