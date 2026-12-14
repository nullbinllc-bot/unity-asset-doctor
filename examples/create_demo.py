"""Run the bundled synthetic demo generator from a source checkout."""

from pathlib import Path
import runpy

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).resolve().parents[1] / "unity_asset_doctor" / "demo.py"), run_name="__main__")
