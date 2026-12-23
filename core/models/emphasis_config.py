"""Settings that decide which parts of an image matter. They apply to all styles."""

from dataclasses import dataclass


@dataclass(frozen=True)
class EmphasisConfig:
    texture_reduction: int = 50  # 0 keeps fur, foliage, and similar; 100 leaves only clear lines
    subject_focus: int = 50  # 0 treats all areas alike; 100 strongly favors the likely subject

    def __post_init__(self) -> None:
        if not 0 <= self.texture_reduction <= 100:
            raise ValueError("texture_reduction must be from 0 to 100")
        if not 0 <= self.subject_focus <= 100:
            raise ValueError("subject_focus must be from 0 to 100")


NO_EMPHASIS = EmphasisConfig(0, 0)
