#!/usr/bin/env python3
"""Entry point. All logic lives in src/emailscheduler/."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from emailscheduler.daemon import main  # noqa: E402

if __name__ == "__main__":
    main()
