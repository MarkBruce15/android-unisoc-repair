"""
BROM (Boot ROM) Protocol Implementation
Handles communication with Unisoc devices in Boot ROM mode
"""

import struct
import logging
import time
from typing import Optional, List, Dict, Any, Tuple
from dataclasses import dataclass
from enum import IntEnum
from .device import UnisocDevice, UnisocMode

logger = logging.getLogger(__name__)


class BROMCommand(IntEnum):
    """BROM protocol commands"""
    # Connection
    CONNECT = 0x01
    DISCONNECT = 0x02
    RESET = 0x03
    
    # Authentication/Bypass
    AUTH_START = 0x10
    AUTH_DATA = 0x11
    AUTH_FINISH = 0x12
    BYPASS_AUTH = 0x13
    
    # Memory
    READ_REG = 0x20
    WRITE_REG = 0x21
    READ_MEM = 0x22
    WRITE_MEM = 0x23
    
    # Download Agent (DA)
    SEND_DA = 0x30
    START_DA = 0x31
    DA_STATUS = 0x32
    
    # Boot mode control
    SET_BOOT_MODE = 0x40
    GET_BOOT_MODE = 0x41
    REBOOT_BROM = 0x42
    REBOOT_FDL = 0x43
    REBOOT_NORMAL = 0x44
    
    # Chip info
    GET_CHIP_ID = 0x50
    GET_CHIP_VERSION = 0x51
    GET_EFUSE = 0x52
    
    # Storage
    INIT_STORAGE = 0x60
    READ_STORAGE = 0x61
    WRITE_STORAGE = 0x62
    ERASE_STORAGE = 0x63
    
    # SPL/Preloader
    LOAD_SPL = 0x70
    START_SPL = 0x71


class BROMResponse(IntEnum):
    """BROM response codes"""
    OK = 0x00
    ACK = 0x01
    NAK = 0x02
    ERROR = 0xFF
    INVALID_CMD = 0xFE
    AUTH_FAILED = 0xFD
    CRC_ERROR = 0xFC
    TIMEOUT = 0xFB


@dataclass
class BROMChipInfo:
    """Chip information from BROM"""
    chip_name: str
    chip_id: int
    chip_version: int
    cpu_type: str
    cpu_count: int
    ram_size: int
    rom_size: int
    storage_type: str  # eMMC, UFS, NAND
    storage_size: int
    secure_boot: bool
    debug_enabled: bool
    efuse_data: bytes


class BROMProtocol:
    """BROM protocol handler for Unisoc devices"""
    
    # BROM packet constants
    SYNC_BYTE = 0x7E
    ESCAPE_BYTE = 0x7D
    XOR_MASK = 0x20
    
    def __init__(self, device: UnisocDevice):
        self.device = device
        self.connected = False
        self.chip_info: Optional[BROMChipInfo] = None
        self.da_loaded = False
        self.da_address = 0
        self.da_size = 0
        
    def _escape_data(self, data: bytes) -> bytes:
        """Escape data for BROM protocol (SLIP-like encoding)"""
        result = bytearray()
        for byte in data:
            if byte == self.SYNC_BYTE or byte == self.ESCAPE_BYTE:
                result.append(self.ESCAPE_BYTE)
                result.append(byte ^ self.XOR_MASK)
            else:
                result.append(byte)
        return bytes(result)
        
    def _unescape_data(self, data: bytes) -> bytes:
        """Unescape data from BROM protocol"""
        result = bytearray()
        i = 0
        while i < len(data):
            if data[i] == self.ESCAPE_BYTE and i + 1 < len(data):
                result.append(data[i + 1] ^ self.XOR_MASK)
                i += 2
            else:
                result.append(data[i])
                i += 1
        return bytes(result)
        
    def _build_packet(self, cmd: BROMCommand, data: bytes = b"") -> bytes:
        """Build BROM packet with framing"""
        # Packet: [SYNC][LEN_L][LEN_H][CMD][DATA][CRC_L][CRC_H][SYNC]
        length = len(data) + 1  # +1 for command byte
        header = bytes([self.SYNC_BYTE, length & 0xFF, (length >> 8) & 0xFF, cmd])
        packet = header + data
        crc = self._crc16(packet[1:])  # CRC from length byte onwards
        packet += bytes([crc & 0xFF, (crc >> 8) & 0xFF, self.SYNC_BYTE])
        return self._escape_data(packet)
        
    def _parse_response(self, response: bytes) -> Tuple[BROMResponse, bytes]:
        """Parse BROM response"""
        unescaped = self._unescape_data(response)
        if len(unescaped) < 6:
            raise ValueError("Response too short")
            
        if unescaped[0] != self.SYNC_BYTE or unescaped[-1] != self.SYNC_BYTE:
            raise ValueError("Invalid packet framing")
            
        length = unescaped[1] | (unescaped[2] << 8)
        cmd = BROMResponse(unescaped[3])
        data = unescaped[4:4+length-1]
        crc = unescaped[4+length-1] | (unescaped[4+length] << 8)
        
        # Verify CRC
        calc_crc = self._crc16(unescaped[1:4+length-1])
        if crc != calc_crc:
            logger.warning("BROM response CRC mismatch")
            return BROMResponse.CRC_ERROR, b""
            
        return cmd, data
        
    def _crc16(self, data: bytes) -> int:
        """Calculate CRC16 for BROM"""
        crc = 0xFFFF
        for byte in data:
            crc ^= byte
            for _ in range(8):
                if crc & 1:
                    crc = (crc >> 1) ^ 0x8408
                else:
                    crc >>= 1
        return crc
        
    def send_command(self, cmd: BROMCommand, data: bytes = b"", 
                     timeout: int = 5000) -> Optional[bytes]:
        """Send command and read response"""
        packet = self._build_packet(cmd, data)
        self.device.write(packet, timeout)
        
        # Read response (wait for SYNC byte)
        response = bytearray()
        start_time = time.time()
        while time.time() - start_time < timeout / 1000:
            try:
                chunk = self.device.read(1024, 100)
                if chunk:
                    response.extend(chunk)
                    if self.SYNC_BYTE in chunk:
                        break
            except:
                pass
                
        if not response:
            return None
            
        try:
            resp_cmd, resp_data = self._parse_response(bytes(response))
            if resp_cmd != BROMResponse.OK and resp_cmd != BROMResponse.ACK:
                logger.error(f"BROM command failed: {resp_cmd.name}")
                return None
            return resp_data
        except Exception as e:
            logger.error(f"Failed to parse BROM response: {e}")
            return None
            
    def connect(self) -> bool:
        """Connect to device in BROM mode"""
        # Send sync pattern to establish connection
        sync_pattern = bytes([self.SYNC_BYTE] * 10)
        self.device.write(sync_pattern)
        time.sleep(0.1)
        
        # Try connect command
        resp = self.send_command(BROMCommand.CONNECT)
        if resp is not None:
            self.connected = True
            self._read_chip_info()
            return True
        return False
        
    def _read_chip_info(self):
        """Read chip identification information"""
        try:
            # Get chip ID
            resp = self.send_command(BROMCommand.GET_CHIP_ID)
            if resp and len(resp) >= 4:
                chip_id = struct.unpack('<I', resp[:4])[0]
                
            # Get chip version
            resp = self.send_command(BROMCommand.GET_CHIP_VERSION)
            if resp and len(resp) >= 4:
                chip_version = struct.unpack('<I', resp[:4])[0]
                
            # Get EFUSE data
            resp = self.send_command(BROMCommand.GET_EFUSE)
            efuse = resp if resp else b""
            
            # Identify chip
            chip_name = self._identify_chip(chip_id, chip_version)
            
            self.chip_info = BROMChipInfo(
                chip_name=chip_name,
                chip_id=chip_id,
                chip_version=chip_version,
                cpu_type="ARM Cortex-A53/A55",
                cpu_count=4,
                ram_size=0,  # Will be filled by DA
                rom_size=0,
                storage_type="eMMC",
                storage_size=0,
                secure_boot=True,
                debug_enabled=False,
                efuse_data=efuse
            )
            
            logger.info(f"Connected to {chip_name} (ID: 0x{chip_id:08X}, Ver: 0x{chip_version:08X})")
            
        except Exception as e:
            logger.error(f"Failed to read chip info: {e}")
            
    def _identify_chip(self, chip_id: int, version: int) -> str:
        """Identify chip from ID"""
        chip_map = {
            0x9863: "SC9863A",
            0x9832: "SC9832E",
            0x7731: "SC7731E",
            0x6060: "Tiger T606",
            0x6100: "Tiger T610",
            0x6120: "Tiger T612",
            0x6160: "Tiger T616",
            0x7600: "Tiger T760",
            0x8200: "Tiger T820",
            0x9230: "UMS9230",
            0x9620: "UMS9620",
        }
        return chip_map.get(chip_id & 0xFFFF, f"Unknown (0x{chip_id:08X})")
        
    def bypass_auth(self) -> bool:
        """Bypass authentication (for locked devices)"""
        # Send bypass auth command with exploit data if needed
        resp = self.send_command(BROMCommand.BYPASS_AUTH)
        return resp is not None
        
    def send_download_agent(self, da_path: str, load_address: int = 0x00200000) -> bool:
        """Send Download Agent (DA) to device"""
        try:
            with open(da_path, 'rb') as f:
                da_data = f.read()
        except Exception as e:
            logger.error(f"Failed to read DA: {e}")
            return False
            
        # Send DA in chunks
        chunk_size = 0x1000  # 4KB chunks
        for i in range(0, len(da_data), chunk_size):
            chunk = da_data[i:i+chunk_size]
            addr = load_address + i
            
            # Write memory command
            cmd_data = struct.pack('<II', addr, len(chunk)) + chunk
            resp = self.send_command(BROMCommand.WRITE_MEM, cmd_data)
            if resp is None:
                logger.error(f"Failed to write DA chunk at 0x{addr:X}")
                return False
                
        self.da_address = load_address
        self.da_size = len(da_data)
        logger.info(f"DA sent: {len(da_data)} bytes at 0x{load_address:X}")
        
        # Start DA
        resp = self.send_command(BROMCommand.START_DA, struct.pack('<I', load_address))
        if resp is not None:
            self.da_loaded = True
            return True
        return False
        
    def load_spl(self, spl_path: str, load_address: int = 0x00100000) -> bool:
        """Load SPL (Secondary Program Loader) - used by Samsung devices like A032F"""
        try:
            with open(spl_path, 'rb') as f:
                spl_data = f.read()
        except Exception as e:
            logger.error(f"Failed to read SPL: {e}")
            return False
            
        # Samsung A032F uses specific SPL loaders (a032f_bit2_fdl1-sign.bin, etc.)
        # Send SPL in chunks
        chunk_size = 0x1000
        for i in range(0, len(spl_data), chunk_size):
            chunk = spl_data[i:i+chunk_size]
            addr = load_address + i
            
            cmd_data = struct.pack('<II', addr, len(chunk)) + chunk
            resp = self.send_command(BROMCommand.WRITE_MEM, cmd_data)
            if resp is None:
                logger.error(f"Failed to write SPL chunk at 0x{addr:X}")
                return False
                
        # Start SPL
        resp = self.send_command(BROMCommand.LOAD_SPL, struct.pack('<II', load_address, len(spl_data)))
        if resp is not None:
            logger.info(f"SPL loaded: {len(spl_data)} bytes at 0x{load_address:X}")
            return True
        return False
        
    def reboot_to_fdl(self) -> bool:
        """Reboot device to FDL mode"""
        resp = self.send_command(BROMCommand.REBOOT_FDL)
        return resp is not None
        
    def reboot_to_normal(self) -> bool:
        """Reboot device to normal mode"""
        resp = self.send_command(BROMCommand.REBOOT_NORMAL)
        return resp is not None
        
    def read_memory(self, address: int, size: int) -> Optional[bytes]:
        """Read memory from device"""
        cmd_data = struct.pack('<II', address, size)
        return self.send_command(BROMCommand.READ_MEM, cmd_data)
        
    def write_memory(self, address: int, data: bytes) -> bool:
        """Write memory to device"""
        cmd_data = struct.pack('<II', address, len(data)) + data
        resp = self.send_command(BROMCommand.WRITE_MEM, cmd_data)
        return resp is not None
        
    def close(self):
        """Close connection"""
        if self.connected:
            try:
                self.send_command(BROMCommand.DISCONNECT, expect_response=False)
            except:
                pass
            self.connected = False


# Samsung-specific SPL loaders mapping
SAMSUNG_SPL_LOADERS = {
    "SM-A032F": {
        "bit2": "a032f_bit2_fdl1-sign.bin",
        "lk_fdl2": "a032f_bit2_lk-fdl2-sign.bin",
        "uboot_spl": "a032f_bit9_u-boot-spl-16k-sign.bin",
    },
    "SM-A035F": {
        "bit2": "a035f_bit2_fdl1-sign.bin",
        "lk_fdl2": "a035f_bit2_lk-fdl2-sign.bin",
        "uboot_spl": "a035f_bit9_u-boot-spl-16k-sign.bin",
    },
    "SM-A037F": {
        "bit2": "a037f_bit2_fdl1-sign.bin",
        "lk_fdl2": "a037f_bit2_lk-fdl2-sign.bin",
    },
    "SM-G532F": {
        "bit2": "g532f_bit2_fdl1-sign.bin",
        "lk_fdl2": "g532f_bit2_lk-fdl2-sign.bin",
    },
    "SM-T509": {
        "bit2": "t509_bit2_fdl1-sign.bin",
        "lk_fdl2": "t509_bit2_lk-fdl2-sign.bin",
    },
}


def get_samsung_spl_loader(model: str, loader_type: str) -> Optional[str]:
    """Get SPL loader filename for Samsung model"""
    if model in SAMSUNG_SPL_LOADERS:
        return SAMSUNG_SPL_LOADERS[model].get(loader_type)
    return None