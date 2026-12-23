"""Entry point of the Artistic Multi-Line mode."""

from core.engines.multi_line.contour_engine import generate_contours
from core.engines.multi_line.flow_engine import generate_flow
from core.engines.multi_line.hatching_engine import generate_hatching
from core.models.image_document import ImageDocument
from core.models.line_art import GenerationMode, LineArtResult
from core.models.multi_line_config import MultiLineConfig
from core.models.shading_config import FlowConfig, HatchingConfig


def generate_multi_line(document: ImageDocument, config: MultiLineConfig) -> LineArtResult:
    """Run the selected strategies and combine their layers, with contours on top."""
    results = []
    if isinstance(config.shading, FlowConfig):
        results.append(generate_flow(document, config.shading, config.emphasis))
    elif isinstance(config.shading, HatchingConfig):
        results.append(generate_hatching(document, config.shading, config.emphasis))
    if config.contours is not None:
        results.append(generate_contours(document, config.contours, config.emphasis))
    return LineArtResult(
        width=document.width,
        height=document.height,
        mode=GenerationMode.MULTI_LINE,
        engine="+".join(result.engine for result in results),
        paths=tuple(path for result in results for path in result.paths),
        notes=tuple(note for result in results for note in result.notes),
    )
