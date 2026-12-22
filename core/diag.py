"""
DIAG (Diagnostic) Protocol Implementation
Handles communication with Unisoc devices in DIAG mode (QCDM/SPRD DIAG)
"""

import struct
import logging
import time
from typing import Optional, List, Dict, Any, Tuple
from dataclasses import dataclass
from enum import IntEnum
from .device import UnisocDevice, UnisocMode

logger = logging.getLogger(__name__)


class DIAGCommand(IntEnum):
    """DIAG protocol commands (subset for Unisoc/Spreadtrum)"""
    # Basic
    VERSION = 0x00
    EXT_BUILD_ID = 0x01
    
    # NV (Non-Volatile) items
    NV_READ = 0x02
    NV_WRITE = 0x03
    NV_PEEK = 0x04
    NV_POKE = 0x05
    
    # Memory
    MEM_READ = 0x10
    MEM_WRITE = 0x11
    
    # Security
    SPC = 0x20  # Service Programming Code
    UNLOCK = 0x21
    
    # Firmware/Flash
    DOWNLOAD_START = 0x30
    DOWNLOAD_DATA = 0x31
    DOWNLOAD_END = 0x32
    
    # Unisoc/Spreadtrum specific
    SPRD_READ_INFO = 0x40
    SPRD_WIPE_DATA = 0x41
    SPRD_REMOVE_ANTICRACK = 0x42
    SPRD_WRITE_PAC = 0x43
    SPRD_FORCE_BROM = 0x44
    SPRD_EXIT_BROM = 0x45
    
    # RPMB
    RPMB_CLEAR = 0x50
    RPMB_WRITE = 0x51
    RPMB_READ = 0x52
    
    # Bootloader
    BL_UNLOCK = 0x60
    BL_RELOCK = 0x61
    
    # Partition
    PARTITION_READ = 0x70
    PARTITION_WRITE = 0x71
    PARTITION_ERASE = 0x72


class DIAGResponse(IntEnum):
    """DIAG response codes"""
    OK = 0x00
    ERROR = 0xFF
    INVALID_CMD = 0xFE
    PERMISSION_DENIED = 0xFD
    INVALID_PARAM = 0xFC
    NOT_SUPPORTED = 0xFB


@dataclass
class DIAGDeviceInfo:
    """Device information from DIAG"""
    model: str
    imei: str
    imei2: str
    serial: str
    firmware_version: str
    build_date: str
    build_time: str
    hardware_version: str
    platform: str
    chip_name: str


class DIAGProtocol:
    """DIAG protocol handler for Unisoc/Spreadtrum devices"""
    
    def __init__(self, device: UnisocDevice):
        self.device = device
        self.connected = False
        self.authenticated = False
        self.device_info: Optional[DIAGDeviceInfo] = None
        self._sequence = 0
        
    def _next_sequence(self) -> int:
        self._sequence = (self._sequence + 1) & 0xFF
        return self._sequence
        
    def _build_packet(self, cmd: DIAGCommand, data: bytes = b"") -> bytes:
        """Build DIAG packet"""
        seq = self._next_sequence()
        length = len(data)
        # Packet: [CMD][SEQ][LEN_L][LEN_H][DATA][CRC_L][CRC_H]
        header = struct.pack('<BBHH', cmd, seq, length & 0xFF, (length >> 8) & 0xFF)
        packet = header + data
        crc = self._crc16(packet)
        return packet + struct.pack('<H', crc)
        
    def _crc16(self, data: bytes) -> int:
        """Calculate CRC16 for DIAG"""
        crc = 0xFFFF
        for byte in data:
            crc ^= byte
            for _ in range(8):
                if crc & 1:
                    crc = (crc >> 1) ^ 0x8408
                else:
                    crc >>= 1
        return crc
        
    def send_command(self, cmd: DIAGCommand, data: bytes = b"", 
                     timeout: int = 5000) -> Optional[bytes]:
        """Send DIAG command and read response"""
        packet = self._build_packet(cmd, data)
        self.device.write(packet, timeout)
        
        # Read response header
        header = self.device.read(6, timeout)
        if len(header) < 6:
            return None
            
        cmd_resp, seq, length = struct.unpack('<BBH', header[:4])
        length = length | (header[4] << 8) | (header[5] << 16)  # Handle 24-bit length
        
        # Read data
        resp_data = b""
        if length > 0:
            resp_data = self.device.read(length, timeout)
            
        # Read CRC
        crc_bytes = self.device.read(2, timeout)
        if len(crc_bytes) < 2:
            return None
            
        return resp_data
        
    def connect(self) -> bool:
        """Connect to device in DIAG mode"""
        # Send version request to establish connection
        resp = self.send_command(DIAGCommand.VERSION)
        if resp:
            self.connected = True
            self._read_device_info()
            return True
        return False
        
    def _read_device_info(self):
        """Read device information"""
        try:
            # Read extended build ID
            resp = self.send_command(DIAGCommand.EXT_BUILD_ID)
            if resp:
                # Parse build info
                self._parse_build_info(resp)
                
            # Read SPRD-specific info
            resp = self.send_command(DIAGCommand.SPRD_READ_INFO)
            if resp:
                self._parse_sprd_info(resp)
                
        except Exception as e:
            logger.warning(f"Failed to read device info: {e}")
            
    def _parse_build_info(self, data: bytes):
        """Parse build info response"""
        # Parse null-terminated strings
        parts = data.split(b'\x00')
        if len(parts) >= 4:
            self.device_info = DIAGDeviceInfo(
                model=parts[0].decode('ascii', errors='ignore'),
                imei=parts[1].decode('ascii', errors='ignore') if len(parts) > 1 else "",
                imei2=parts[2].decode('ascii', errors='ignore') if len(parts) > 2 else "",
                serial=parts[3].decode('ascii', errors='ignore') if len(parts) > 3 else "",
                firmware_version="",
                build_date="",
                build_time="",
                hardware_version="",
                platform="",
                chip_name=""
            )
            
    def _parse_sprd_info(self, data: bytes):
        """Parse Spreadtrum-specific info"""
        if not self.device_info:
            return
            
        try:
            # Parse SPRD info format
            parts = data.split(b'\x00')
            if len(parts) >= 6:
                self.device_info.firmware_version = parts[0].decode('ascii', errors='ignore')
                self.device_info.build_date = parts[1].decode('ascii', errors='ignore')
                self.device_info.build_time = parts[2].decode('ascii', errors='ignore')
                self.device_info.hardware_version = parts[3].decode('ascii', errors='ignore')
                self.device_info.platform = parts[4].decode('ascii', errors='ignore')
                self.device_info.chip_name = parts[5].decode('ascii', errors='ignore')
        except:
            pass
            
    def authenticate(self, spc: bytes = b"000000") -> bool:
        """Authenticate with SPC (Service Programming Code)"""
        resp = self.send_command(DIAGCommand.SPC, spc)
        if resp and len(resp) > 0 and resp[0] == DIAGResponse.OK:
            self.authenticated = True
            return True
        return False
        
    def unlock(self, unlock_code: bytes) -> bool:
        """Unlock device (bootloader/FRP)"""
        resp = self.send_command(DIAGCommand.UNLOCK, unlock_code)
        return resp is not None and len(resp) > 0 and resp[0] == DIAGResponse.OK
        
    def read_info(self) -> Optional[DIAGDeviceInfo]:
        """Read device info via SPRD DIAG command"""
        resp = self.send_command(DIAGCommand.SPRD_READ_INFO)
        if resp:
            self._parse_sprd_info(resp)
        return self.device_info
        
    def wipe_data(self) -> bool:
        """Wipe user data (factory reset) via DIAG"""
        resp = self.send_command(DIAGCommand.SPRD_WIPE_DATA)
        return resp is not None and len(resp) > 0 and resp[0] == DIAGResponse.OK
        
    def remove_anticrack(self) -> bool:
        """Remove AntiCrack protection (UBOOT level)"""
        resp = self.send_command(DIAGCommand.SPRD_REMOVE_ANTICRACK)
        return resp is not None and len(resp) > 0 and resp[0] == DIAGResponse.OK
        
    def write_pac(self, pac_data: bytes) -> bool:
        """Write PAC file via DIAG"""
        # Send in chunks
        chunk_size = 0x10000  # 64KB
        for i in range(0, len(pac_data), chunk_size):
            chunk = pac_data[i:i+chunk_size]
            is_last = (i + chunk_size) >= len(pac_data)
            
            cmd = DIAGCommand.SPRD_WRITE_PAC
            chunk_data = struct.pack('<IIB', i, len(chunk), 1 if is_last else 0) + chunk
            
            resp = self.send_command(cmd, chunk_data)
            if resp is None or len(resp) == 0 or resp[0] != DIAGResponse.OK:
                logger.error(f"Failed to write PAC chunk at offset {i}")
                return False
                
        return True
        
    def force_brom(self) -> bool:
        """Force device into BROM mode"""
        resp = self.send_command(DIAGCommand.SPRD_FORCE_BROM)
        return resp is not None and len(resp) > 0 and resp[0] == DIAGResponse.OK
        
    def exit_brom(self) -> bool:
        """Exit BROM mode"""
        resp = self.send_command(DIAGCommand.SPRD_EXIT_BROM)
        return resp is not None and len(resp) > 0 and resp[0] == DIAGResponse.OK
        
    def clear_rpmb(self) -> bool:
        """Clear RPMB partition"""
        resp = self.send_command(DIAGCommand.RPMB_CLEAR)
        return resp is not None and len(resp) > 0 and resp[0] == DIAGResponse.OK
        
    def unlock_bootloader(self) -> bool:
        """Unlock bootloader"""
        resp = self.send_command(DIAGCommand.BL_UNLOCK)
        return resp is not None and len(resp) > 0 and resp[0] == DIAGResponse.OK
        
    def relock_bootloader(self) -> bool:
        """Relock bootloader"""
        resp = self.send_command(DIAGCommand.BL_RELOCK)
        return resp is not None and len(resp) > 0 and resp[0] == DIAGResponse.OK
        
    def read_partition(self, name: str, offset: int = 0, size: int = 0) -> Optional[bytes]:
        """Read partition via DIAG"""
        name_bytes = name.encode('ascii')[:31].ljust(32, b'\x00')
        cmd_data = name_bytes + struct.pack('<QQ', offset, size)
        resp = self.send_command(DIAGCommand.PARTITION_READ, cmd_data)
        return resp
        
    def write_partition(self, name: str, data: bytes, offset: int = 0) -> bool:
        """Write partition via DIAG"""
        name_bytes = name.encode('ascii')[:31].ljust(32, b'\x00')
        chunk_size = 0x10000
        for i in range(0, len(data), chunk_size):
            chunk = data[i:i+chunk_size]
            cmd_data = name_bytes + struct.pack('<QQI', offset + i, len(data), len(chunk)) + chunk
            resp = self.send_command(DIAGCommand.PARTITION_WRITE, cmd_data)
            if resp is None or len(resp) == 0 or resp[0] != DIAGResponse.OK:
                return False
        return True
        
    def erase_partition(self, name: str) -> bool:
        """Erase partition via DIAG"""
        name_bytes = name.encode('ascii')[:31].ljust(32, b'\x00')
        resp = self.send_command(DIAGCommand.PARTITION_ERASE, name_bytes)
        return resp is not None and len(resp) > 0 and resp[0] == DIAGResponse.OK
        
    def close(self):
        """Close DIAG connection"""
        self.connected = False
        self.authenticated = False