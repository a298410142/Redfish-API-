"""CLI 進入點（PyInstaller console target）."""

import sys

from redfish_tester.cli import main

if __name__ == "__main__":
    sys.exit(main())
