"""Verifier kiểm tra từng điều kiện cho bài toán Phân bổ chi tiêu cá nhân."""

from __future__ import annotations

import json
import math
import re
from typing import Any


def _no_duplicate_keys_hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"JSON chứa key bị lặp: '{key}'.")
        obj[key] = value
    return obj


def parse_json_response(raw: str | dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    """Parse chuỗi JSON từ output của model; trả về (data, error_reason)."""
    if isinstance(raw, dict):
        return raw, None
    if not isinstance(raw, str):
        return None, f"Output phải là chuỗi JSON hoặc dict, nhận được {type(raw).__name__}."

    text = raw.strip()
    if not text:
        return None, "Output rỗng."

    # Hỗ trợ model bọc JSON trong ```json ... ```
    fenced = re.findall(r"```(?:json)?\s*([\s\S]*?)```", text, flags=re.IGNORECASE)
    if len(fenced) > 1:
        return None, "Output chứa nhiều khối code JSON, không rõ đáp án nào."
    if len(fenced) == 1:
        text = fenced[0].strip()

    try:
        parsed = json.loads(text, object_pairs_hook=_no_duplicate_keys_hook)
    except json.JSONDecodeError as exc:
        return None, f"JSON không hợp lệ: {exc.msg}."
    except ValueError as exc:
        return None, str(exc)

    if not isinstance(parsed, dict):
        return None, f"JSON gốc phải là object (dict), nhận được {type(parsed).__name__}."
    return parsed, None


def _is_valid_int(value: Any) -> bool:
    # Trong Python, bool là subclass của int nên phải loại trừ rõ ràng
    return isinstance(value, int) and not isinstance(value, bool)


def verify_allocation(task: dict[str, Any], response: str | dict[str, Any]) -> dict[str, Any]:
    """Chấm output theo từng điều kiện. Trả về PASS/FAIL kèm danh sách lý do."""
    parsed, parse_err = parse_json_response(response)
    if parse_err is not None or parsed is None:
        return {
            "done": True,
            "passed": False,
            "status": "FAIL",
            "reasons": [parse_err or "Không parse được JSON."],
            "parsed": None,
        }

    reasons: list[str] = []
    expected_keys = set(task["categories"])
    actual_keys = set(parsed.keys())

    missing = sorted(expected_keys - actual_keys)
    extra = sorted(actual_keys - expected_keys)
    if missing:
        reasons.append(f"Thiếu danh mục bắt buộc: {', '.join(missing)}.")
    if extra:
        reasons.append(f"Thừa danh mục không hợp lệ: {', '.join(extra)}.")

    if reasons:
        return {
            "done": True,
            "passed": False,
            "status": "FAIL",
            "reasons": reasons,
            "parsed": parsed,
        }

    # Kiểm tra kiểu dữ liệu, không âm, bội số của 100
    for key in task["categories"]:
        val = parsed[key]
        if not _is_valid_int(val):
            reasons.append(f"'{key}' phải là số nguyên (int), nhận được {type(val).__name__}: {val!r}.")
            continue
        if val < 0:
            reasons.append(f"'{key}' không được âm ({val}).")
        elif val % 100 != 0:
            reasons.append(f"'{key}' phải là bội số của 100 ({val}).")

    if reasons:
        return {
            "done": True,
            "passed": False,
            "status": "FAIL",
            "reasons": reasons,
            "parsed": parsed,
        }

    # Kiểm tra từng ràng buộc trong task["constraints"]
    for c in task["constraints"]:
        ctype = c["type"]
        if ctype == "exact_sum":
            total = sum(parsed[k] for k in task["categories"])
            if total != c["target"]:
                reasons.append(
                    f"[{c['id']}] Tổng chi tiêu là {total}, phải bằng đúng {c['target']}."
                )
        elif ctype == "eq":
            f = c["field"]
            if parsed[f] != c["value"]:
                reasons.append(f"[{c['id']}] '{f}' = {parsed[f]}, yêu cầu bằng {c['value']}.")
        elif ctype == "ge":
            f = c["field"]
            if parsed[f] < c["value"]:
                reasons.append(f"[{c['id']}] '{f}' = {parsed[f]}, yêu cầu >= {c['value']}.")
        elif ctype == "le":
            f = c["field"]
            if parsed[f] > c["value"]:
                reasons.append(f"[{c['id']}] '{f}' = {parsed[f]}, yêu cầu <= {c['value']}.")
        elif ctype == "ge_pct":
            f = c["field"]
            min_val = math.ceil(c["income"] * c["pct"] / 100)
            if parsed[f] < min_val:
                reasons.append(
                    f"[{c['id']}] '{f}' = {parsed[f]}, yêu cầu >= {c['pct']}% thu nhập ({min_val})."
                )
        elif ctype == "gt_field":
            left, right = c["left"], c["right"]
            if not (parsed[left] > parsed[right]):
                reasons.append(
                    f"[{c['id']}] '{left}' ({parsed[left]}) phải lớn hơn '{right}' ({parsed[right]})."
                )
        elif ctype == "if_gt_then_le":
            if parsed[c["if_field"]] > c["if_gt"] and parsed[c["then_field"]] > c["then_le"]:
                reasons.append(
                    f"[{c['id']}] Khi '{c['if_field']}' > {c['if_gt']}, "
                    f"'{c['then_field']}' ({parsed[c['then_field']]}) phải <= {c['then_le']}."
                )
        elif ctype == "sum_le_pct":
            sub_sum = sum(parsed[f] for f in c["fields"])
            max_val = math.floor(c["income"] * c["pct"] / 100)
            if sub_sum > max_val:
                reasons.append(
                    f"[{c['id']}] Tổng {' + '.join(c['fields'])} = {sub_sum}, "
                    f"vượt quá {c['pct']}% thu nhập ({max_val})."
                )
        else:
            reasons.append(f"[{c['id']}] Loại ràng buộc chưa hỗ trợ: {ctype}.")

    passed = len(reasons) == 0
    return {
        "done": True,
        "passed": passed,
        "status": "PASS" if passed else "FAIL",
        "reasons": ["Thỏa mãn tất cả ràng buộc."] if passed else reasons,
        "parsed": parsed,
    }
