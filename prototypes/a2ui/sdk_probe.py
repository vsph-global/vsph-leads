"""Candidate official SDK schema check. No provider or network at execution time."""
import json
from pathlib import Path
import subprocess
from a2ui.processor.catalog_config import CatalogConfig
from a2ui.utils.renderer_state import validate_payload

ROOT = Path(__file__).resolve().parent

def main():
    catalog = CatalogConfig.from_path(str(ROOT / "catalog.json")).transformed_catalog
    for scenario in ("plan", "compare"):
        script = f"import {{wire}} from './gate.mjs'; console.log(JSON.stringify(wire('{scenario}','fixture-1')));"
        result = subprocess.run(
            ["node", "--input-type=module", "-e", script],
            cwd=ROOT, check=True, capture_output=True, text=True,
        )
        message = json.loads(result.stdout)
        validate_payload([catalog], [message])
        print(f"PASS: SDK schema and topology: {scenario}")

if __name__ == "__main__":
    main()
