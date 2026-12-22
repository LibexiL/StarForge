"""Entry script for PyInstaller builds and for running from source: python run_starforge.py"""

import sys

from starforge.app import main

if __name__ == "__main__":
    sys.exit(main())
