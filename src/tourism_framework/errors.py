"""Expected, actionable input and output errors."""


class GridError(ValueError):
    """Invalid geometry, projection, or grid specification."""


class BoundaryError(GridError):
    """The supplied city boundary cannot be used safely."""


class OutputError(GridError):
    """Output cannot be produced without ambiguity or overwriting files."""
