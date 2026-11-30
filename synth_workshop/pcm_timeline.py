"""Frame-aligned uncompressed PCM assembly for the local tutorial editor.

A frame contains one sample for every channel. Padding BYTE counts can split a
sample (or a stereo frame), producing validly encoded but unintelligible audio.
"""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class PCMFormat:
    channels: int
    sample_width: int
    sample_rate: int

    def __post_init__(self):
        for value in (self.channels, self.sample_width, self.sample_rate):
            if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
                raise ValueError("PCM channels, sample width and rate must be positive integers")
        # These narration WAVs use signed PCM. 8-bit WAV silence has a different
        # midpoint and must not accidentally enter this zero-padding workflow.
        if self.sample_width not in (2, 3, 4):
            raise ValueError("Tutorial narration requires signed 16/24/32-bit PCM")

    @property
    def frame_bytes(self) -> int:
        return self.channels * self.sample_width

    def require_aligned(self, payload: bytes | bytearray) -> None:
        if len(payload) % self.frame_bytes:
            raise ValueError("PCM payload splits a sample frame")

    def silence(self, seconds: float) -> bytes:
        if not math.isfinite(seconds) or seconds < 0:
            raise ValueError("Silence duration must be finite and nonnegative")
        return bytes(round(seconds * self.sample_rate) * self.frame_bytes)

    def pad_to_frames(self, payload: bytearray, total_frames: int) -> None:
        self.require_aligned(payload)
        if not isinstance(total_frames, int) or isinstance(total_frames, bool) or total_frames < 0:
            raise ValueError("Target frame count must be a nonnegative integer")
        target_bytes = total_frames * self.frame_bytes
        if len(payload) > target_bytes:
            raise ValueError("Narration exceeds target duration; refusing to truncate speech")
        payload.extend(bytes(target_bytes - len(payload)))

    def seconds(self, payload: bytes | bytearray) -> float:
        self.require_aligned(payload)
        return len(payload) / self.frame_bytes / self.sample_rate
