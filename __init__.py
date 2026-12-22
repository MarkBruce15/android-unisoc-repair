"""
Unisoc Dead Boot Repair - Python Implementation
Replicates AndroidUtility.exe Unisoc tab functionality for repairing dead Unisoc devices.

Supports multiple repair methods:
- By MODEL (using pre-defined loader/exploit for specific device models)
- By DUMP (using a full firmware dump)
- By PAC (writing PAC firmware package)
- By XML (XML-based flashing like MTK)
- Via TAR_ROM (Samsung TAR-based repair)

Protocols: BROM, FDL1/FDL2, DIAG, Fastboot/EDL
"""

__version__ = "1.0.0"
__author__ = "Reverse engineered from AndroidUtility.exe"

from .core.device import UnisocDevice, UnisocMode
from .core.pac import PACFile, PACPartition
from .core.fdl import FDLLoader, FDL1, FDL2
from .core.brom import BROMProtocol
from .core.diag import DIAGProtocol
from .core.exploits import ExploitManager, get_exploit_for_chip
from .repair import UnisocRepair, RepairMethod
from .models import DeviceModel, get_model_by_name, get_model_by_vid_pid

__all__ = [
    "UnisocDevice",
    "UnisocMode",
    "PACFile",
    "PACPartition",
    "FDLLoader",
    "FDL1",
    "FDL2",
    "BROMProtocol",
    "DIAGProtocol",
    "ExploitManager",
    "get_exploit_for_chip",
    "UnisocRepair",
    "RepairMethod",
    "DeviceModel",
    "get_model_by_name",
    "get_model_by_vid_pid",
]