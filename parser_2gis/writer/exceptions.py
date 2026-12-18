"""Writer layer exceptions.
Raised on misconfiguration before any file is written."""


class WriterUnknownFileFormat(Exception):
    """Raises when user specified an unknown output file format."""


__all__ = [
    'WriterUnknownFileFormat',
]
