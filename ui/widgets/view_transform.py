"""Scale and position math for viewing an image. Independent of Qt."""

MAX_SCALE = 16.0


class ViewTransform:
    """Maps image pixels to view pixels: view = offset + image * scale.

    Sizes and positions are in physical screen pixels, so a scale of 1 is actual size.
    The image is centered when it is smaller than the view, and otherwise always covers it.
    """

    def __init__(self, image_size: tuple[int, int], view_size: tuple[int, int]) -> None:
        self._image_size = image_size
        self._view_size = _at_least_one(view_size)
        self.scale = 1.0
        self.offset = (0.0, 0.0)
        self.is_fitted = True
        self.fit()

    @property
    def fit_scale(self) -> float:
        """The scale that shows the whole image without enlarging it. Also the minimum."""
        return min(
            1.0,
            self._view_size[0] / self._image_size[0],
            self._view_size[1] / self._image_size[1],
        )

    @property
    def can_zoom_in(self) -> bool:
        return self.scale < MAX_SCALE

    @property
    def can_zoom_out(self) -> bool:
        return self.scale > self.fit_scale

    @property
    def can_pan(self) -> bool:
        width, height = self.scaled_size
        # The tolerance absorbs rounding when the image exactly fits.
        return width > self._view_size[0] + 0.01 or height > self._view_size[1] + 0.01

    @property
    def scaled_size(self) -> tuple[float, float]:
        return self._image_size[0] * self.scale, self._image_size[1] * self.scale

    def fit(self) -> None:
        """Show the whole image, and keep doing so when the view is resized."""
        self.scale = self.fit_scale
        self.is_fitted = True
        self._constrain_offset()

    def zoom_by(self, factor: float, anchor: tuple[float, float] | None = None) -> None:
        """Multiply the scale, keeping the image point under the anchor in place."""
        self.zoom_to(self.scale * factor, anchor)
        self.is_fitted = self.scale <= self.fit_scale

    def zoom_to(self, scale: float, anchor: tuple[float, float] | None = None) -> None:
        """Set the scale within its limits. The anchor defaults to the view center."""
        x, y = anchor or self._view_center()
        image_x, image_y = self.to_image(x, y)
        self.scale = min(max(scale, self.fit_scale), MAX_SCALE)
        self.is_fitted = False
        self.offset = (x - image_x * self.scale, y - image_y * self.scale)
        self._constrain_offset()

    def pan_by(self, dx: float, dy: float) -> None:
        """Move the image, stopping at its edges."""
        self.offset = (self.offset[0] + dx, self.offset[1] + dy)
        self._constrain_offset()

    def resize_view(self, view_size: tuple[int, int]) -> None:
        """Refit a fitted image; otherwise keep the scale and the point at the center."""
        center = self.to_image(*self._view_center())
        self._view_size = _at_least_one(view_size)
        if self.is_fitted:
            self.fit()
            return
        self.scale = max(self.scale, self.fit_scale)
        x, y = self._view_center()
        self.offset = (x - center[0] * self.scale, y - center[1] * self.scale)
        self._constrain_offset()

    def match(self, other: "ViewTransform") -> None:
        """Take over the scale and center of a view of equally sized content."""
        if other.is_fitted:
            self.fit()
            return
        center = other.to_image(*other._view_center())
        self.zoom_to(other.scale)
        x, y = self._view_center()
        self.offset = (x - center[0] * self.scale, y - center[1] * self.scale)
        self._constrain_offset()

    def to_image(self, x: float, y: float) -> tuple[float, float]:
        """Convert a view position to image coordinates."""
        return (x - self.offset[0]) / self.scale, (y - self.offset[1]) / self.scale

    def _view_center(self) -> tuple[float, float]:
        return self._view_size[0] / 2, self._view_size[1] / 2

    def _constrain_offset(self) -> None:
        width, height = self.scaled_size
        self.offset = (
            _constrain(self.offset[0], width, self._view_size[0]),
            _constrain(self.offset[1], height, self._view_size[1]),
        )


def _constrain(offset: float, content: float, view: float) -> float:
    if content <= view:
        return (view - content) / 2
    return min(0.0, max(view - content, offset))


def _at_least_one(size: tuple[int, int]) -> tuple[int, int]:
    return max(1, size[0]), max(1, size[1])
