from __future__ import annotations

import sys
from pathlib import Path

def main():
    if "--smoke-test" in sys.argv:
        from vozlocal.smoke import run
        return run()
    from vozlocal.ui import launch
    return launch()

if __name__ == "__main__":
    sys.exit(main())
