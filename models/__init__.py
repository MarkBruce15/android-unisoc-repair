"""
Unisoc Device Models Database
Contains known device models, their USB IDs, chip families, and repair configurations
"""

from .database import DeviceModel, get_model_by_name, get_model_by_vid_pid, list_all_models
from .database import MANUFACTURERS, CHIP_FAMILIES

__all__ = [
    "DeviceModel",
    "get_model_by_name",
    "get_model_by_vid_pid",
    "list_all_models",
    "MANUFACTURERS",
    "CHIP_FAMILIES",
]