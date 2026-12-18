"""Parsers by 2GIS URL type, checked in this order by the factory.
Every parser works on a prepared browser page adapter."""
from .firm import FirmParser
from .in_building import InBuildingParser
from .main import MainParser
