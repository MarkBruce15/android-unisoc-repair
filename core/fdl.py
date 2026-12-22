"""
FDL (Flash Download Loader) Protocol Implementation
Handles FDL1 and FDL2 communication for Unisoc devices
"""

import struct
import logging
import time
from typing import Optional, List, Dict, Any, Tuple
from dataclasses import dataclass
from enum import IntEnum
from .device import UnisocDevice, UnisocMode

logger = logging.getLogger(__name__)


class FDLCommand(IntEnum):
    """FDL protocol commands"""
    # Basic commands
    CONNECT = 0x01
    DISCONNECT = 0x02
    RESET = 0x03
    
    # Memory operations
    READ_MEMORY = 0x10
    WRITE_MEMORY = 0x11
    ERASE_MEMORY = 0x12
    
    # Partition operations
    READ_PARTITION = 0x20
    WRITE_PARTITION = 0x21
    ERASE_PARTITION = 0x22
    GET_PARTITION_TABLE = 0x23
    
    # Flash operations
    FLASH_BEGIN = 0x30
    FLASH_DATA = 0x31
    FLASH_END = 0x32
    FLASH_ERASE = 0x33
    
    # Security/Authentication
    AUTH_BEGIN = 0x40
    AUTH_DATA = 0x41
    AUTH_END = 0x42
    
    # Device info
    GET_DEVICE_INFO = 0x50
    GET_CHIP_INFO = 0x51
    GET_STORAGE_INFO = 0x52
    
    # Special commands
    EXECUTE_CODE = 0x60
    JUMP_ADDRESS = 0x61
    SET_BOOT_MODE = 0x62


class FDLResponse(IntEnum):
    """FDL response codes"""
    OK = 0x00
    ERROR = 0xFF
    INVALID_CMD = 0xFE
    CRC_ERROR = 0xFD
    AUTH_FAILED = 0xFC
    NOT_SUPPORTED = 0xFB
    DEVICE_BUSY = 0xFA
    INVALID_PARAM = 0xF9
    FLASH_ERROR = 0xF8


@dataclass
class FDLDeviceInfo:
    """Device information from FDL"""
    chip_name: str
    chip_id: int
    cpu_id: int
    flash_type: str
    flash_size: int
    ram_size: int
    fdl_version: str
    boot_mode: int
    secure_boot: bool
    partitions: List[Dict[str, Any]]


class FDLLoader:
    """Base FDL protocol handler"""
    
    def __init__(self, device: UnisocDevice):
        self.device = device
        self.connected = False
        self.device_info: Optional[FDLDeviceInfo] = None
        self._sequence = 0
        
    def _next_sequence(self) -> int:
        self._sequence = (self._sequence + 1) & 0xFFFF
        return self._sequence
        
    def _build_packet(self, cmd: FDLCommand, data: bytes = b"") -> bytes:
        """Build FDL packet"""
        seq = self._next_sequence()
        length = len(data)
        # Packet format: [CMD(1)][SEQ(2)][LEN(4)][DATA][CRC(2)]
        header = struct.pack('<BHI', cmd, seq, length)
        packet = header + data
        crc = self._crc16(packet)
        return packet + struct.pack('<H', crc)
        
    def _parse_response(self, response: bytes) -> Tuple[FDLResponse, int, bytes]:
        """Parse FDL response packet"""
        if len(response) < 8:
            raise ValueError("Response too short")
            
        cmd, seq, length = struct.unpack('<BHI', response[:7])
        data = response[7:7+length]
        crc = struct.unpack('<H', response[7+length:9+length])[0]
        
        # Verify CRC
        calc_crc = self._crc16(response[:7+length])
        if crc != calc_crc:
            logger.warning("CRC mismatch in FDL response")
            return FDLResponse.CRC_ERROR, seq, b""
            
        return FDLResponse(cmd), seq, data
        
    def _crc16(self, data: bytes) -> int:
        """Calculate CRC16 (CCITT)"""
        crc = 0xFFFF
        for byte in data:
            crc ^= byte << 8
            for _ in range(8):
                if crc & 0x8000:
                    crc = (crc << 1) ^ 0x1021
                else:
                    crc = crc << 1
            crc &= 0xFFFF
        return crc
        
    def send_command(self, cmd: FDLCommand, data: bytes = b"", 
                     expect_response: bool = True, timeout: int = 5000) -> Optional[bytes]:
        """Send command and optionally read response"""
        packet = self._build_packet(cmd, data)
        self.device.write(packet, timeout)
        
        if not expect_response:
            return None
            
        # Read response (header first)
        resp_header = self.device.read(7, timeout)
        if len(resp_header) < 7:
            raise RuntimeError("Incomplete response header")
            
        cmd_resp, seq, length = struct.unpack('<BHI', resp_header)
        
        # Read data + CRC
        resp_data = b""
        if length > 0:
            resp_data = self.device.read(length, timeout)
            
        resp_crc_bytes = self.device.read(2, timeout)
        resp_crc = struct.unpack('<H', resp_crc_bytes)[0]
        
        # Verify CRC
        full_resp = resp_header + resp_data
        calc_crc = self._crc16(full_resp)
        if resp_crc != calc_crc:
            logger.error("Response CRC mismatch")
            return None
            
        return resp_data
        
    def connect(self) -> bool:
        """Establish FDL connection"""
        try:
            resp = self.send_command(FDLCommand.CONNECT)
            if resp is not None:
                self.connected = True
                self._read_device_info()
                return True
        except Exception as e:
            logger.error(f"FDL connect failed: {e}")
        return False
        
    def disconnect(self):
        """Close FDL connection"""
        if self.connected:
            try:
                self.send_command(FDLCommand.DISCONNECT, expect_response=False)
            except:
                pass
            self.connected = False
            
    def _read_device_info(self):
        """Read device information"""
        try:
            resp = self.send_command(FDLCommand.GET_DEVICE_INFO)
            if resp:
                self._parse_device_info(resp)
        except Exception as e:
            logger.warning(f"Failed to read device info: {e}")
            
    def _parse_device_info(self, data: bytes):
        """Parse device info response"""
        # Parse based on known format
        pass
        
    def read_memory(self, address: int, size: int) -> Optional[bytes]:
        """Read memory at address"""
        data = struct.pack('<QI', address, size)
        return self.send_command(FDLCommand.READ_MEMORY, data)
        
    def write_memory(self, address: int, data: bytes) -> bool:
        """Write memory at address"""
        cmd_data = struct.pack('<QI', address, len(data)) + data
        resp = self.send_command(FDLCommand.WRITE_MEMORY, cmd_data)
        return resp is not None and len(resp) > 0 and resp[0] == FDLResponse.OK
        
    def erase_memory(self, address: int, size: int) -> bool:
        """Erase memory region"""
        data = struct.pack('<QI', address, size)
        resp = self.send_command(FDLCommand.ERASE_MEMORY, data)
        return resp is not None and len(resp) > 0 and resp[0] == FDLResponse.OK
        
    def get_partition_table(self) -> Optional[List[Dict]]:
        """Get partition table"""
        resp = self.send_command(FDLCommand.GET_PARTITION_TABLE)
        if resp:
            return self._parse_partition_table(resp)
        return None
        
    def _parse_partition_table(self, data: bytes) -> List[Dict]:
        """Parse partition table response"""
        partitions = []
        offset = 0
        while offset + 40 <= len(data):
            name = data[offset:offset+32].split(b'\x00')[0].decode('ascii', errors='ignore')
            start = struct.unpack('<Q', data[offset+32:offset+40])[0]
            size = struct.unpack('<Q', data[offset+40:offset+48])[0]
            ptype = data[offset+48]
            flags = data[offset+49]
            partitions.append({
                'name': name,
                'start': start,
                'size': size,
                'type': ptype,
                'flags': flags
            })
            offset += 50
        return partitions
        
    def write_partition(self, name: str, data: bytes, offset: int = 0) -> bool:
        """Write data to partition"""
        # Implementation depends on specific FDL version
        pass
        
    def read_partition(self, name: str, offset: int = 0, size: int = None) -> Optional[bytes]:
        """Read data from partition"""
        pass


class FDL1(FDLLoader):
    """FDL1 (First stage Flash Download Loader)"""
    
    # FDL1 specific commands
    CMD_DOWNLOAD_PRELOADER = 0x70
    CMD_JUMP_PRELOADER = 0x71
    CMD_GET_CHIP_CONFIG = 0x72
    
    def __init__(self, device: UnisocDevice):
        super().__init__(device)
        self.exploit_data: Optional[bytes] = None
        self.preloader_addr: int = 0
        self.random_addr: int = 0
        self.random_bound: int = 0
        self.key_addr: int = 0
        self.key_value: int = 0
        
    def load_exploit(self, exploit_path: str) -> bool:
        """Load exploit payload for specific chip"""
        try:
            with open(exploit_path, 'rb') as f:
                self.exploit_data = f.read()
            logger.info(f"Loaded exploit: {len(self.exploit_data)} bytes")
            return True
        except Exception as e:
            logger.error(f"Failed to load exploit: {e}")
            return False
            
    def send_exploit(self) -> bool:
        """Send exploit to device"""
        if not self.exploit_data:
            logger.error("No exploit data loaded")
            return False
            
        # Send exploit in chunks
        chunk_size = 0x10000  # 64KB chunks
        for i in range(0, len(self.exploit_data), chunk_size):
            chunk = self.exploit_data[i:i+chunk_size]
            addr = self.random_addr + i
            if not self.write_memory(addr, chunk):
                logger.error(f"Failed to write exploit chunk at 0x{addr:X}")
                return False
                
        logger.info("Exploit sent successfully")
        return True
        
    def execute_exploit(self) -> bool:
        """Execute the loaded exploit"""
        # Jump to exploit entry point
        resp = self.send_command(FDLCommand.EXECUTE_CODE, struct.pack('<Q', self.random_addr))
        return resp is not None and len(resp) > 0 and resp[0] == FDLResponse.OK
        
    def download_preloader(self, preloader_path: str) -> bool:
        """Download preloader to device"""
        try:
            with open(preloader_path, 'rb') as f:
                preloader_data = f.read()
        except Exception as e:
            logger.error(f"Failed to read preloader: {e}")
            return False
            
        # Send preloader download command
        cmd_data = struct.pack('<QI', self.preloader_addr, len(preloader_data))
        resp = self.send_command(self.CMD_DOWNLOAD_PRELOADER, cmd_data + preloader_data)
        return resp is not None and len(resp) > 0 and resp[0] == FDLResponse.OK
        
    def jump_to_preloader(self) -> bool:
        """Jump to preloader"""
        resp = self.send_command(self.CMD_JUMP_PRELOADER, struct.pack('<Q', self.preloader_addr))
        return resp is not None and len(resp) > 0 and resp[0] == FDLResponse.OK


class FDL2(FDLLoader):
    """FDL2 (Second stage Flash Download Loader) - Main flashing interface"""
    
    # FDL2 specific commands
    CMD_FLASH_PARTITION = 0x80
    CMD_ERASE_PARTITION = 0x81
    CMD_READ_PARTITION = 0x82
    CMD_VERIFY_PARTITION = 0x83
    CMD_REPARTITION = 0x84
    CMD_SET_PARTITION_TABLE = 0x85
    
    def __init__(self, device: UnisocDevice):
        super().__init__(device)
        self.partition_table: List[Dict] = []
        
    def flash_partition(self, name: str, data: bytes, verify: bool = True) -> bool:
        """Flash partition with data"""
        # Find partition
        partition = None
        for p in self.partition_table:
            if p['name'].lower() == name.lower():
                partition = p
                break
                
        if not partition:
            logger.error(f"Partition {name} not found")
            return False
            
        # Erase first
        if not self.erase_partition(name):
            return False
            
        # Write data in chunks
        chunk_size = 0x100000  # 1MB chunks
        for i in range(0, len(data), chunk_size):
            chunk = data[i:i+chunk_size]
            offset = partition['start'] + i
            
            cmd_data = struct.pack('<QQI', offset, partition['start'], len(chunk)) + chunk
            resp = self.send_command(self.CMD_FLASH_PARTITION, cmd_data)
            if resp is None or len(resp) == 0 or resp[0] != FDLResponse.OK:
                logger.error(f"Failed to flash chunk at offset 0x{offset:X}")
                return False
                
        # Verify if requested
        if verify:
            return self.verify_partition(name, data)
            
        return True
        
    def erase_partition(self, name: str) -> bool:
        """Erase partition"""
        partition = None
        for p in self.partition_table:
            if p['name'].lower() == name.lower():
                partition = p
                break
                
        if not partition:
            logger.error(f"Partition {name} not found")
            return False
            
        cmd_data = struct.pack('<QQ', partition['start'], partition['size'])
        resp = self.send_command(self.CMD_ERASE_PARTITION, cmd_data)
        return resp is not None and len(resp) > 0 and resp[0] == FDLResponse.OK
        
    def read_partition(self, name: str, size: int = None) -> Optional[bytes]:
        """Read partition data"""
        partition = None
        for p in self.partition_table:
            if p['name'].lower() == name.lower():
                partition = p
                break
                
        if not partition:
            logger.error(f"Partition {name} not found")
            return None
            
        read_size = size or partition['size']
        cmd_data = struct.pack('<QQ', partition['start'], read_size)
        resp = self.send_command(self.CMD_READ_PARTITION, cmd_data)
        return resp
        
    def verify_partition(self, name: str, expected_data: bytes) -> bool:
        """Verify partition contents"""
        actual_data = self.read_partition(name, len(expected_data))
        if actual_data is None:
            return False
        return actual_data == expected_data
        
    def repartition(self, partition_table: List[Dict]) -> bool:
        """Re-partition the device"""
        # Build partition table data
        table_data = b""
        for p in partition_table:
            name = p['name'].encode('ascii')[:31].ljust(32, b'\x00')
            table_data += name
            table_data += struct.pack('<QQBB', p['start'], p['size'], p['type'], p.get('flags', 0))
            
        resp = self.send_command(self.CMD_REPARTITION, table_data)
        if resp is not None and len(resp) > 0 and resp[0] == FDLResponse.OK:
            self.partition_table = partition_table
            return True
        return False


def detect_fdl_version(device: UnisocDevice) -> int:
    """Detect FDL version (1 or 2)"""
    # Try FDL2 command first
    try:
        loader = FDL2(device)
        if loader.connect():
            return 2
    except:
        pass
        
    # Try FDL1
    try:
        loader = FDL1(device)
        if loader.connect():
            return 1
    except:
        pass
        
    return 0