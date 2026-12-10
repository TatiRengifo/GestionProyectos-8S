import sys
from pathlib import Path

# Allow `from simulator.xxx import ...` when running pytest from repo root or simulator/
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
