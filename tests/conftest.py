import sys
from pathlib import Path

# Allow imports from backend/ without installing the package
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))
