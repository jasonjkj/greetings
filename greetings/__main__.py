"""python -m greetings 入口（Windows 下 PYTHONIOENCODING 兜底 UTF-8）。"""

import os
import sys

if os.name == "nt":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

from .engine import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())