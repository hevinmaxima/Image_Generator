"""Settings that decide which lines are drawn and which areas matter. They apply to all styles."""

from dataclasses import dataclass

type Area = tuple[float, float, float, float]  # left, top, right, bottom, from 0 to 1


@dataclass(frozen=True)
class EmphasisConfig:
    texture_reduction: int = 50  # 0 keeps fur, foliage, and similar; 100 leaves only clear lines
    subject_focus: int = 50  # 0 treats all areas alike; 100 strongly favors the subject
    color_edges: bool = True  # also find edges between areas of equal brightness
    subject_area: Area | None = None  # marked by the user; otherwise the subject is estimated

    def __post_init__(self) -> None:
        if not 0 <= self.texture_reduction <= 100:
            raise ValueError("texture_reduction must be from 0 to 100")
        if not 0 <= self.subject_focus <= 100:
            raise ValueError("subject_focus must be from 0 to 100")
        if self.subject_area is not None:
            left, top, right, bottom = self.subject_area
            if not (0 <= left < right <= 1 and 0 <= top < bottom <= 1):
                raise ValueError("subject_area must lie inside the image and not be empty")


NO_EMPHASIS = EmphasisConfig(texture_reduction=0, subject_focus=0, color_edges=False)
