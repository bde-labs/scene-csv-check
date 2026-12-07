from dataclasses import dataclass, field
from fractions import Fraction
from typing import List, Optional


@dataclass(frozen=True)
class Scene:
    number: int
    start_frame: int
    start_tc: str
    start_s: str
    end_frame: int
    end_tc: str
    end_s: str
    length_frames: int
    length_tc: str
    length_s: str


@dataclass(frozen=True)
class Finding:
    scene: Optional[int]
    check_id: str
    severity: str
    message: str


@dataclass(frozen=True)
class Cut:
    scene: int
    start_frame: int
    end_frame: int
    first_zero_based: int
    last_zero_based: int
    ffmpeg_ss: str
    ffmpeg_to: str


@dataclass
class Report:
    findings: List[Finding] = field(default_factory=list)
    scenes: int = 0
    rate: Optional[Fraction] = None
    rate_source: Optional[str] = None
    cuts: Optional[List[Cut]] = None

    @property
    def has_error(self) -> bool:
        return any(f.severity == 'error' for f in self.findings)

    def count(self, severity: str) -> int:
        return sum(f.severity == severity for f in self.findings)
