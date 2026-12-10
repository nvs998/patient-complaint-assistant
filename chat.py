"""Start the terminal chat without setting PYTHONPATH:  python chat.py --debug"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from pca.cli import main  # noqa: E402

raise SystemExit(main())
