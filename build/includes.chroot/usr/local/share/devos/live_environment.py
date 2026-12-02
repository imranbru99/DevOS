#!/usr/bin/env python3
"""Allow the automatic installer chooser only in a verified live root."""
from pathlib import Path
import subprocess
import sys


def is_live(cmdline, root_type):
    return bool({'boot=casper', 'boot=live'}.intersection(cmdline.split())) and root_type.strip().lower() in {
        'overlay', 'aufs', 'tmpfs', 'squashfs'
    }


def current_is_live():
    try:
        cmdline = Path('/proc/cmdline').read_text()
        result = subprocess.run(['findmnt', '-n', '-o', 'FSTYPE', '/'], capture_output=True,
                                text=True, timeout=5, check=False)
        return result.returncode == 0 and is_live(cmdline, result.stdout)
    except (OSError, subprocess.TimeoutExpired):
        return False


if __name__ == '__main__':
    sys.exit(0 if current_is_live() else 1)
