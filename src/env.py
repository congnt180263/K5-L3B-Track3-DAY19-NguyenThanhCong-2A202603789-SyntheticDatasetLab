"""Environment cho bài toán Phân bổ chi tiêu cá nhân có ràng buộc (Single-turn)."""

from __future__ import annotations

import random
from typing import Any

from src.verifier import verify_allocation

CATEGORIES: tuple[str, ...] = (
    "nha_o",
    "an_uong",
    "di_lai",
    "tiet_kiem",
    "giai_tri",
    "tra_no",
)

INCOME_OPTIONS: tuple[int, ...] = (
    10000,
    12000,
    15000,
    18000,
    20000,
    24000,
    25000,
    30000,
)


def _round_down_100(value: float) -> int:
    return (int(value) // 100) * 100


def _round_up_100(value: float) -> int:
    return ((int(value) + 99) // 100) * 100


class BudgetEnv:
    """Environment 1 lượt: sinh đề từ seed, nhận output và chấm bằng verifier."""

    def __init__(self) -> None:
        self.current_task: dict[str, Any] | None = None
        self.ref_solution: dict[str, int] | None = None

    def reset(self, seed: int) -> dict[str, Any]:
        """Sinh một task phân bổ ngân sách có lời giải hợp lệ từ seed."""
        rng = random.Random(seed)
        income = rng.choice(INCOME_OPTIONS)

        # Sinh nghiệm tham chiếu hợp lệ trước (đơn vị: nghìn VNĐ, bội số của 100)
        nha_o = _round_down_100(income * rng.uniform(0.20, 0.30))
        nha_o = max(nha_o, 2000)

        has_debt = rng.random() < 0.65
        tra_no = _round_down_100(income * rng.uniform(0.05, 0.15)) if has_debt else 0
        if has_debt and tra_no < 500:
            tra_no = 500

        tiet_kiem_pct = rng.choice((15, 20, 25))
        min_tiet_kiem = _round_up_100(income * tiet_kiem_pct / 100)

        min_an_uong = _round_up_100(income * rng.uniform(0.16, 0.22))
        min_di_lai = _round_up_100(income * rng.uniform(0.05, 0.09))

        # Phần dư còn lại để phân bổ thêm vào các khoản linh hoạt
        used = nha_o + tra_no + min_tiet_kiem + min_an_uong + min_di_lai
        remaining = income - used

        # Nếu lỡ vượt (hiếm), giảm nha_o để đảm bảo luôn >= 0
        if remaining < 0:
            nha_o += remaining
            remaining = 0

        # Chia phần dư (theo từng block 100k) vào an_uong, di_lai, tiet_kiem, giai_tri
        giai_tri = 0
        an_uong = min_an_uong
        di_lai = min_di_lai
        tiet_kiem = min_tiet_kiem

        max_giai_tri_cap = 1000 if has_debt else 2500
        blocks = remaining // 100
        for _ in range(blocks):
            choices = ["an_uong", "di_lai", "tiet_kiem"]
            if giai_tri + 100 <= max_giai_tri_cap and giai_tri + 100 < tiet_kiem:
                choices.append("giai_tri")
            pick = rng.choice(choices)
            if pick == "an_uong":
                an_uong += 100
            elif pick == "di_lai":
                di_lai += 100
            elif pick == "tiet_kiem":
                tiet_kiem += 100
            else:
                giai_tri += 100

        ref = {
            "nha_o": nha_o,
            "an_uong": an_uong,
            "di_lai": di_lai,
            "tiet_kiem": tiet_kiem,
            "giai_tri": giai_tri,
            "tra_no": tra_no,
        }

        # Xây dựng danh sách ràng buộc từ ref để đảm bảo 100% giải được
        constraints: list[dict[str, Any]] = [
            {
                "id": "exact_sum",
                "type": "exact_sum",
                "target": income,
                "desc": f"Tổng cả 6 danh mục phải bằng đúng {income} (nghìn VNĐ).",
            },
            {
                "id": "fixed_nha_o",
                "type": "eq",
                "field": "nha_o",
                "value": nha_o,
                "desc": f"Tiền nhà (nha_o) cố định phải bằng {nha_o}.",
            },
            {
                "id": "min_an_uong",
                "type": "ge",
                "field": "an_uong",
                "value": min_an_uong,
                "desc": f"Ăn uống (an_uong) tối thiểu {min_an_uong}.",
            },
            {
                "id": "min_di_lai",
                "type": "ge",
                "field": "di_lai",
                "value": min_di_lai,
                "desc": f"Đi lại (di_lai) tối thiểu {min_di_lai}.",
            },
            {
                "id": "min_tiet_kiem_pct",
                "type": "ge_pct",
                "field": "tiet_kiem",
                "pct": tiet_kiem_pct,
                "income": income,
                "desc": f"Tiết kiệm (tiet_kiem) phải đạt ít nhất {tiet_kiem_pct}% thu nhập (>= {income * tiet_kiem_pct / 100:.0f}).",
            },
        ]

        if has_debt:
            constraints.append(
                {
                    "id": "min_tra_no",
                    "type": "ge",
                    "field": "tra_no",
                    "value": tra_no,
                    "desc": f"Trả nợ (tra_no) tối thiểu {tra_no}.",
                }
            )
            constraints.append(
                {
                    "id": "debt_giai_tri_cap",
                    "type": "if_gt_then_le",
                    "if_field": "tra_no",
                    "if_gt": 0,
                    "then_field": "giai_tri",
                    "then_le": max_giai_tri_cap,
                    "desc": f"Vì đang có nợ (tra_no > 0), giải trí (giai_tri) không được vượt quá {max_giai_tri_cap}.",
                }
            )
        else:
            constraints.append(
                {
                    "id": "no_debt",
                    "type": "eq",
                    "field": "tra_no",
                    "value": 0,
                    "desc": "Không có khoản nợ nào nên tra_no phải bằng 0.",
                }
            )
            constraints.append(
                {
                    "id": "max_giai_tri",
                    "type": "le",
                    "field": "giai_tri",
                    "value": max_giai_tri_cap,
                    "desc": f"Giải trí (giai_tri) tối đa {max_giai_tri_cap}.",
                }
            )

        if ref["tiet_kiem"] > ref["giai_tri"]:
            constraints.append(
                {
                    "id": "saving_gt_fun",
                    "type": "gt_field",
                    "left": "tiet_kiem",
                    "right": "giai_tri",
                    "desc": "Tiết kiệm (tiet_kiem) phải lớn hơn hẳn giải trí (giai_tri).",
                }
            )

        essential_total = ref["nha_o"] + ref["an_uong"] + ref["di_lai"]
        essential_cap_pct = _round_up_pct(essential_total, income)
        if essential_cap_pct < 100:
            constraints.append(
                {
                    "id": "essential_cap_pct",
                    "type": "sum_le_pct",
                    "fields": ["nha_o", "an_uong", "di_lai"],
                    "pct": essential_cap_pct,
                    "income": income,
                    "desc": (
                        f"Tổng nhóm thiết yếu (nha_o + an_uong + di_lai) không vượt quá "
                        f"{essential_cap_pct}% thu nhập (<= {income * essential_cap_pct / 100:.0f})."
                    ),
                }
            )

        self.current_task = {
            "seed": seed,
            "unit": "nghìn VNĐ",
            "income": income,
            "categories": list(CATEGORIES),
            "constraints": constraints,
        }
        self.ref_solution = ref
        return self.current_task

    def step(self, action: str | dict[str, Any]) -> dict[str, Any]:
        """Nhận output của model (JSON string hoặc dict) và chấm bằng verifier."""
        if self.current_task is None:
            raise RuntimeError("Cần gọi reset(seed) trước khi gọi step().")
        return verify_allocation(self.current_task, action)

    def format_prompt(self, task: dict[str, Any] | None = None) -> str:
        """Tạo prompt rõ ràng để gửi cho model."""
        t = task or self.current_task
        if t is None:
            raise RuntimeError("Chưa có task. Hãy gọi reset(seed) trước.")
        rules_text = "\n".join(f"- {c['desc']}" for c in t["constraints"])
        keys_str = ", ".join(f'"{k}"' for k in t["categories"])
        return (
            f"Hãy lập kế hoạch chi tiêu tháng với tổng thu nhập {t['income']} {t['unit']}.\n"
            f"Bạn phải phân bổ số tiền vào đúng 6 danh mục sau: {keys_str}.\n"
            "Quy tắc bắt buộc:\n"
            "- Mọi giá trị phải là số nguyên không âm (>= 0) và là bội số của 100 (đơn vị: nghìn VNĐ).\n"
            f"{rules_text}\n\n"
            "Chỉ trả về DUY NHẤT một JSON object hợp lệ (không giải thích thêm)."
        )


def _round_up_pct(part: int, total: int) -> int:
    pct = (part * 100 + total - 1) // total
    return ((pct + 4) // 5) * 5
