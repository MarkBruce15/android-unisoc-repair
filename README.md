# Unisoc Repair Toolkit

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![PyPI](https://img.shields.io/pypi/v/unisoc-repair.svg)](https://pypi.org/project/unisoc-repair/)

A Python toolkit for repairing dead Unisoc/Spreadtrum Android devices. Reverse engineered from AndroidUtility.exe's Unisoc tab functionality.

## Features

### Repair Methods
- **By Model** - Uses pre-defined SPL/exploit loaders for specific device models (Samsung, Motorola, etc.)
- **By DUMP** - Repairs using a full firmware dump
- **By PAC** - Writes PAC firmware packages
- **By XML** - XML-based flashing (MTK-style)
- **By TAR_ROM** - Samsung TAR-based repair

### Supported Protocols
- **BROM** (Boot ROM) - Initial communication mode
- **FDL1/FDL2** (Flash Download Loader) - Main flashing interface
- **DIAG** (Diagnostic) - SPRD/Unisoc diagnostic commands
- **Fastboot/EDL** - Standard Android modes

### Supported Operations
- ✅ Dead Boot Repair (multiple methods)
- ✅ Read Device Information
- ✅ Wipe Data / Factory Reset
- ✅ Remove AntiCrack Protection
- ✅ Clear RPMB Partition
- ✅ Unlock/Relock Bootloader
- ✅ Force/Exit BROM Mode
- ✅ PAC File Parse/Extract/Flash
- ✅ Partition Read/Write/Erase

### Supported Devices

| Manufacturer | Models | Chip |
|-------------|--------|------|
| **Samsung** | A032F, A035F, A037F, A042F, A226B, A326U, G532F, T509, A245F | T606, T616, SC9832E |
| **Motorola** | G04, G04s, G14, E14, G35 5G | T760 (UMS9230) |
| **HMD/Nokia** | T760 devices | T760 (UMS9230) |
| **Realme** | C71 | T760 (UMS9230) |
| **ZTE** | T760, T820 | T760/T820 |
| **Generic** | SC7731E, SC9832E, SC9863A, T606, T610, T612, T616, T760, T820 | Various |

## Installation

```bash
# From PyPI (when published)
pip install unisoc-repair

# From source
git clone https://github.com/roxxy/unisoc-repair
cd unisoc-repair
pip install -e .

# With development dependencies
pip install -e .[dev]
```

## Requirements

- Python 3.8+
- libusb (system dependency)
  - Windows: [Zadig](https://zadig.akeo.ie/) to install WinUSB driver
  - Linux: `sudo apt-get install libusb-1.0-0`
  - macOS: `brew install libusb`

## Quick Start

```bash
# List connected Unisoc devices
unisoc-repair list-devices

# List supported models
unisoc-repair list-models --manufacturer samsung

# Auto-repair (detects best method)
unisoc-repair repair --method auto

# Repair Samsung A032F by model (uses SPL loaders)
unisoc-repair repair --method by_model --vid 0x04E8 --pid 0x685D --bit-version bit2

# Repair by PAC file
unisoc-repair repair --method by_pac --pac firmware.pac

# Read device info
unisoc-repair info

# Wipe data (factory reset)
unisoc-repair wipe --confirm

# Remove AntiCrack
unisoc-repair anticrack

# Clear RPMB
unisoc-repair rpmb --confirm

# Unlock bootloader
unisoc-repair bootloader unlock --confirm

# Force BROM mode
unisoc-repair brom force

# PAC file info
unisoc-repair pac info firmware.pac

# Extract PAC file
unisoc-repair pac extract firmware.pac -o output_dir
```

## Usage as Library

```python
from unisoc_repair import UnisocRepair, RepairMethod
from unisoc_repair.core.device import UnisocMode

# Create repair tool
tool = UnisocRepair(exploit_dir="exploits", firmware_dir="firmware")

# Find device
tool.find_device(vid=0x04E8, pid=0x685D)  # Samsung A032F in BROM

# Repair
result = tool.repair(RepairMethod.BY_MODEL, bit_version="bit2", firmware_path="firmware.pac")

if result.success:
    print(f"Repaired! Flashed {len(result.partitions_flashed)} partitions")
else:
    print(f"Failed: {result.message}")

# DIAG operations
result = tool.read_info()
result = tool.wipe_data()
result = tool.remove_anticrack()
result = tool.clear_rpmb()
result = tool.unlock_bootloader()
result = tool.force_brom()
result = tool.exit_brom()
```

## Exploit Binaries

The toolkit requires exploit binaries for specific chips. Place them in the `exploits/` directory:

```
exploits/
├── ums9620_2h10.exploit/
│   ├── fdl_a.bin
│   ├── fdl_b.bin
│   ├── fdl_patch.bin
│   ├── preloader.bin
│   └── da_x.bin
├── ums9230_v1.exploit/
│   ├── fdl1.bin
│   ├── fdl2.bin
│   └── spl.bin
├── sprd_v4/
│   └── ...
└── sprd_v5/
    └── ...
```

Samsung SPL loaders (for BY_MODEL repair):
```
exploits/
├── a032f_bit2_fdl1-sign.bin
├── a032f_bit2_lk-fdl2-sign.bin
├── a032f_bit9_u-boot-spl-16k-sign.bin
├── a035f_bit2_fdl1-sign.bin
├── a035f_bit2_lk-fdl2-sign.bin
├── g532f_bit2_fdl1-sign.bin
├── t509_bit2_fdl1-sign.bin
└── ...
```

## Architecture

```
unisoc_repair/
├── core/
│   ├── device.py      # USB communication, mode detection
│   ├── pac.py         # PAC file parser
│   ├── fdl.py         # FDL1/FDL2 protocol
│   ├── brom.py        # BROM protocol + Samsung SPL
│   ├── diag.py        # DIAG protocol
│   └── exploits.py    # Exploit configurations
├── repair/
│   ├── orchestrator.py # Main repair logic
│   └── methods.py     # Individual repair methods
├── models/
│   └── database.py    # Device model database
├── cli.py             # Command-line interface
└── exploits/          # Exploit binaries (gitignored)
```

## Contributing

Contributions are welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests: `pytest`
5. Submit a pull request

### Adding New Device Support

1. Add device to `models/database.py`
2. Add exploit config to `core/exploits.py` if new chip
3. Add SPL loaders to `exploits/` directory
4. Test and submit PR

## Disclaimer

**This tool is for educational and repair purposes only.**

- Use at your own risk
- May void device warranty
- Can permanently brick devices if used incorrectly
- Always backup important data before use
- Only use on devices you own or have permission to repair

The authors are not responsible for any damage caused by using this tool.

## License

MIT License - see [LICENSE](LICENSE) for details.

## Acknowledgments

- Reverse engineered from **AndroidUtility.exe** (Unisoc tab)
- Thanks to the Android modding community
- Based on publicly documented SPRD/Unisoc protocols

## Links

- [GitHub Repository](https://github.com/roxxy/unisoc-repair)
- [Issues](https://github.com/roxxy/unisoc-repair/issues)
- [Wiki/Documentation](https://github.com/roxxy/unisoc-repair/wiki)
- [Discord/Community](https://discord.gg/unisoc-repair)

---

*Star ⭐ this repo if you find it useful!*