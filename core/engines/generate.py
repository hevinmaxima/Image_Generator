"""Entry point of line-art generation in all modes."""

from core.engines.multi_line.engine import generate_multi_line
from core.engines.single_line.engine import generate_single_line
from core.models.image_document import ImageDocument
from core.models.line_art import LineArtResult
from core.models.multi_line_config import MultiLineConfig
from core.models.single_line_config import SingleLineConfig

type GenerationConfig = MultiLineConfig | SingleLineConfig


def generate_line_art(document: ImageDocument, config: GenerationConfig) -> LineArtResult:
    """Generate line art in the mode that the configuration belongs to."""
    if isinstance(config, SingleLineConfig):
        return generate_single_line(document, config)
    return generate_multi_line(document, config)
