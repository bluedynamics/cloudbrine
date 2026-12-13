import sys
from pathlib import Path

SITE = Path(__file__).resolve().parents[1]

for directory in (SITE / "sources/_ext", SITE / "scripts"):
    sys.path.insert(0, str(directory))
