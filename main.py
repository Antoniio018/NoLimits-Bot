import os
import sys

os.environ.setdefault("PTB_TIMEDELTA", "true")

from src.bot import main

if __name__ == "__main__":
    sys.exit(main())
