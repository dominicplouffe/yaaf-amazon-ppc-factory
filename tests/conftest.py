import sys
from pathlib import Path

# The fake Qore account lives beside the tests; the plugin itself is importable
# from src/ (the install's harness puts it on the path, as does `pip install -e .`).
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
