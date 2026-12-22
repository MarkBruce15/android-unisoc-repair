"""
Unisoc Device Communication Core
Handles USB communication with Unisoc devices in various modes (BROM, FDL, DIAG, etc.)
"""

import usb.core
import usb.util
import struct
import time
import logging
from enum import Enum
from typing import Optional, List, Tuple, Dict, Any
from dataclasses import dataclass

logger = logging.getLogger(__name__)


class UnisocMode(Enum):
    """Unisoc device operation modes"""
    UNKNOWN = 0
    BROM = 1          # Boot ROM mode (initial mode)
    FDL1 = 2          # Flash Download Loader 1 (first stage)
    FDL2 = 3          # Flash Download Loader 2 (second stage)
    PRELOADER = 4     # Preloader mode
    DIAG = 5          # Diagnostic mode
    FASTBOOT = 6      # Fastboot mode
    EDL = 7           # Emergency Download mode (Qualcomm-style)
    MTP = 8           # Media Transfer Protocol mode
    UBOOT = 9         # U-Boot mode


@dataclass
class USBDeviceInfo:
    """USB device identification info"""
    vid: int
    pid: int
    manufacturer: str = ""
    product: str = ""
    serial: str = ""
    interface_class: int = 0
    interface_subclass: int = 0
    interface_protocol: int = 0


# Known Unisoc USB VID/PID combinations
UNISOC_USB_IDS = {
    # BROM mode
    (0x1782, 0x4D00): UnisocMode.BROM,      # Spreadtrum/Unisoc BROM
    (0x1782, 0x4D01): UnisocMode.BROM,
    (0x0525, 0xA4A7): UnisocMode.BROM,      # Generic BROM
    
    # FDL mode
    (0x1782, 0x4D02): UnisocMode.FDL1,
    (0x1782, 0x4D03): UnisocMode.FDL2,
    
    # DIAG mode
    (0x0525, 0xA4A5): UnisocMode.DIAG,      # SPRD U2S Diag
    (0x1782, 0x4D04): UnisocMode.DIAG,
    (0x22D9, 0x0006): UnisocMode.DIAG,      # Vivo/Unisoc DIAG
    
    # Fastboot/EDL
    (0x18D1, 0xD00D): UnisocMode.FASTBOOT,  # Google Fastboot
    (0x0525, 0xA4A8): UnisocMode.EDL,
    
    # MTP
    (0x22D9, 0x0006): UnisocMode.MTP,
}

# Samsung specific
SAMSUNG_UNISOC_USB_IDS = {
    (0x04E8, 0x685D): UnisocMode.BROM,      # Samsung Unisoc BROM
    (0x04E8, 0x6860): UnisocMode.DIAG,      # Samsung Unisoc DIAG
}


class UnisocDevice:
    """Main class for communicating with Unisoc devices"""
    
    def __init__(self, vid: int = None, pid: int = None, device: usb.core.Device = None):
        self.device: Optional[usb.core.Device] = device
        self.vid = vid
        self.pid = pid
        self.mode: UnisocMode = UnisocMode.UNKNOWN
        self.info: Optional[USBDeviceInfo] = None
        self._ep_in: Optional[int] = None
        self._ep_out: Optional[int] = None
        self._interface: Optional[int] = None
        self._config: Optional[int] = None
        self.timeout = 5000  # ms
        
    def find_device(self, vid: int = None, pid: int = None, mode: UnisocMode = None) -> bool:
        """Find and connect to a Unisoc device"""
        search_vid = vid or self.vid
        search_pid = pid or self.pid
        
        if search_vid and search_pid:
            self.device = usb.core.find(idVendor=search_vid, idProduct=search_pid)
        elif mode:
            # Search by mode
            for (v, p), m in {**UNISOC_USB_IDS, **SAMSUNG_UNISOC_USB_IDS}.items():
                if m == mode:
                    self.device = usb.core.find(idVendor=v, idProduct=p)
                    if self.device:
                        search_vid, search_pid = v, p
                        break
        else:
            # Search all known Unisoc VID/PIDs
            for (v, p) in {**UNISOC_USB_IDS, **SAMSUNG_UNISOC_USB_IDS}.keys():
                self.device = usb.core.find(idVendor=v, idProduct=p)
                if self.device:
                    search_vid, search_pid = v, p
                    break
                    
        if not self.device:
            logger.warning("No Unisoc device found")
            return False
            
        self.vid = search_vid
        self.pid = search_pid
        self._detect_mode()
        self._setup_endpoints()
        return True
    
    def _detect_mode(self):
        """Detect the current mode of the device"""
        key = (self.vid, self.pid)
        self.mode = UNISOC_USB_IDS.get(key, SAMSUNG_UNISOC_USB_IDS.get(key, UnisocMode.UNKNOWN))
        logger.info(f"Detected device mode: {self.mode.name} (VID: {self.vid:04X}, PID: {self.pid:04X})")
        
    def _setup_endpoints(self):
        """Find and configure USB endpoints"""
        if not self.device:
            return
            
        try:
            # Get active configuration
            self.device.set_configuration()
            self._config = self.device.get_active_configuration().bConfigurationValue
            
            # Find suitable interface (usually interface 0)
            cfg = self.device.get_active_configuration()
            for intf in cfg:
                self._interface = intf.bInterfaceNumber
                usb.util.claim_interface(self.device, self._interface)
                
                # Find IN and OUT endpoints
                for ep in intf:
                    if usb.util.endpoint_direction(ep.bEndpointAddress) == usb.util.ENDPOINT_IN:
                        self._ep_in = ep.bEndpointAddress
                    elif usb.util.endpoint_direction(ep.bEndpointAddress) == usb.util.ENDPOINT_OUT:
                        self._ep_out = ep.bEndpointAddress
                        
                if self._ep_in and self._ep_out:
                    break
                    
            logger.info(f"Endpoints configured: IN=0x{self._ep_in:02X}, OUT=0x{self._ep_out:02X}, Interface={self._interface}")
            
        except usb.core.USBError as e:
            logger.error(f"Failed to setup endpoints: {e}")
            raise
            
    def write(self, data: bytes, timeout: int = None) -> int:
        """Write data to device"""
        if not self.device or not self._ep_out:
            raise RuntimeError("Device not connected or endpoints not configured")
        timeout = timeout or self.timeout
        return self.device.write(self._ep_out, data, timeout)
        
    def read(self, size: int, timeout: int = None) -> bytes:
        """Read data from device"""
        if not self.device or not self._ep_in:
            raise RuntimeError("Device not connected or endpoints not configured")
        timeout = timeout or self.timeout
        return bytes(self.device.read(self._ep_in, size, timeout))
        
    def control_transfer(self, bmRequestType: int, bRequest: int, wValue: int, wIndex: int, 
                         data_or_wLength: bytes = None, timeout: int = None) -> bytes:
        """Send USB control transfer"""
        if not self.device:
            raise RuntimeError("Device not connected")
        timeout = timeout or self.timeout
        if data_or_wLength is None:
            return self.device.ctrl_transfer(bmRequestType, bRequest, wValue, wIndex, 0, timeout)
        elif isinstance(data_or_wLength, int):
            return self.device.ctrl_transfer(bmRequestType, bRequest, wValue, wIndex, data_or_wLength, timeout)
        else:
            return self.device.ctrl_transfer(bmRequestType, bRequest, wValue, wIndex, data_or_wLength, timeout)
            
    def reset(self):
        """Reset the USB device"""
        if self.device:
            try:
                self.device.reset()
            except usb.core.USBError:
                pass
                
    def close(self):
        """Close device connection"""
        if self.device and self._interface is not None:
            try:
                usb.util.release_interface(self.device, self._interface)
            except usb.core.USBError:
                pass
            self.device = None
            
    def __enter__(self):
        return self
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
        
    @property
    def is_connected(self) -> bool:
        return self.device is not None
        
    def get_device_info(self) -> USBDeviceInfo:
        """Get detailed device information"""
        if not self.device:
            return USBDeviceInfo(vid=self.vid or 0, pid=self.pid or 0)
            
        try:
            manufacturer = usb.util.get_string(self.device, self.device.iManufacturer) if self.device.iManufacturer else ""
            product = usb.util.get_string(self.device, self.device.iProduct) if self.device.iProduct else ""
            serial = usb.util.get_string(self.device, self.device.iSerialNumber) if self.device.iSerialNumber else ""
        except:
            manufacturer = product = serial = ""
            
        return USBDeviceInfo(
            vid=self.vid,
            pid=self.pid,
            manufacturer=manufacturer,
            product=product,
            serial=serial,
            interface_class=self._interface or 0,
        )


def list_unisoc_devices() -> List[Tuple[int, int, UnisocMode, str]]:
    """List all connected Unisoc devices"""
    devices = []
    for (vid, pid), mode in {**UNISOC_USB_IDS, **SAMSUNG_UNISOC_USB_IDS}.items():
        dev = usb.core.find(idVendor=vid, idProduct=pid)
        if dev:
            try:
                manufacturer = usb.util.get_string(dev, dev.iManufacturer) if dev.iManufacturer else ""
                product = usb.util.get_string(dev, dev.iProduct) if dev.iProduct else ""
                desc = f"{manufacturer} {product}".strip()
            except:
                desc = "Unknown Unisoc Device"
            devices.append((vid, pid, mode, desc))
    return devices