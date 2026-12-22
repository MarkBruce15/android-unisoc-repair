"""
Device Model Database
Comprehensive database of Unisoc/Spreadtrum devices with USB VID/PID mappings
Based on AndroidUtility.exe device support lists
"""

from enum import Enum
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field
from ..core.exploits import ChipFamily


class Manufacturer(Enum):
    """Device manufacturers"""
    SAMSUNG = "Samsung"
    MOTOROLA = "Motorola"
    HMD = "HMD/Nokia"
    REALME = "Realme"
    ZTE = "ZTE"
    VIVO = "Vivo"
    XIAOMI = "Xiaomi"
    OPPO = "Oppo"
    ONEPLUS = "OnePlus"
    TECNO = "Tecno"
    INFINIX = "Infinix"
    ITel = "Itel"
    LAVA = "Lava"
    MICROMAX = "Micromax"
    NUBIA = "Nubia"
    UNKNOWN = "Unknown"


@dataclass
class DeviceModel:
    """Device model information"""
    name: str
    manufacturer: Manufacturer
    chip_family: ChipFamily
    chip_name: str
    
    # USB IDs for different modes
    vid_pid_brom: List[tuple] = field(default_factory=list)      # (vid, pid) for BROM mode
    vid_pid_fdl1: List[tuple] = field(default_factory=list)      # FDL1 mode
    vid_pid_fdl2: List[tuple] = field(default_factory=list)      # FDL2 mode
    vid_pid_diag: List[tuple] = field(default_factory=list)      # DIAG mode
    vid_pid_fastboot: List[tuple] = field(default_factory=list)  # Fastboot mode
    vid_pid_edl: List[tuple] = field(default_factory=list)       # EDL mode
    vid_pid_mtp: List[tuple] = field(default_factory=list)       # MTP mode
    
    # Repair configuration
    bit_versions: List[str] = field(default_factory=lambda: ["bit2"])  # Samsung bit versions
    needs_spl: bool = False
    needs_auth_bypass: bool = True
    supports_repartition: bool = False
    supports_rpmb_clear: bool = False
    supports_anticrack_remove: bool = False
    
    # Firmware info
    pac_patterns: List[str] = field(default_factory=list)
    firmware_notes: str = ""
    
    def get_all_vid_pids(self) -> List[tuple]:
        """Get all VID/PID pairs for this device"""
        all_pairs = []
        for attr in ['vid_pid_brom', 'vid_pid_fdl1', 'vid_pid_fdl2', 
                     'vid_pid_diag', 'vid_pid_fastboot', 'vid_pid_edl', 'vid_pid_mtp']:
            all_pairs.extend(getattr(self, attr, []))
        return all_pairs
    
    def matches_vid_pid(self, vid: int, pid: int) -> bool:
        """Check if VID/PID matches this device"""
        return (vid, pid) in self.get_all_vid_pids()


# Manufacturer constant for easy access
MANUFACTURERS = {m.value: m for m in Manufacturer}

# Chip family constant
CHIP_FAMILIES = {c.value: c for c in ChipFamily}


# Device database - populated from AndroidUtility.exe strings and known devices
DEVICE_DATABASE: List[DeviceModel] = [
    # ===== SAMSUNG UNISOC DEVICES =====
    
    # Galaxy A03 series (Tiger T606)
    DeviceModel(
        name="SM-A032F",
        manufacturer=Manufacturer.SAMSUNG,
        chip_family=ChipFamily.TIGER_T606,
        chip_name="Tiger T606",
        vid_pid_brom=[(0x04E8, 0x685D)],
        vid_pid_diag=[(0x04E8, 0x6860)],
        vid_pid_fdl1=[(0x04E8, 0x685E)],
        vid_pid_fdl2=[(0x04E8, 0x685F)],
        bit_versions=["bit2", "bit9"],
        needs_spl=True,
        needs_auth_bypass=True,
        supports_repartition=True,
        supports_rpmb_clear=True,
        supports_anticrack_remove=True,
        firmware_notes="Samsung A03 Core - Uses a032f_bit2_fdl1-sign.bin / a032f_bit2_lk-fdl2-sign.bin / a032f_bit9_u-boot-spl-16k-sign.bin"
    ),
    
    DeviceModel(
        name="SM-A035F",
        manufacturer=Manufacturer.SAMSUNG,
        chip_family=ChipFamily.TIGER_T606,
        chip_name="Tiger T606",
        vid_pid_brom=[(0x04E8, 0x685D)],
        vid_pid_diag=[(0x04E8, 0x6860)],
        vid_pid_fdl1=[(0x04E8, 0x685E)],
        vid_pid_fdl2=[(0x04E8, 0x685F)],
        bit_versions=["bit2", "bit9"],
        needs_spl=True,
        needs_auth_bypass=True,
        supports_repartition=True,
        supports_rpmb_clear=True,
        supports_anticrack_remove=True,
        firmware_notes="Samsung A03 - Uses a035f_bit2_fdl1-sign.bin / a035f_bit2_lk-fdl2-sign.bin / a035f_bit9_u-boot-spl-16k-sign.bin"
    ),
    
    DeviceModel(
        name="SM-A037F",
        manufacturer=Manufacturer.SAMSUNG,
        chip_family=ChipFamily.TIGER_T616,
        chip_name="Tiger T616",
        vid_pid_brom=[(0x04E8, 0x685D)],
        vid_pid_diag=[(0x04E8, 0x6860)],
        vid_pid_fdl1=[(0x04E8, 0x685E)],
        vid_pid_fdl2=[(0x04E8, 0x685F)],
        bit_versions=["bit2"],
        needs_spl=True,
        needs_auth_bypass=True,
        supports_repartition=True,
        supports_rpmb_clear=True,
        firmware_notes="Samsung A03s - Uses a037f_bit2_fdl1-sign.bin / a037f_bit2_lk-fdl2-sign.bin"
    ),
    
    # Galaxy A04 series (Tiger T616)
    DeviceModel(
        name="SM-A042F",
        manufacturer=Manufacturer.SAMSUNG,
        chip_family=ChipFamily.TIGER_T616,
        chip_name="Tiger T616",
        vid_pid_brom=[(0x04E8, 0x685D)],
        vid_pid_diag=[(0x04E8, 0x6860)],
        bit_versions=["bit2"],
        needs_spl=True,
        needs_auth_bypass=True,
        supports_repartition=True,
        supports_rpmb_clear=True,
        firmware_notes="Samsung A04 - Uses a042f_bit2_fdl1-sign.bin / a042f_bit2_lk-fdl2-sign.bin"
    ),
    
    # Galaxy A22 (Tiger T616)
    DeviceModel(
        name="SM-A226B",
        manufacturer=Manufacturer.SAMSUNG,
        chip_family=ChipFamily.TIGER_T616,
        chip_name="Tiger T616",
        vid_pid_brom=[(0x04E8, 0x685D)],
        vid_pid_diag=[(0x04E8, 0x6860)],
        bit_versions=["bit2"],
        needs_spl=True,
        needs_auth_bypass=True,
        supports_repartition=True,
        supports_rpmb_clear=True,
        firmware_notes="Samsung A22 - Uses a226b_bit2_fdl1-sign.bin / a226b_bit2_lk-fdl2-sign.bin"
    ),
    
    # Galaxy A24 (MTK but also has Unisoc variant)
    DeviceModel(
        name="SM-A245F",
        manufacturer=Manufacturer.SAMSUNG,
        chip_family=ChipFamily.TIGER_T616,
        chip_name="Tiger T616",
        vid_pid_brom=[(0x04E8, 0x685D)],
        vid_pid_diag=[(0x04E8, 0x6860)],
        bit_versions=["bit2"],
        needs_spl=True,
        firmware_notes="Samsung A24 (Unisoc variant)"
    ),
    
    # Galaxy A32 5G (Tiger T606)
    DeviceModel(
        name="SM-A326U",
        manufacturer=Manufacturer.SAMSUNG,
        chip_family=ChipFamily.TIGER_T606,
        chip_name="Tiger T606",
        vid_pid_brom=[(0x04E8, 0x685D)],
        vid_pid_diag=[(0x04E8, 0x6860)],
        bit_versions=["bit8"],
        needs_spl=True,
        needs_auth_bypass=True,
        supports_repartition=True,
        supports_rpmb_clear=True,
        firmware_notes="Samsung A32 5G - Uses a326u_bit8_fdl1-sign.bin / a326u_bit8_lk-fdl2-sign.bin"
    ),
    
    # Galaxy G532F (SC9832E)
    DeviceModel(
        name="SM-G532F",
        manufacturer=Manufacturer.SAMSUNG,
        chip_family=ChipFamily.SC9832,
        chip_name="SC9832E",
        vid_pid_brom=[(0x04E8, 0x685D)],
        vid_pid_diag=[(0x04E8, 0x6860)],
        bit_versions=["bit2"],
        needs_spl=True,
        needs_auth_bypass=True,
        firmware_notes="Samsung J2 Core - Uses g532f_bit2_fdl1-sign.bin / g532f_bit2_lk-fdl2-sign.bin"
    ),
    
    # Galaxy Tab A7 Lite (Tiger T606)
    DeviceModel(
        name="SM-T509",
        manufacturer=Manufacturer.SAMSUNG,
        chip_family=ChipFamily.TIGER_T606,
        chip_name="Tiger T606",
        vid_pid_brom=[(0x04E8, 0x685D)],
        vid_pid_diag=[(0x04E8, 0x6860)],
        bit_versions=["bit2"],
        needs_spl=True,
        needs_auth_bypass=True,
        supports_repartition=True,
        firmware_notes="Samsung Tab A7 Lite - Uses t509_bit2_fdl1-sign.bin / t509_bit2_lk-fdl2-sign.bin"
    ),
    
    # ===== MOTOROLA UNISOC DEVICES =====
    
    DeviceModel(
        name="MOTO.G04",
        manufacturer=Manufacturer.MOTOROLA,
        chip_family=ChipFamily.TIGER_T760,
        chip_name="Tiger T760 (UMS9230)",
        vid_pid_brom=[(0x22B8, 0x0001), (0x1782, 0x4D00)],
        vid_pid_diag=[(0x22B8, 0x0002)],
        vid_pid_fdl1=[(0x1782, 0x4D02)],
        vid_pid_fdl2=[(0x1782, 0x4D03)],
        needs_auth_bypass=True,
        supports_repartition=True,
        supports_rpmb_clear=True,
        firmware_notes="Moto G04 (XT2421-4) - Uses UMS9230 v1 exploit"
    ),
    
    DeviceModel(
        name="MOTO.G04s",
        manufacturer=Manufacturer.MOTOROLA,
        chip_family=ChipFamily.TIGER_T760,
        chip_name="Tiger T760 (UMS9230)",
        vid_pid_brom=[(0x22B8, 0x0001), (0x1782, 0x4D00)],
        vid_pid_diag=[(0x22B8, 0x0002)],
        needs_auth_bypass=True,
        supports_repartition=True,
        supports_rpmb_clear=True,
        firmware_notes="Moto G04s (XT2421-8) - Uses UMS9230 v1 exploit"
    ),
    
    DeviceModel(
        name="MOTO.G14",
        manufacturer=Manufacturer.MOTOROLA,
        chip_family=ChipFamily.TIGER_T760,
        chip_name="Tiger T760 (UMS9230)",
        vid_pid_brom=[(0x22B8, 0x0001), (0x1782, 0x4D00)],
        vid_pid_diag=[(0x22B8, 0x0002)],
        needs_auth_bypass=True,
        supports_repartition=True,
        supports_rpmb_clear=True,
        firmware_notes="Moto G14 (XT2341-2) - Uses UMS9230 v1 exploit"
    ),
    
    DeviceModel(
        name="MOTO.E14",
        manufacturer=Manufacturer.MOTOROLA,
        chip_family=ChipFamily.TIGER_T760,
        chip_name="Tiger T760 (UMS9230)",
        vid_pid_brom=[(0x22B8, 0x0001), (0x1782, 0x4D00)],
        vid_pid_diag=[(0x22B8, 0x0002)],
        needs_auth_bypass=True,
        supports_repartition=True,
        supports_rpmb_clear=True,
        firmware_notes="Moto E14 (XT2421-12) - Uses UMS9230 v1 exploit"
    ),
    
    DeviceModel(
        name="MOTO.G35",
        manufacturer=Manufacturer.MOTOROLA,
        chip_family=ChipFamily.TIGER_T760,
        chip_name="Tiger T760 (UMS9230)",
        vid_pid_brom=[(0x22B8, 0x0001), (0x1782, 0x4D00)],
        vid_pid_diag=[(0x22B8, 0x0002)],
        needs_auth_bypass=True,
        supports_repartition=True,
        supports_rpmb_clear=True,
        firmware_notes="Moto G35 5G (XT2433-4) - Uses UMS9230 v1 exploit"
    ),
    
    # ===== HMD / NOKIA UNISOC DEVICES =====
    
    DeviceModel(
        name="HMD.T760",
        manufacturer=Manufacturer.HMD,
        chip_family=ChipFamily.TIGER_T760,
        chip_name="Tiger T760 (UMS9230)",
        vid_pid_brom=[(0x1782, 0x4D00)],
        vid_pid_diag=[(0x1782, 0x4D04)],
        needs_auth_bypass=True,
        supports_repartition=True,
        firmware_notes="HMD/Nokia T760 device"
    ),
    
    # ===== REALME UNISOC DEVICES =====
    
    DeviceModel(
        name="Realme.C71",
        manufacturer=Manufacturer.REALME,
        chip_family=ChipFamily.TIGER_T760,
        chip_name="Tiger T760 (UMS9230)",
        vid_pid_brom=[(0x1782, 0x4D00)],
        vid_pid_diag=[(0x1782, 0x4D04)],
        needs_auth_bypass=True,
        supports_repartition=True,
        firmware_notes="Realme C71 (T7250) - Uses UMS9230 v1 exploit"
    ),
    
    # ===== ZTE UNISOC DEVICES =====
    
    DeviceModel(
        name="ZTE.T760",
        manufacturer=Manufacturer.ZTE,
        chip_family=ChipFamily.TIGER_T760,
        chip_name="Tiger T760 (UMS9230)",
        vid_pid_brom=[(0x1782, 0x4D00)],
        vid_pid_diag=[(0x1782, 0x4D04)],
        needs_auth_bypass=True,
        supports_repartition=True,
        firmware_notes="ZTE T760/T820 device"
    ),
    
    DeviceModel(
        name="ZTE.T820",
        manufacturer=Manufacturer.ZTE,
        chip_family=ChipFamily.TIGER_T820,
        chip_name="Tiger T820 (UMS9620)",
        vid_pid_brom=[(0x1782, 0x4D00)],
        vid_pid_diag=[(0x1782, 0x4D04)],
        needs_auth_bypass=True,
        supports_repartition=True,
        firmware_notes="ZTE T820 device - Uses UMS9620 2H10 exploit"
    ),
    
    # ===== GENERIC UNISOC CHIP DEVICES =====
    
    DeviceModel(
        name="Generic.SC7731E",
        manufacturer=Manufacturer.UNKNOWN,
        chip_family=ChipFamily.SC7731,
        chip_name="SC7731E",
        vid_pid_brom=[(0x1782, 0x4D00), (0x1782, 0x4D01), (0x0525, 0xA4A7)],
        vid_pid_fdl1=[(0x1782, 0x4D02)],
        vid_pid_fdl2=[(0x1782, 0x4D03)],
        vid_pid_diag=[(0x0525, 0xA4A5), (0x1782, 0x4D04)],
        needs_auth_bypass=True,
        firmware_notes="Generic SC7731E device"
    ),
    
    DeviceModel(
        name="Generic.SC9832E",
        manufacturer=Manufacturer.UNKNOWN,
        chip_family=ChipFamily.SC9832,
        chip_name="SC9832E",
        vid_pid_brom=[(0x1782, 0x4D00), (0x1782, 0x4D01), (0x0525, 0xA4A7)],
        vid_pid_fdl1=[(0x1782, 0x4D02)],
        vid_pid_fdl2=[(0x1782, 0x4D03)],
        vid_pid_diag=[(0x0525, 0xA4A5), (0x1782, 0x4D04)],
        needs_auth_bypass=True,
        firmware_notes="Generic SC9832E device"
    ),
    
    DeviceModel(
        name="Generic.SC9863A",
        manufacturer=Manufacturer.UNKNOWN,
        chip_family=ChipFamily.SC9863,
        chip_name="SC9863A",
        vid_pid_brom=[(0x1782, 0x4D00), (0x1782, 0x4D01), (0x0525, 0xA4A7)],
        vid_pid_fdl1=[(0x1782, 0x4D02)],
        vid_pid_fdl2=[(0x1782, 0x4D03)],
        vid_pid_diag=[(0x0525, 0xA4A5), (0x1782, 0x4D04)],
        needs_auth_bypass=True,
        supports_repartition=True,
        firmware_notes="Generic SC9863A device"
    ),
    
    DeviceModel(
        name="Generic.T606",
        manufacturer=Manufacturer.UNKNOWN,
        chip_family=ChipFamily.TIGER_T606,
        chip_name="Tiger T606",
        vid_pid_brom=[(0x1782, 0x4D00), (0x1782, 0x4D01), (0x0525, 0xA4A7)],
        vid_pid_fdl1=[(0x1782, 0x4D02)],
        vid_pid_fdl2=[(0x1782, 0x4D03)],
        vid_pid_diag=[(0x0525, 0xA4A5), (0x1782, 0x4D04)],
        needs_auth_bypass=True,
        supports_repartition=True,
        supports_rpmb_clear=True,
        firmware_notes="Generic Tiger T606 device"
    ),
    
    DeviceModel(
        name="Generic.T610",
        manufacturer=Manufacturer.UNKNOWN,
        chip_family=ChipFamily.TIGER_T610,
        chip_name="Tiger T610",
        vid_pid_brom=[(0x1782, 0x4D00), (0x1782, 0x4D01), (0x0525, 0xA4A7)],
        vid_pid_fdl1=[(0x1782, 0x4D02)],
        vid_pid_fdl2=[(0x1782, 0x4D03)],
        vid_pid_diag=[(0x0525, 0xA4A5), (0x1782, 0x4D04)],
        needs_auth_bypass=True,
        supports_repartition=True,
        firmware_notes="Generic Tiger T610 device"
    ),
    
    DeviceModel(
        name="Generic.T612",
        manufacturer=Manufacturer.UNKNOWN,
        chip_family=ChipFamily.TIGER_T612,
        chip_name="Tiger T612",
        vid_pid_brom=[(0x1782, 0x4D00), (0x1782, 0x4D01), (0x0525, 0xA4A7)],
        vid_pid_fdl1=[(0x1782, 0x4D02)],
        vid_pid_fdl2=[(0x1782, 0x4D03)],
        vid_pid_diag=[(0x0525, 0xA4A5), (0x1782, 0x4D04)],
        needs_auth_bypass=True,
        supports_repartition=True,
        firmware_notes="Generic Tiger T612 device"
    ),
    
    DeviceModel(
        name="Generic.T616",
        manufacturer=Manufacturer.UNKNOWN,
        chip_family=ChipFamily.TIGER_T616,
        chip_name="Tiger T616",
        vid_pid_brom=[(0x1782, 0x4D00), (0x1782, 0x4D01), (0x0525, 0xA4A7)],
        vid_pid_fdl1=[(0x1782, 0x4D02)],
        vid_pid_fdl2=[(0x1782, 0x4D03)],
        vid_pid_diag=[(0x0525, 0xA4A5), (0x1782, 0x4D04)],
        needs_auth_bypass=True,
        supports_repartition=True,
        supports_rpmb_clear=True,
        firmware_notes="Generic Tiger T616 device"
    ),
    
    DeviceModel(
        name="Generic.T760",
        manufacturer=Manufacturer.UNKNOWN,
        chip_family=ChipFamily.TIGER_T760,
        chip_name="Tiger T760 (UMS9230)",
        vid_pid_brom=[(0x1782, 0x4D00), (0x1782, 0x4D01), (0x0525, 0xA4A7)],
        vid_pid_fdl1=[(0x1782, 0x4D02)],
        vid_pid_fdl2=[(0x1782, 0x4D03)],
        vid_pid_diag=[(0x0525, 0xA4A5), (0x1782, 0x4D04)],
        needs_auth_bypass=True,
        supports_repartition=True,
        supports_rpmb_clear=True,
        firmware_notes="Generic Tiger T760/UMS9230 device"
    ),
    
    DeviceModel(
        name="Generic.T820",
        manufacturer=Manufacturer.UNKNOWN,
        chip_family=ChipFamily.TIGER_T820,
        chip_name="Tiger T820 (UMS9620)",
        vid_pid_brom=[(0x1782, 0x4D00), (0x1782, 0x4D01), (0x0525, 0xA4A7)],
        vid_pid_fdl1=[(0x1782, 0x4D02)],
        vid_pid_fdl2=[(0x1782, 0x4D03)],
        vid_pid_diag=[(0x0525, 0xA4A5), (0x1782, 0x4D04)],
        needs_auth_bypass=True,
        supports_repartition=True,
        supports_rpmb_clear=True,
        firmware_notes="Generic Tiger T820/UMS9620 device"
    ),
]


# Build lookup indexes
_MODEL_BY_NAME: Dict[str, DeviceModel] = {}
_MODEL_BY_VID_PID: Dict[tuple, DeviceModel] = {}

for model in DEVICE_DATABASE:
    _MODEL_BY_NAME[model.name.lower()] = model
    for vid, pid in model.get_all_vid_pids():
        _MODEL_BY_VID_PID[(vid, pid)] = model


def get_model_by_name(name: str) -> Optional[DeviceModel]:
    """Get device model by name (case-insensitive)"""
    return _MODEL_BY_NAME.get(name.lower())


def get_model_by_vid_pid(vid: int, pid: int) -> Optional[DeviceModel]:
    """Get device model by VID/PID"""
    return _MODEL_BY_VID_PID.get((vid, pid))


def list_all_models() -> List[DeviceModel]:
    """Get all device models"""
    return DEVICE_DATABASE.copy()


def get_models_by_manufacturer(manufacturer: Manufacturer) -> List[DeviceModel]:
    """Get all models for a manufacturer"""
    return [m for m in DEVICE_DATABASE if m.manufacturer == manufacturer]


def get_models_by_chip_family(chip_family: ChipFamily) -> List[DeviceModel]:
    """Get all models for a chip family"""
    return [m for m in DEVICE_DATABASE if m.chip_family == chip_family]


def search_models(query: str) -> List[DeviceModel]:
    """Search models by name"""
    query = query.lower()
    return [m for m in DEVICE_DATABASE if query in m.name.lower()]