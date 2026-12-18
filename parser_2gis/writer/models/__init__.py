"""Pydantic models of the 2GIS Catalog Item API document.
Used by CSVWriter to validate and flatten items."""
from .catalog_item import CatalogItem

__all__ = [
    'CatalogItem',
]
