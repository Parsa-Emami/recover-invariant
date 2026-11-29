"""Compatibility entry point for local R13 archive smoke; never publishes."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from release_artifacts import main

if __name__ == "__main__":
    main()
