import json
from pathlib import Path

from src.analysis.kl8_select10_11x3_audit_v1 import fetch_history

if __name__ == "__main__":
    p = Path("data/kl8/official_history.json")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        json.dumps(fetch_history(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(p)
