"""First spatial module of the tourism framework research toolkit."""

from .boundary import load_boundary
from .errors import BoundaryError, GridError, OutputError
from .export import export_grid
from .grid import GridResult, GridSpec, build_hex_grid

__version__ = "0.1.0"
__all__ = [
    "BoundaryError",
    "GridError",
    "GridResult",
    "GridSpec",
    "OutputError",
    "build_hex_grid",
    "export_grid",
    "load_boundary",
]
