"""Script sinh, chấm và lọc dataset qua Gemini API (hoặc OpenAI-compatible API)."""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.env import BudgetEnv  # noqa: E402


def call_chat_completion(
    *,
    base_url: str,
    api_key: str,
    model: str,
    prompt: str,
    temperature: float,
    max_retries: int = 3,
) -> str:
    """Gọi endpoint /chat/completions bằng thư viện chuẩn urllib (không cần cài package ngoài)."""
    url = f"{base_url.rstrip('/')}/chat/completions"
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": "Bạn là trợ lý lập kế hoạch tài chính. Chỉ trả về duy nhất 1 JSON object hợp lệ.",
            },
            {"role": "user", "content": prompt},
        ],
        "temperature": temperature,
        "max_tokens": 512,
    }
    data = json.dumps(payload).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
        "User-Agent": "Lab19-SyntheticDatasetLab/1.0",
    }

    for attempt in range(max_retries):
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                return body["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")
            if exc.code == 429 and attempt < max_retries - 1:
                wait_s = 2 ** (attempt + 1)
                print(f"  [429 Rate Limit] Đợi {wait_s}s rồi thử lại...", file=sys.stderr)
                time.sleep(wait_s)
                continue
            raise RuntimeError(f"HTTP {exc.code}: {err_body}") from exc
        except urllib.error.URLError as exc:
            if attempt < max_retries - 1:
                time.sleep(2)
                continue
            raise RuntimeError(f"Lỗi kết nối API: {exc.reason}") from exc

    raise RuntimeError("Vượt quá số lần thử lại API.")


def dry_run_response(env: BudgetEnv, rng: random.Random) -> str:
    """Sinh phản hồi giả lập để kiểm tra pipeline khi chưa gắn API key."""
    assert env.ref_solution is not None
    sol = dict(env.ref_solution)
    roll = rng.random()
    if roll < 0.45:
        return json.dumps(sol)
    if roll < 0.75:
        sol["tiet_kiem"] += 100  # Cố ý làm lệch tổng
        return json.dumps(sol)
    sol["giai_tri"] += 5000  # Cố ý vi phạm trần giải trí & tổng
    return json.dumps(sol)


def main() -> int:
    parser = argparse.ArgumentParser(description="Sinh và lọc dataset chi tiêu cá nhân.")
    parser.add_argument("--seeds-start", type=int, default=0, help="Seed bắt đầu (mặc định: 0).")
    parser.add_argument("--num-tasks", type=int, default=20, help="Số task N (mặc định: 20).")
    parser.add_argument("--k", type=int, default=3, help="Số lượt chạy mỗi task (mặc định: 3).")
    parser.add_argument(
        "--model",
        type=str,
        default="gemini-2.5-flash",
        help="Tên model trên Gemini (mặc định: gemini-2.5-flash).",
    )
    parser.add_argument(
        "--base-url",
        type=str,
        default="https://generativelanguage.googleapis.com/v1beta/openai",
        help="Base URL của API tương thích OpenAI (mặc định: Gemini OpenAI-compatible).",
    )
    parser.add_argument(
        "--api-key-env",
        type=str,
        default="GEMINI_API_KEY",
        help="Tên biến môi trường chứa API key (mặc định: GEMINI_API_KEY).",
    )
    parser.add_argument("--temperature", type=float, default=0.7, help="Temperature (mặc định: 0.7).")
    parser.add_argument("--delay", type=float, default=1.0, help="Nghỉ giữa các request (giây).")
    parser.add_argument("--out-dir", type=str, default="data", help="Thư mục lưu dataset.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Chạy thử pipeline không gọi API thật (dùng dữ liệu giả lập).",
    )
    args = parser.parse_args()

    api_key = os.environ.get(args.api_key_env, "").strip()
    if not args.dry_run and not api_key:
        print(
            f"Lỗi: Chưa thiết lập biến môi trường {args.api_key_env}.\n"
            f"Trên PowerShell, chạy: $env:{args.api_key_env}='gsk_...'\n"
            "Hoặc thêm --dry-run để test pipeline trước.",
            file=sys.stderr,
        )
        return 1

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    accepted_path = out_dir / "accepted.jsonl"
    rejected_path = out_dir / "rejected.jsonl"
    summary_path = out_dir / "summary.json"

    env = BudgetEnv()
    mock_rng = random.Random(2026)

    accepted_records: list[dict[str, Any]] = []
    rejected_records: list[dict[str, Any]] = []
    task_outcomes: dict[int, list[bool]] = {}
    fail_reason_counts: Counter[str] = Counter()

    total_runs = args.num_tasks * args.k
    run_idx = 0
    model_label = "dry-run-mock" if args.dry_run else args.model

    print(
        f"Bắt đầu sinh dữ liệu: {args.num_tasks} tasks × {args.k} lượt = {total_runs} lượt "
        f"(model={model_label}, temp={args.temperature})"
    )

    for offset in range(args.num_tasks):
        seed = args.seeds_start + offset
        task = env.reset(seed)
        prompt = env.format_prompt(task)
        task_outcomes[seed] = []

        for attempt in range(1, args.k + 1):
            run_idx += 1
            if args.dry_run:
                raw_response = dry_run_response(env, mock_rng)
            else:
                try:
                    raw_response = call_chat_completion(
                        base_url=args.base_url,
                        api_key=api_key,
                        model=args.model,
                        prompt=prompt,
                        temperature=args.temperature,
                    )
                except Exception as exc:
                    raw_response = f"__API_ERROR__: {exc}"

                if args.delay > 0 and run_idx < total_runs:
                    time.sleep(args.delay)

            result = env.step(raw_response)
            passed = bool(result["passed"])
            task_outcomes[seed].append(passed)

            record = {
                "seed": seed,
                "attempt": attempt,
                "model": model_label,
                "temperature": args.temperature,
                "income": task["income"],
                "constraints": [c["desc"] for c in task["constraints"]],
                "prompt": prompt,
                "raw_response": raw_response,
                "parsed": result["parsed"],
                "status": result["status"],
                "reasons": result["reasons"],
            }

            if passed:
                accepted_records.append(record)
            else:
                rejected_records.append(record)
                for r in result["reasons"]:
                    fail_reason_counts[r] += 1

            print(f"[{run_idx}/{total_runs}] seed={seed} attempt={attempt} -> {result['status']}")

    with accepted_path.open("w", encoding="utf-8") as f:
        for rec in accepted_records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    with rejected_path.open("w", encoding="utf-8") as f:
        for rec in rejected_records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    tasks_any_pass = sum(1 for outcomes in task_outcomes.values() if any(outcomes))
    tasks_both = sum(1 for outcomes in task_outcomes.values() if any(outcomes) and not all(outcomes))

    summary = {
        "model": model_label,
        "temperature": args.temperature,
        "seeds_start": args.seeds_start,
        "num_tasks": args.num_tasks,
        "k_per_task": args.k,
        "total_runs": total_runs,
        "passed_count": len(accepted_records),
        "failed_count": len(rejected_records),
        "pass_rate": round(len(accepted_records) / total_runs, 4) if total_runs else 0.0,
        "tasks_with_any_pass": tasks_any_pass,
        "tasks_with_both_pass_and_fail": tasks_both,
        "top_fail_reasons": fail_reason_counts.most_common(10),
    }

    with summary_path.open("w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print("\n=== TỔNG KẾT ===")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"Đã lưu: {accepted_path}, {rejected_path}, {summary_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
