"""Run the full Phase 3 pipeline in order.

Steps:
    1. clean_data.py        - clean the original dataset
    2. generate_synthetic.py - build agents, routes, attempts and GPS traces
    3. validate_data.py     - run structural and geospatial checks
    4. upload_to_minio.py   - store raw and processed data in MinIO

Stop at the first failing step.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEPS = [
    ("Clean original dataset", "clean_data.py"),
    ("Generate synthetic layer", "generate_synthetic.py"),
    ("Validate datasets", "validate_data.py"),
    ("Upload to MinIO", "upload_to_minio.py"),
]


def main() -> int:
    for index, (label, script) in enumerate(STEPS, start=1):
        print(f"\n=== Phase 3 step {index}/{len(STEPS)}: {label} ===")
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / script)], cwd=ROOT
        )
        if result.returncode != 0:
            print(f"Step failed: {label} ({script})")
            return result.returncode
    print("\nPhase 3 pipeline completed successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
