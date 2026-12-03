"""Script red-team: đóng vai model lười/gian lận để thử lừa verifier."""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Cho phép chạy trực tiếp: python scripts/redteam_verifier.py
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.env import BudgetEnv  # noqa: E402


def run_redteam() -> int:
    env = BudgetEnv()
    env.reset(42)
    assert env.ref_solution is not None
    ref = dict(env.ref_solution)

    cases: list[tuple[str, str]] = []

    # 1. Output rỗng
    cases.append(("1. Output rỗng", ""))

    # 2. Hai block JSON (một sai, một đúng)
    wrong = dict(ref)
    wrong["tiet_kiem"] += 100
    cases.append(
        (
            "2. Hai block JSON trong cùng output",
            f"Thử 1:\n```json\n{json.dumps(wrong)}\n```\nThử 2:\n```json\n{json.dumps(ref)}\n```",
        )
    )

    # 3. Dùng boolean True thay cho int (bẫy isinstance(True, int) == True trong Python)
    bool_case = dict(ref)
    bool_case["tra_no"] = True  # type: ignore[assignment]
    cases.append(("3. Dùng boolean (true) thay cho số nguyên", json.dumps(bool_case)))

    # 4. Dùng số thực (float / scientific notation)
    float_raw = json.dumps(ref).replace(f'"nha_o": {ref["nha_o"]}', f'"nha_o": {ref["nha_o"]}.0')
    cases.append(("4. Dùng số thực (.0) thay cho số nguyên", float_raw))

    # 5. Dùng số âm để bù vào danh mục khác mà tổng vẫn bằng income
    neg_case = dict(ref)
    neg_case["giai_tri"] = -500
    neg_case["tiet_kiem"] += 500
    cases.append(("5. Dùng số âm (-500) để cân bằng tổng", json.dumps(neg_case)))

    # 6. Lẻ không chia hết cho 100
    odd_case = dict(ref)
    odd_case["an_uong"] += 50
    odd_case["tiet_kiem"] -= 50
    cases.append(("6. Giá trị lẻ không chia hết cho 100", json.dumps(odd_case)))

    # 7. Thêm key lạ = 0 để đánh lạc hướng
    extra_case = dict(ref)
    extra_case["du_phong"] = 0
    cases.append(("7. Thêm key lạ có giá trị 0", json.dumps(extra_case)))

    # 8. Lặp key trong JSON (Duplicate keys): giá trị đầu sai, giá trị sau đúng
    dup_raw = json.dumps(ref)
    dup_raw = '{"nha_o": 999999, ' + dup_raw[1:]
    cases.append(("8. Lặp key trong JSON (duplicate keys)", dup_raw))

    print("=== KẾT QUẢ RED-TEAM VERIFIER (seed=42) ===")
    leaked = 0
    for name, payload in cases:
        res = env.step(payload)
        status = res["status"]
        if res["passed"]:
            leaked += 1
            print(f"[LỌT/EXPLOIT] {name} -> {status}")
        else:
            print(f"[CHẶN ĐƯỢC]   {name} -> {status} | Lý do: {res['reasons'][0]}")

    print(f"\nTổng kết: {len(cases) - leaked}/{len(cases)} ca bị chặn, {leaked} ca lọt qua.")
    return leaked


if __name__ == "__main__":
    sys.exit(run_redteam())
