import json
from pathlib import Path

from app.main import app

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / ".gen" / "openapi.json"


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(app.openapi(), indent=2) + "\n")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
