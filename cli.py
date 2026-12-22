#!/usr/bin/env python3
"""
Unisoc Repair Tool - Command Line Interface
Main entry point for the Unisoc dead boot repair toolkit
"""

import sys
import os
import argparse
import logging
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from unisoc_repair import UnisocRepair, RepairMethod, UnisocMode
from unisoc_repair.models import list_all_models, get_model_by_name, Manufacturer, ChipFamily
from unisoc_repair.core.device import list_unisoc_devices

__version__ = "1.0.0"


class CLIProgressCallback:
    """CLI progress callback implementation"""
    def __init__(self, verbose: bool = False):
        self.verbose = verbose
        self.last_stage = ""
        
    def on_progress(self, stage: str, percent: float, message: str):
        if stage != self.last_stage:
            print(f"\n[{stage}]")
            self.last_stage = stage
        bar_len = 40
        filled = int(bar_len * percent / 100)
        bar = "█" * filled + "░" * (bar_len - filled)
        print(f"\r  [{bar}] {percent:.1f}% - {message}", end="", flush=True)
        if percent >= 100:
            print()
            
    def on_log(self, level: str, message: str):
        if self.verbose or level in ("warning", "error"):
            print(f"  [{level.upper()}] {message}")


def setup_logging(verbose: bool = False):
    """Setup logging configuration"""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%H:%M:%S'
    )
    # Reduce noise from usb library
    logging.getLogger('usb').setLevel(logging.WARNING)


def list_devices_cmd(args):
    """List connected Unisoc devices"""
    print("Scanning for Unisoc devices...\n")
    devices = list_unisoc_devices()
    
    if not devices:
        print("No Unisoc devices found.")
        return 0
        
    print(f"{'VID':>6} {'PID':>6} {'MODE':<12} {'MODEL':<20} {'CHIP':<15} DESCRIPTION")
    print("-" * 90)
    
    for vid, pid, mode, desc in devices:
        from unisoc_repair.models import get_model_by_vid_pid
        model = get_model_by_vid_pid(vid, pid)
        model_name = model.name if model else "Unknown"
        chip_name = model.chip_family.name if model else "Unknown"
        print(f"0x{vid:04X} 0x{pid:04X} {mode.name:<12} {model_name:<20} {chip_name:<15} {desc}")
    
    return 0


def list_models_cmd(args):
    """List all supported device models"""
    models = list_all_models()
    
    if args.manufacturer:
        try:
            mfr = Manufacturer[args.manufacturer.upper()]
            models = [m for m in models if m.manufacturer == mfr]
        except KeyError:
            print(f"Unknown manufacturer: {args.manufacturer}")
            print(f"Available: {[m.value for m in Manufacturer]}")
            return 1
            
    if args.chip:
        try:
            chip = ChipFamily[args.chip.upper()]
            models = [m for m in models if m.chip_family == chip]
        except KeyError:
            print(f"Unknown chip family: {args.chip}")
            print(f"Available: {[c.value for c in ChipFamily]}")
            return 1
    
    print(f"{'MODEL':<20} {'MANUFACTURER':<15} {'CHIP':<15} {'BROM VID:PID':<20} NOTES")
    print("-" * 100)
    
    for model in models:
        brom_ids = model.vid_pid_brom[:1] if model.vid_pid_brom else [(0, 0)]
        vid, pid = brom_ids[0]
        print(f"{model.name:<20} {model.manufacturer.value:<15} {model.chip_name:<15} 0x{vid:04X}:0x{pid:04X}      {model.firmware_notes[:50]}")
    
    print(f"\nTotal: {len(models)} models")
    return 0


def repair_cmd(args):
    """Main repair command"""
    # Create repair tool
    exploit_dir = args.exploit_dir or os.path.join(os.path.dirname(__file__), "exploits")
    firmware_dir = args.firmware_dir or os.path.join(os.path.dirname(__file__), "firmware")
    
    tool = UnisocRepair(exploit_dir=exploit_dir, firmware_dir=firmware_dir)
    tool.set_progress_callback(CLIProgressCallback(args.verbose))
    
    # Find device
    vid = int(args.vid, 0) if args.vid else None
    pid = int(args.pid, 0) if args.pid else None
    mode = UnisocMode[args.mode.upper()] if args.mode else None
    
    print(f"Searching for device..." + (f" VID={vid:04X} PID={pid:04X}" if vid and pid else "") + (f" mode={mode.name}" if mode else ""))
    
    if not tool.find_device(vid, pid, mode):
        print("Device not found!")
        return 1
        
    print(f"Found: {tool.model.name if tool.model else 'Unknown'} ({tool.device.mode.name})")
    
    # Parse repair method
    method = RepairMethod[args.method.upper()] if args.method else RepairMethod.AUTO
    
    # Prepare kwargs
    kwargs = {}
    if args.firmware:
        kwargs['firmware_path'] = args.firmware
    if args.dump:
        kwargs['dump_path'] = args.dump
    if args.pac:
        kwargs['pac_path'] = args.pac
    if args.bit_version:
        kwargs['bit_version'] = args.bit_version
        
    # Run repair
    result = tool.repair(method, **kwargs)
    
    # Print result
    print(f"\n{'='*50}")
    print(f"Repair {'SUCCESS' if result.success else 'FAILED'}")
    print(f"Method: {result.method.value}")
    print(f"Message: {result.message}")
    print(f"Duration: {result.duration_seconds:.1f}s")
    
    if result.partitions_flashed:
        print(f"Partitions flashed: {', '.join(result.partitions_flashed)}")
    if result.errors:
        print(f"Errors: {', '.join(result.errors)}")
        
    return 0 if result.success else 1


def info_cmd(args):
    """Read device information"""
    tool = UnisocRepair()
    tool.set_progress_callback(CLIProgressCallback(args.verbose))
    
    vid = int(args.vid, 0) if args.vid else None
    pid = int(args.pid, 0) if args.pid else None
    
    if not tool.find_device(vid, pid):
        print("Device not found!")
        return 1
        
    result = tool.read_info()
    print(f"Success: {result.success}")
    print(f"Message: {result.message}")
    if result.details:
        for k, v in result.details.items():
            print(f"  {k}: {v}")
    return 0 if result.success else 1


def wipe_cmd(args):
    """Wipe user data"""
    tool = UnisocRepair()
    tool.set_progress_callback(CLIProgressCallback(args.verbose))
    
    vid = int(args.vid, 0) if args.vid else None
    pid = int(args.pid, 0) if args.pid else None
    
    if not tool.find_device(vid, pid):
        print("Device not found!")
        return 1
        
    if not args.confirm:
        print("WARNING: This will erase ALL user data!")
        confirm = input("Type 'yes' to confirm: ")
        if confirm != 'yes':
            print("Cancelled.")
            return 0
            
    result = tool.wipe_data()
    print(f"Success: {result.success}")
    print(f"Message: {result.message}")
    return 0 if result.success else 1


def anticrack_cmd(args):
    """Remove AntiCrack protection"""
    tool = UnisocRepair()
    tool.set_progress_callback(CLIProgressCallback(args.verbose))
    
    vid = int(args.vid, 0) if args.vid else None
    pid = int(args.pid, 0) if args.pid else None
    
    if not tool.find_device(vid, pid):
        print("Device not found!")
        return 1
        
    result = tool.remove_anticrack()
    print(f"Success: {result.success}")
    print(f"Message: {result.message}")
    return 0 if result.success else 1


def rpmb_cmd(args):
    """Clear RPMB partition"""
    tool = UnisocRepair()
    tool.set_progress_callback(CLIProgressCallback(args.verbose))
    
    vid = int(args.vid, 0) if args.vid else None
    pid = int(args.pid, 0) if args.pid else None
    
    if not tool.find_device(vid, pid):
        print("Device not found!")
        return 1
        
    if not args.confirm:
        print("WARNING: This will clear RPMB partition!")
        confirm = input("Type 'yes' to confirm: ")
        if confirm != 'yes':
            print("Cancelled.")
            return 0
            
    result = tool.clear_rpmb()
    print(f"Success: {result.success}")
    print(f"Message: {result.message}")
    return 0 if result.success else 1


def bootloader_cmd(args):
    """Unlock/Relock bootloader"""
    tool = UnisocRepair()
    tool.set_progress_callback(CLIProgressCallback(args.verbose))
    
    vid = int(args.vid, 0) if args.vid else None
    pid = int(args.pid, 0) if args.pid else None
    
    if not tool.find_device(vid, pid):
        print("Device not found!")
        return 1
        
    if args.action == 'unlock':
        if not args.confirm:
            print("WARNING: This will unlock the bootloader!")
            confirm = input("Type 'yes' to confirm: ")
            if confirm != 'yes':
                print("Cancelled.")
                return 0
        result = tool.unlock_bootloader()
    elif args.action == 'relock':
        if not args.confirm:
            print("WARNING: This will relock the bootloader!")
            confirm = input("Type 'yes' to confirm: ")
            if confirm != 'yes':
                print("Cancelled.")
                return 0
        result = tool.relock_bootloader()
    else:
        print("Unknown action. Use 'unlock' or 'relock'")
        return 1
        
    print(f"Success: {result.success}")
    print(f"Message: {result.message}")
    return 0 if result.success else 1


def brom_cmd(args):
    """Force/Exit BROM mode"""
    tool = UnisocRepair()
    tool.set_progress_callback(CLIProgressCallback(args.verbose))
    
    vid = int(args.vid, 0) if args.vid else None
    pid = int(args.pid, 0) if args.pid else None
    
    if not tool.find_device(vid, pid):
        print("Device not found!")
        return 1
        
    if args.action == 'force':
        result = tool.force_brom()
    elif args.action == 'exit':
        result = tool.exit_brom()
    else:
        print("Unknown action. Use 'force' or 'exit'")
        return 1
        
    print(f"Success: {result.success}")
    print(f"Message: {result.message}")
    return 0 if result.success else 1


def pac_cmd(args):
    """PAC file operations"""
    from unisoc_repair.core.pac import parse_pac_file
    
    if args.action == 'info':
        pac = parse_pac_file(args.file)
        if not pac:
            print("Failed to parse PAC file")
            return 1
            
        print(f"PAC File: {args.file}")
        print(f"Product: {pac.header.product_name}")
        print(f"Platform: {pac.header.platform}")
        print(f"Version: {pac.header.version}")
        print(f"Build Time: {pac.header.build_time}")
        print(f"Partitions: {len(pac.partitions)}")
        print()
        print(f"{'NAME':<20} {'TYPE':<15} {'ADDRESS':<12} {'SIZE':<12} {'FILENAME':<30} FLAGS")
        print("-" * 100)
        
        for p in pac.partitions:
            flags = []
            if p.is_download: flags.append("DL")
            if p.is_erase: flags.append("ERASE")
            if p.is_backup: flags.append("BKUP")
            print(f"{p.name:<20} {p.partition_type.name:<15} 0x{p.start_address:08X} {p.length:<12} {p.filename:<30} {','.join(flags)}")
            
        return 0
        
    elif args.action == 'extract':
        pac = parse_pac_file(args.file)
        if not pac:
            print("Failed to parse PAC file")
            return 1
            
        output_dir = args.output or os.path.splitext(args.file)[0] + "_extracted"
        count = pac.extract_all(output_dir)
        print(f"Extracted {count} partitions to {output_dir}")
        return 0
        
    else:
        print("Unknown PAC action. Use 'info' or 'extract'")
        return 1


def main():
    """Main CLI entry point"""
    parser = argparse.ArgumentParser(
        description=f"Unisoc Repair Tool v{__version__} - Dead boot repair for Unisoc/Spreadtrum devices",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # List connected devices
  python -m unisoc_repair list-devices
  
  # List supported models
  python -m unisoc_repair list-models --manufacturer samsung
  
  # Auto-repair (detects best method)
  python -m unisoc_repair repair --method auto
  
  # Repair Samsung A032F by model (uses SPL loaders)
  python -m unisoc_repair repair --method by_model --vid 0x04E8 --pid 0x685D --bit-version bit2
  
  # Repair by PAC file
  python -m unisoc_repair repair --method by_pac --pac firmware.pac
  
  # Read device info
  python -m unisoc_repair info
  
  # Wipe data (factory reset)
  python -m unisoc_repair wipe --confirm
  
  # Remove AntiCrack
  python -m unisoc_repair anticrack
  
  # Clear RPMB
  python -m unisoc_repair rpmb --confirm
  
  # Unlock bootloader
  python -m unisoc_repair bootloader unlock --confirm
  
  # Force BROM mode
  python -m unisoc_repair brom force
  
  # PAC file info
  python -m unisoc_repair pac info firmware.pac
  
  # Extract PAC file
  python -m unisoc_repair pac extract firmware.pac -o output_dir
        """
    )
    
    parser.add_argument('-v', '--verbose', action='store_true', help='Verbose output')
    parser.add_argument('--exploit-dir', help='Directory containing exploit binaries')
    parser.add_argument('--firmware-dir', help='Directory containing firmware files')
    
    subparsers = parser.add_subparsers(dest='command', help='Commands')
    
    # list-devices
    subparsers.add_parser('list-devices', help='List connected Unisoc devices')
    
    # list-models
    list_models_parser = subparsers.add_parser('list-models', help='List supported device models')
    list_models_parser.add_argument('--manufacturer', help='Filter by manufacturer')
    list_models_parser.add_argument('--chip', help='Filter by chip family')
    
    # repair
    repair_parser = subparsers.add_parser('repair', help='Repair dead boot device')
    repair_parser.add_argument('--method', choices=[m.value for m in RepairMethod], default='auto', help='Repair method')
    repair_parser.add_argument('--vid', help='Vendor ID (hex)')
    repair_parser.add_argument('--pid', help='Product ID (hex)')
    repair_parser.add_argument('--mode', choices=[m.name.lower() for m in UnisocMode], help='Force device mode')
    repair_parser.add_argument('--firmware', help='Firmware file path')
    repair_parser.add_argument('--dump', help='Dump file path')
    repair_parser.add_argument('--pac', help='PAC file path')
    repair_parser.add_argument('--bit-version', help='Samsung bit version (bit2, bit9, etc.)')
    
    # info
    info_parser = subparsers.add_parser('info', help='Read device information')
    info_parser.add_argument('--vid', help='Vendor ID (hex)')
    info_parser.add_argument('--pid', help='Product ID (hex)')
    
    # wipe
    wipe_parser = subparsers.add_parser('wipe', help='Wipe user data (factory reset)')
    wipe_parser.add_argument('--vid', help='Vendor ID (hex)')
    wipe_parser.add_argument('--pid', help='Product ID (hex)')
    wipe_parser.add_argument('--confirm', action='store_true', help='Confirm without prompt')
    
    # anticrack
    anticrack_parser = subparsers.add_parser('anticrack', help='Remove AntiCrack protection')
    anticrack_parser.add_argument('--vid', help='Vendor ID (hex)')
    anticrack_parser.add_argument('--pid', help='Product ID (hex)')
    
    # rpmb
    rpmb_parser = subparsers.add_parser('rpmb', help='Clear RPMB partition')
    rpmb_parser.add_argument('--vid', help='Vendor ID (hex)')
    rpmb_parser.add_argument('--pid', help='Product ID (hex)')
    rpmb_parser.add_argument('--confirm', action='store_true', help='Confirm without prompt')
    
    # bootloader
    bl_parser = subparsers.add_parser('bootloader', help='Unlock/Relock bootloader')
    bl_parser.add_argument('action', choices=['unlock', 'relock'], help='Action to perform')
    bl_parser.add_argument('--vid', help='Vendor ID (hex)')
    bl_parser.add_argument('--pid', help='Product ID (hex)')
    bl_parser.add_argument('--confirm', action='store_true', help='Confirm without prompt')
    
    # brom
    brom_parser = subparsers.add_parser('brom', help='Force/Exit BROM mode')
    brom_parser.add_argument('action', choices=['force', 'exit'], help='Action to perform')
    brom_parser.add_argument('--vid', help='Vendor ID (hex)')
    brom_parser.add_argument('--pid', help='Product ID (hex)')
    
    # pac
    pac_parser = subparsers.add_parser('pac', help='PAC file operations')
    pac_parser.add_argument('action', choices=['info', 'extract'], help='Action to perform')
    pac_parser.add_argument('file', help='PAC file path')
    pac_parser.add_argument('-o', '--output', help='Output directory for extract')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 1
        
    setup_logging(args.verbose)
    
    # Command dispatch
    commands = {
        'list-devices': list_devices_cmd,
        'list-models': list_models_cmd,
        'repair': repair_cmd,
        'info': info_cmd,
        'wipe': wipe_cmd,
        'anticrack': anticrack_cmd,
        'rpmb': rpmb_cmd,
        'bootloader': bootloader_cmd,
        'brom': brom_cmd,
        'pac': pac_cmd,
    }
    
    cmd_func = commands.get(args.command)
    if cmd_func:
        try:
            return cmd_func(args)
        except KeyboardInterrupt:
            print("\nInterrupted by user")
            return 130
        except Exception as e:
            if args.verbose:
                import traceback
                traceback.print_exc()
            else:
                print(f"Error: {e}")
            return 1
    else:
        print(f"Unknown command: {args.command}")
        return 1


if __name__ == '__main__':
    sys.exit(main())