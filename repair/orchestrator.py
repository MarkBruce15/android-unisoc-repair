"""
Unisoc Repair Orchestrator
Main entry point for repairing dead Unisoc devices using multiple methods
"""

import os
import logging
import time
from enum import Enum
from typing import Optional, List, Dict, Any, Callable
from dataclasses import dataclass, field
from pathlib import Path

from ..core.device import UnisocDevice, UnisocMode, list_unisoc_devices
from ..core.pac import PACFile, PACPartition
from ..core.brom import BROMProtocol, get_samsung_spl_loader
from ..core.fdl import FDL1, FDL2, detect_fdl_version
from ..core.diag import DIAGProtocol, DIAGCommand
from ..core.exploits import ExploitManager, get_samsung_config, get_moto_config, ChipFamily
from ..models import DeviceModel, get_model_by_name, get_model_by_vid_pid

logger = logging.getLogger(__name__)


class RepairMethod(Enum):
    """Available repair methods"""
    BY_MODEL = "by_model"           # Use pre-defined loader/exploit for specific model
    BY_DUMP = "by_dump"             # Use full firmware dump
    BY_PAC = "by_pac"               # Write PAC firmware package
    BY_XML = "by_xml"               # XML-based flashing (MTK-style)
    BY_TAR_ROM = "by_tar_rom"       # Samsung TAR-based repair
    AUTO = "auto"                   # Automatically detect best method


@dataclass
class RepairResult:
    """Result of a repair operation"""
    success: bool
    method: RepairMethod
    message: str
    details: Dict[str, Any] = field(default_factory=dict)
    duration_seconds: float = 0.0
    partitions_flashed: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)


class ProgressCallback:
    """Callback interface for progress reporting"""
    def on_progress(self, stage: str, percent: float, message: str):
        pass
        
    def on_log(self, level: str, message: str):
        pass


class UnisocRepair:
    """Main repair orchestrator for Unisoc devices"""
    
    def __init__(self, exploit_dir: str = "exploits", firmware_dir: str = "firmware"):
        self.exploit_dir = exploit_dir
        self.firmware_dir = firmware_dir
        self.exploit_manager = ExploitManager(exploit_dir)
        self.device: Optional[UnisocDevice] = None
        self.model: Optional[DeviceModel] = None
        self.progress_callback: Optional[ProgressCallback] = None
        self._stop_requested = False
        
    def set_progress_callback(self, callback: ProgressCallback):
        """Set progress callback"""
        self.progress_callback = callback
        
    def _report_progress(self, stage: str, percent: float, message: str):
        """Report progress"""
        if self.progress_callback:
            self.progress_callback.on_progress(stage, percent, message)
        logger.info(f"[{stage}] {percent:.1f}% - {message}")
        
    def _report_log(self, level: str, message: str):
        """Report log message"""
        if self.progress_callback:
            self.progress_callback.on_log(level, message)
        getattr(logger, level.lower())(message)
        
    def stop(self):
        """Request stop of current operation"""
        self._stop_requested = True
        
    def find_device(self, vid: int = None, pid: int = None, 
                    mode: UnisocMode = None) -> bool:
        """Find and connect to Unisoc device"""
        self.device = UnisocDevice(vid, pid)
        if self.device.find_device(vid, pid, mode):
            self._identify_model()
            return True
        return False
        
    def _identify_model(self):
        """Identify device model from USB IDs"""
        if not self.device:
            return
            
        self.model = get_model_by_vid_pid(self.device.vid, self.device.pid)
        if self.model:
            self._report_log("info", f"Identified model: {self.model.name} ({self.model.chip_family.name})")
        else:
            self._report_log("warning", f"Unknown model: VID={self.device.vid:04X}, PID={self.device.pid:04X}")
            
    def list_devices(self) -> List[Dict]:
        """List all connected Unisoc devices"""
        devices = list_unisoc_devices()
        result = []
        for vid, pid, mode, desc in devices:
            model = get_model_by_vid_pid(vid, pid)
            result.append({
                "vid": vid,
                "pid": pid,
                "mode": mode.name,
                "description": desc,
                "model": model.name if model else "Unknown",
                "chip": model.chip_family.name if model else "Unknown",
            })
        return result
        
    def repair(self, method: RepairMethod = RepairMethod.AUTO, 
               **kwargs) -> RepairResult:
        """Main repair entry point"""
        start_time = time.time()
        
        if not self.device or not self.device.is_connected:
            return RepairResult(
                success=False,
                method=method,
                message="No device connected",
                duration_seconds=time.time() - start_time
            )
            
        if method == RepairMethod.AUTO:
            method = self._detect_best_method()
            
        self._report_progress("repair", 0, f"Starting repair using {method.value}")
        
        try:
            if method == RepairMethod.BY_MODEL:
                result = self._repair_by_model(**kwargs)
            elif method == RepairMethod.BY_DUMP:
                result = self._repair_by_dump(**kwargs)
            elif method == RepairMethod.BY_PAC:
                result = self._repair_by_pac(**kwargs)
            elif method == RepairMethod.BY_XML:
                result = self._repair_by_xml(**kwargs)
            elif method == RepairMethod.BY_TAR_ROM:
                result = self._repair_by_tar_rom(**kwargs)
            else:
                result = RepairResult(
                    success=False,
                    method=method,
                    message=f"Unknown repair method: {method}",
                    duration_seconds=time.time() - start_time
                )
                
        except Exception as e:
            logger.exception("Repair failed")
            result = RepairResult(
                success=False,
                method=method,
                message=f"Repair failed: {e}",
                duration_seconds=time.time() - start_time,
                errors=[str(e)]
            )
            
        result.duration_seconds = time.time() - start_time
        self._report_progress("repair", 100, f"Repair {'completed' if result.success else 'failed'}: {result.message}")
        return result
        
    def _detect_best_method(self) -> RepairMethod:
        """Auto-detect best repair method based on device state"""
        if not self.model:
            return RepairMethod.BY_PAC  # Default to PAC if unknown
            
        # Check device mode
        if self.device.mode == UnisocMode.BROM:
            if self.model.manufacturer == "Samsung":
                return RepairMethod.BY_MODEL  # Samsung needs specific SPL loaders
            return RepairMethod.BY_MODEL
            
        elif self.device.mode == UnisocMode.DIAG:
            return RepairMethod.BY_PAC  # DIAG mode can write PAC
            
        elif self.device.mode in (UnisocMode.FDL1, UnisocMode.FDL2):
            return RepairMethod.BY_MODEL
            
        return RepairMethod.BY_PAC
        
    def _repair_by_model(self, **kwargs) -> RepairResult:
        """Repair using model-specific loaders/exploits (Samsung SPL, etc.)"""
        self._report_progress("by_model", 10, "Starting model-specific repair")
        
        if not self.model:
            return RepairResult(
                success=False,
                method=RepairMethod.BY_MODEL,
                message="Device model not identified"
            )
            
        # Samsung devices need SPL loaders
        if self.model.manufacturer == "Samsung":
            return self._repair_samsung_by_model(**kwargs)
            
        # Motorola devices
        if self.model.manufacturer == "Motorola":
            return self._repair_moto_by_model(**kwargs)
            
        # Generic Unisoc
        return self._repair_generic_by_model(**kwargs)
        
    def _repair_samsung_by_model(self, **kwargs) -> RepairResult:
        """Repair Samsung Unisoc device using SPL loaders"""
        self._report_progress("samsung_model", 20, "Detected Samsung device, loading SPL loaders")
        
        # Get Samsung SPL config
        spl_config = get_samsung_config(self.model.name)
        if not spl_config:
            return RepairResult(
                success=False,
                method=RepairMethod.BY_MODEL,
                message=f"No SPL config for Samsung model: {self.model.name}"
            )
            
        # Connect in BROM mode
        brom = BROMProtocol(self.device)
        if not brom.connect():
            return RepairResult(
                success=False,
                method=RepairMethod.BY_MODEL,
                message="Failed to connect in BROM mode"
            )
            
        self._report_progress("samsung_model", 40, "Connected to BROM, sending SPL loader")
        
        # Determine bit version (usually bit2 for newer, bit9 for older)
        bit_version = kwargs.get("bit_version", "bit2")
        
        # Load FDL1 (first stage)
        fdl1_data = self.exploit_manager.get_samsung_spl(self.model.name, bit_version, "fdl1")
        if not fdl1_data:
            return RepairResult(
                success=False,
                method=RepairMethod.BY_MODEL,
                message=f"FDL1 SPL not found for {self.model.name} {bit_version}"
            )
            
        # Write FDL1 to device memory
        if not brom.write_memory(brom.da_address, fdl1_data):
            return RepairResult(
                success=False,
                method=RepairMethod.BY_MODEL,
                message="Failed to write FDL1 SPL"
            )
            
        self._report_progress("samsung_model", 60, "FDL1 sent, transitioning to FDL2")
        
        # Load FDL2
        fdl2_data = self.exploit_manager.get_samsung_spl(self.model.name, bit_version, "lk_fdl2")
        if not fdl2_data:
            fdl2_data = self.exploit_manager.get_samsung_spl(self.model.name, bit_version, "fdl2")
            
        if fdl2_data:
            if not brom.write_memory(brom.da_address + 0x100000, fdl2_data):
                return RepairResult(
                    success=False,
                    method=RepairMethod.BY_MODEL,
                    message="Failed to write FDL2 SPL"
                )
                
        # Jump to FDL
        if not brom.reboot_to_fdl():
            return RepairResult(
                success=False,
                method=RepairMethod.BY_MODEL,
                message="Failed to reboot to FDL mode"
            )
            
        # Wait for FDL device
        time.sleep(3)
        
        # Now use FDL2 for flashing
        return self._flash_via_fdl2(**kwargs)
        
    def _repair_moto_by_model(self, **kwargs) -> RepairResult:
        """Repair Motorola Unisoc device"""
        self._report_progress("moto_model", 20, "Detected Motorola device")
        
        moto_config = get_moto_config(self.model.name)
        if not moto_config:
            return RepairResult(
                success=False,
                method=RepairMethod.BY_MODEL,
                message=f"No config for Motorola model: {self.model.name}"
            )
            
        # Use UMS9230 v1 exploit for most Moto Unisoc devices
        return self._repair_generic_by_model(exploit_name="ums9230_v1", **kwargs)
        
    def _repair_generic_by_model(self, exploit_name: str = None, **kwargs) -> RepairResult:
        """Generic model-based repair using chip-specific exploits"""
        self._report_progress("generic_model", 20, "Starting generic model repair")
        
        # Get chip ID from BROM
        brom = BROMProtocol(self.device)
        if not brom.connect():
            return RepairResult(
                success=False,
                method=RepairMethod.BY_MODEL,
                message="Failed to connect in BROM mode"
            )
            
        chip_id = brom.chip_info.chip_id if brom.chip_info else 0
        config = self.exploit_manager.get_config(chip_id)
        
        if not config:
            return RepairResult(
                success=False,
                method=RepairMethod.BY_MODEL,
                message=f"No exploit config for chip ID: 0x{chip_id:08X}"
            )
            
        self._report_progress("generic_model", 40, f"Using exploit for {config.exploit_name}")
        
        # Load and send exploit
        fdl1_data = self.exploit_manager.get_fdl1_exploit(chip_id)
        if fdl1_data:
            brom.write_memory(config.random_address, fdl1_data)
            # Execute exploit...
            
        # Transition to FDL2 and flash
        return self._flash_via_fdl2(**kwargs)
        
    def _flash_via_fdl2(self, **kwargs) -> RepairResult:
        """Flash partitions via FDL2"""
        self._report_progress("fdl2_flash", 70, "Switching to FDL2 for flashing")
        
        # Reconnect as FDL2
        time.sleep(2)
        fdl_device = UnisocDevice()
        if not fdl_device.find_device(mode=UnisocMode.FDL2):
            return RepairResult(
                success=False,
                method=RepairMethod.BY_MODEL,
                message="Device not found in FDL2 mode"
            )
            
        fdl2 = FDL2(fdl_device)
        if not fdl2.connect():
            return RepairResult(
                success=False,
                method=RepairMethod.BY_MODEL,
                message="Failed to connect to FDL2"
            )
            
        # Get partition table
        partitions = fdl2.get_partition_table()
        if not partitions:
            return RepairResult(
                success=False,
                method=RepairMethod.BY_MODEL,
                message="Failed to read partition table"
            )
            
        # Flash firmware (from PAC file or dump)
        firmware_path = kwargs.get("firmware_path")
        if firmware_path:
            return self._flash_firmware_fdl2(fdl2, firmware_path, **kwargs)
            
        return RepairResult(
            success=True,
            method=RepairMethod.BY_MODEL,
            message="FDL2 connection established, ready for flashing",
            details={"partitions": [p['name'] for p in partitions]}
        )
        
    def _flash_firmware_fdl2(self, fdl2: FDL2, firmware_path: str, **kwargs) -> RepairResult:
        """Flash firmware via FDL2"""
        partitions_flashed = []
        errors = []
        
        if firmware_path.endswith('.pac'):
            # Parse PAC file
            pac = PACFile()
            if not pac.open(firmware_path):
                return RepairResult(
                    success=False,
                    method=RepairMethod.BY_MODEL,
                    message="Failed to parse PAC file"
                )
                
            # Flash each partition
            for i, partition in enumerate(pac.partitions):
                if not partition.is_download:
                    continue
                    
                self._report_progress("fdl2_flash", 70 + (i * 20 // len(pac.partitions)), 
                                    f"Flashing {partition.name}")
                
                try:
                    data = pac.read_partition_data(partition)
                    if fdl2.flash_partition(partition.name, data):
                        partitions_flashed.append(partition.name)
                    else:
                        errors.append(f"Failed to flash {partition.name}")
                except Exception as e:
                    errors.append(f"Error flashing {partition.name}: {e}")
                    
            pac.close()
            
        return RepairResult(
            success=len(errors) == 0,
            method=RepairMethod.BY_MODEL,
            message=f"Flashed {len(partitions_flashed)} partitions" + (f", {len(errors)} errors" if errors else ""),
            partitions_flashed=partitions_flashed,
            errors=errors
        )
        
    def _repair_by_dump(self, **kwargs) -> RepairResult:
        """Repair using full firmware dump"""
        self._report_progress("by_dump", 10, "Starting dump-based repair")
        
        dump_path = kwargs.get("dump_path")
        if not dump_path or not os.path.exists(dump_path):
            return RepairResult(
                success=False,
                method=RepairMethod.BY_DUMP,
                message="Dump file not found"
            )
            
        # Implementation: parse dump, extract partitions, flash via FDL2
        return RepairResult(
            success=False,
            method=RepairMethod.BY_DUMP,
            message="Dump-based repair not fully implemented yet"
        )
        
    def _repair_by_pac(self, **kwargs) -> RepairResult:
        """Repair by writing PAC file"""
        self._report_progress("by_pac", 10, "Starting PAC-based repair")
        
        pac_path = kwargs.get("pac_path")
        if not pac_path or not os.path.exists(pac_path):
            return RepairResult(
                success=False,
                method=RepairMethod.BY_PAC,
                message="PAC file not found"
            )
            
        # Try DIAG mode first (some devices support PAC writing in DIAG)
        if self.device.mode == UnisocMode.DIAG:
            return self._write_pac_via_diag(pac_path)
            
        # Otherwise use FDL2
        return self._repair_by_model(firmware_path=pac_path, **kwargs)
        
    def _write_pac_via_diag(self, pac_path: str) -> RepairResult:
        """Write PAC file via DIAG protocol"""
        self._report_progress("pac_diag", 30, "Writing PAC via DIAG")
        
        diag = DIAGProtocol(self.device)
        if not diag.connect():
            return RepairResult(
                success=False,
                method=RepairMethod.BY_PAC,
                message="Failed to connect in DIAG mode"
            )
            
        # Read PAC file
        with open(pac_path, 'rb') as f:
            pac_data = f.read()
            
        success = diag.write_pac(pac_data)
        return RepairResult(
            success=success,
            method=RepairMethod.BY_PAC,
            message="PAC written via DIAG" if success else "Failed to write PAC via DIAG"
        )
        
    def _repair_by_xml(self, **kwargs) -> RepairResult:
        """Repair using XML-based flashing (MTK-style)"""
        self._report_progress("by_xml", 10, "Starting XML-based repair")
        
        return RepairResult(
            success=False,
            method=RepairMethod.BY_XML,
            message="XML-based repair not fully implemented yet"
        )
        
    def _repair_by_tar_rom(self, **kwargs) -> RepairResult:
        """Repair Samsung using TAR_ROM method"""
        self._report_progress("by_tar_rom", 10, "Starting Samsung TAR_ROM repair")
        
        return RepairResult(
            success=False,
            method=RepairMethod.BY_TAR_ROM,
            message="TAR_ROM repair not fully implemented yet"
        )
        
    def read_info(self) -> RepairResult:
        """Read device information"""
        if self.device.mode == UnisocMode.DIAG:
            diag = DIAGProtocol(self.device)
            if diag.connect():
                info = diag.read_info()
                return RepairResult(
                    success=True,
                    method=RepairMethod.AUTO,
                    message="Device info read via DIAG",
                    details={"device_info": info.__dict__ if info else {}}
                )
                
        # Try BROM
        brom = BROMProtocol(self.device)
        if brom.connect():
            return RepairResult(
                success=True,
                method=RepairMethod.AUTO,
                message="Device info read via BROM",
                details={"chip_info": brom.chip_info.__dict__ if brom.chip_info else {}}
            )
            
        return RepairResult(
            success=False,
            method=RepairMethod.AUTO,
            message="Failed to read device info"
        )
        
    def wipe_data(self) -> RepairResult:
        """Wipe user data (factory reset)"""
        if self.device.mode == UnisocMode.DIAG:
            diag = DIAGProtocol(self.device)
            if diag.connect():
                success = diag.wipe_data()
                return RepairResult(
                    success=success,
                    method=RepairMethod.AUTO,
                    message="Data wiped via DIAG" if success else "Failed to wipe data"
                )
                
        return RepairResult(
            success=False,
            method=RepairMethod.AUTO,
            message="Wipe data only supported in DIAG mode"
        )
        
    def remove_anticrack(self) -> RepairResult:
        """Remove AntiCrack protection"""
        if self.device.mode == UnisocMode.DIAG:
            diag = DIAGProtocol(self.device)
            if diag.connect():
                success = diag.remove_anticrack()
                return RepairResult(
                    success=success,
                    method=RepairMethod.AUTO,
                    message="AntiCrack removed via DIAG" if success else "Failed to remove AntiCrack"
                )
                
        return RepairResult(
            success=False,
            method=RepairMethod.AUTO,
            message="Remove AntiCrack only supported in DIAG mode"
        )
        
    def clear_rpmb(self) -> RepairResult:
        """Clear RPMB partition"""
        if self.device.mode == UnisocMode.DIAG:
            diag = DIAGProtocol(self.device)
            if diag.connect():
                success = diag.clear_rpmb()
                return RepairResult(
                    success=success,
                    method=RepairMethod.AUTO,
                    message="RPMB cleared via DIAG" if success else "Failed to clear RPMB"
                )
                
        return RepairResult(
            success=False,
            method=RepairMethod.AUTO,
            message="Clear RPMB only supported in DIAG mode"
        )
        
    def unlock_bootloader(self) -> RepairResult:
        """Unlock bootloader"""
        if self.device.mode == UnisocMode.DIAG:
            diag = DIAGProtocol(self.device)
            if diag.connect():
                success = diag.unlock_bootloader()
                return RepairResult(
                    success=success,
                    method=RepairMethod.AUTO,
                    message="Bootloader unlocked via DIAG" if success else "Failed to unlock bootloader"
                )
                
        return RepairResult(
            success=False,
            method=RepairMethod.AUTO,
            message="Unlock bootloader only supported in DIAG mode"
        )
        
    def relock_bootloader(self) -> RepairResult:
        """Relock bootloader"""
        if self.device.mode == UnisocMode.DIAG:
            diag = DIAGProtocol(self.device)
            if diag.connect():
                success = diag.relock_bootloader()
                return RepairResult(
                    success=success,
                    method=RepairMethod.AUTO,
                    message="Bootloader relocked via DIAG" if success else "Failed to relock bootloader"
                )
                
        return RepairResult(
            success=False,
            method=RepairMethod.AUTO,
            message="Relock bootloader only supported in DIAG mode"
        )
        
    def force_brom(self) -> RepairResult:
        """Force device into BROM mode"""
        if self.device.mode == UnisocMode.DIAG:
            diag = DIAGProtocol(self.device)
            if diag.connect():
                success = diag.force_brom()
                return RepairResult(
                    success=success,
                    method=RepairMethod.AUTO,
                    message="Device forced to BROM via DIAG" if success else "Failed to force BROM"
                )
                
        return RepairResult(
            success=False,
            method=RepairMethod.AUTO,
            message="Force BROM only supported from DIAG mode"
        )
        
    def exit_brom(self) -> RepairResult:
        """Exit BROM mode"""
        if self.device.mode == UnisocMode.DIAG:
            diag = DIAGProtocol(self.device)
            if diag.connect():
                success = diag.exit_brom()
                return RepairResult(
                    success=success,
                    method=RepairMethod.AUTO,
                    message="Exited BROM via DIAG" if success else "Failed to exit BROM"
                )
        elif self.device.mode == UnisocMode.BROM:
            brom = BROMProtocol(self.device)
            if brom.connect():
                success = brom.reboot_to_normal()
                return RepairResult(
                    success=success,
                    method=RepairMethod.AUTO,
                    message="Exited BROM to normal mode" if success else "Failed to exit BROM"
                )
                
        return RepairResult(
            success=False,
            method=RepairMethod.AUTO,
            message="Exit BROM not supported from current mode"
        )


def create_repair_tool(exploit_dir: str = "exploits", firmware_dir: str = "firmware") -> UnisocRepair:
    """Factory function to create repair tool"""
    return UnisocRepair(exploit_dir, firmware_dir)