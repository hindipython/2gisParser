"""Parser exceptions.
Kept small: parse errors are logged by the runner."""
class ParserException(Exception):
    pass


__all__ = [
    'ParserException',
]
