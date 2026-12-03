"""Script kiểm chứng lại số liệu dataset từ accepted.jsonl và rejected.jsonl."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.env import BudgetEnv  # noqa: E402


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main() -> int:
    data_dir = ROOT / "data"
    accepted = load_jsonl(data_dir / "accepted.jsonl")
    rejected = load_jsonl(data_dir / "rejected.jsonl")

    env = BudgetEnv()
    recheck_pass = 0
    recheck_fail = 0
    mismatches = 0

    for rec in accepted + rejected:
        env.reset(rec["seed"])
        res = env.step(rec["raw_response"])
        if res["passed"]:
            recheck_pass += 1
        else:
            recheck_fail += 1
        if res["status"] != rec["status"]:
            mismatches += 1

    total = len(accepted) + len(rejected)
    print(f"Tổng số mẫu đọc được: {total}")
    print(f"- accepted.jsonl: {len(accepted)} mẫu")
    print(f"- rejected.jsonl: {len(rejected)} mẫu")
    print(f"Kiểm tra lại bằng verifier: PASS={recheck_pass}, FAIL={recheck_fail}, Lệch nhãn={mismatches}")
    return 0 if mismatches == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
