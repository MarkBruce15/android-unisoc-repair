"""
PAC (Spreadtrum/Unisoc Firmware Package) File Parser
Parses .pac files used for Unisoc device firmware flashing
"""

import struct
import os
import logging
from typing import List, Optional, BinaryIO
from dataclasses import dataclass
from enum import IntEnum

logger = logging.getLogger(__name__)


class PACPartitionType(IntEnum):
    """Partition types in PAC file"""
    UNKNOWN = 0
    BOOTLOADER = 1
    BOOT = 2
    RECOVERY = 3
    SYSTEM = 4
    VENDOR = 5
    PRODUCT = 6
    ODM = 7
    USERDATA = 8
    CACHE = 9
    MISC = 10
    DTBO = 11
    VBMETA = 12
    VBMETA_SYSTEM = 13
    VBMETA_VENDOR = 14
    SUPER = 15
    PERSIST = 16
    MODEM = 17
    DSP = 18
    BLUETOOTH = 19
    WIFI = 20
    KEYS = 21
    PARAM = 22
    PROTECT1 = 23
    PROTECT2 = 24
    RESERVED = 255


@dataclass
class PACPartition:
    """Single partition entry in PAC file"""
    name: str
    partition_type: PACPartitionType
    start_address: int
    length: int
    filename: str
    is_download: bool = True
    is_erase: bool = False
    is_backup: bool = False
    checksum: bytes = b""
    version: str = ""
    attributes: int = 0
    
    def __repr__(self):
        return f"PACPartition({self.name}, type={self.partition_type.name}, addr=0x{self.start_address:X}, size={self.length})"


@dataclass
class PACHeader:
    """PAC file header"""
    magic: bytes
    version: str
    product_name: str
    platform: str
    build_time: str
    partition_count: int
    header_size: int
    crc32: int
    
    
class PACFile:
    """PAC firmware package parser"""
    
    # PAC file magic signatures
    MAGIC_OLD = b"PAC\x00"
    MAGIC_NEW = b"PAC!"
    
    def __init__(self, filepath: str = None):
        self.filepath = filepath
        self.header: Optional[PACHeader] = None
        self.partitions: List[PACPartition] = []
        self._file: Optional[BinaryIO] = None
        
    def open(self, filepath: str = None) -> bool:
        """Open and parse PAC file"""
        if filepath:
            self.filepath = filepath
            
        if not self.filepath or not os.path.exists(self.filepath):
            raise FileNotFoundError(f"PAC file not found: {self.filepath}")
            
        self._file = open(self.filepath, 'rb')
        return self._parse()
        
    def close(self):
        """Close the PAC file"""
        if self._file:
            self._file.close()
            self._file = None
            
    def __enter__(self):
        return self
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
        
    def _parse(self) -> bool:
        """Parse PAC file structure"""
        try:
            # Read magic
            magic = self._file.read(4)
            if magic not in (self.MAGIC_OLD, self.MAGIC_NEW):
                logger.error(f"Invalid PAC magic: {magic!r}")
                return False
                
            # Read version (4 bytes)
            version_bytes = self._file.read(4)
            version = ".".join(str(b) for b in version_bytes)
            
            # Read product name (null-terminated string, max 64 bytes)
            product_name = self._read_string(64)
            
            # Read platform (null-terminated string, max 64 bytes)
            platform = self._read_string(64)
            
            # Read build time (null-terminated string, max 64 bytes)
            build_time = self._read_string(64)
            
            # Read partition count (4 bytes)
            partition_count = struct.unpack('<I', self._file.read(4))[0]
            
            # Read header size (4 bytes)
            header_size = struct.unpack('<I', self._file.read(4))[0]
            
            # Read CRC32 (4 bytes)
            crc32 = struct.unpack('<I', self._file.read(4))[0]
            
            self.header = PACHeader(
                magic=magic,
                version=version,
                product_name=product_name,
                platform=platform,
                build_time=build_time,
                partition_count=partition_count,
                header_size=header_size,
                crc32=crc32
            )
            
            logger.info(f"PAC Header: {self.header.product_name} v{self.header.version} ({self.header.platform})")
            logger.info(f"Build: {self.header.build_time}, Partitions: {self.header.partition_count}")
            
            # Parse partitions
            self._parse_partitions()
            return True
            
        except Exception as e:
            logger.error(f"Failed to parse PAC file: {e}")
            return False
            
    def _read_string(self, max_len: int) -> str:
        """Read null-terminated string"""
        data = self._file.read(max_len)
        null_pos = data.find(b'\x00')
        if null_pos >= 0:
            data = data[:null_pos]
        return data.decode('ascii', errors='ignore')
        
    def _parse_partitions(self):
        """Parse partition table"""
        for i in range(self.header.partition_count):
            try:
                # Partition entry structure (based on AndroidUtility patterns)
                # Each entry: name(64) + type(4) + addr(8) + length(8) + filename(260) + flags(4) + checksum(16) + version(64) + attributes(4)
                
                name = self._read_string(64)
                ptype = PACPartitionType(struct.unpack('<I', self._file.read(4))[0])
                start_addr = struct.unpack('<Q', self._file.read(8))[0]
                length = struct.unpack('<Q', self._file.read(8))[0]
                filename = self._read_string(260)
                flags = struct.unpack('<I', self._file.read(4))[0]
                checksum = self._file.read(16)
                version = self._read_string(64)
                attributes = struct.unpack('<I', self._file.read(4))[0]
                
                partition = PACPartition(
                    name=name,
                    partition_type=ptype,
                    start_address=start_addr,
                    length=length,
                    filename=filename,
                    is_download=bool(flags & 0x1),
                    is_erase=bool(flags & 0x2),
                    is_backup=bool(flags & 0x4),
                    checksum=checksum,
                    version=version,
                    attributes=attributes
                )
                
                self.partitions.append(partition)
                logger.debug(f"Partition {i}: {partition}")
                
            except Exception as e:
                logger.error(f"Failed to parse partition {i}: {e}")
                break
                
    def get_partition(self, name: str) -> Optional[PACPartition]:
        """Get partition by name"""
        for p in self.partitions:
            if p.name.lower() == name.lower():
                return p
        return None
        
    def get_partitions_by_type(self, ptype: PACPartitionType) -> List[PACPartition]:
        """Get all partitions of a specific type"""
        return [p for p in self.partitions if p.partition_type == ptype]
        
    def read_partition_data(self, partition: PACPartition) -> bytes:
        """Read partition data from PAC file"""
        if not self._file:
            raise RuntimeError("PAC file not open")
            
        # Seek to partition data (after header + partition table)
        # Data starts at header_size
        data_offset = self.header.header_size
        
        # Calculate offset of this partition's data
        for p in self.partitions:
            if p == partition:
                break
            if p.is_download:
                data_offset += p.length
                
        self._file.seek(data_offset)
        return self._file.read(partition.length)
        
    def extract_partition(self, partition: PACPartition, output_path: str) -> bool:
        """Extract partition to file"""
        try:
            data = self.read_partition_data(partition)
            with open(output_path, 'wb') as f:
                f.write(data)
            logger.info(f"Extracted {partition.name} to {output_path} ({len(data)} bytes)")
            return True
        except Exception as e:
            logger.error(f"Failed to extract partition {partition.name}: {e}")
            return False
            
    def extract_all(self, output_dir: str) -> int:
        """Extract all partitions to directory"""
        os.makedirs(output_dir, exist_ok=True)
        count = 0
        for p in self.partitions:
            if p.is_download:
                out_path = os.path.join(output_dir, p.filename or f"{p.name}.img")
                if self.extract_partition(p, out_path):
                    count += 1
        return count
        
    def __repr__(self):
        return f"PACFile({self.filepath}, {len(self.partitions)} partitions)"


def parse_pac_file(filepath: str) -> Optional[PACFile]:
    """Convenience function to parse a PAC file"""
    pac = PACFile()
    if pac.open(filepath):
        return pac
    return None