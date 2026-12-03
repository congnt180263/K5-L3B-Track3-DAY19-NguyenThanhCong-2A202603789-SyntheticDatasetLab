# Team

LAB 19 · Dataset từ environment của bạn. Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

Hai phần: **environment** (task + verifier) và **dataset** (sinh → chấm → lọc). Nộp ba thứ: code, dataset, README một trang. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Thông tin nhóm

- Tên nhóm (`TenNhom`, không dấu, không khoảng trắng): `NguyenThanhCong`
- Lớp: `L3B`
- Nơi nộp: [github.com/congnt180263/K5-L3B-Track3-DAY19-NguyenThanhCong-2A202603789-SyntheticDatasetLab](https://github.com/congnt180263/K5-L3B-Track3-DAY19-NguyenThanhCong-2A202603789-SyntheticDatasetLab)
- Task nhóm chọn: Phân bổ chi tiêu cá nhân có ràng buộc (chấm bằng verifier kiểm từng điều kiện, phương án 1 lượt).

## Thành viên

| STT | Họ và tên | MSSV | Vai |
| --: | ------------ | ---- | --- |
|   1 | Nguyễn Thành Công | 2A202603789 | Environment, Verifier, Red-team, Dataset & README |
|   2 | | | |
|   3 | | | |

## NguyenThanhCong-2A202603789

### Phần việc phụ trách

- **Phần 1 (Environment & Verifier):** `src/env.py`, `src/verifier.py`, `tests/test_env.py`, `scripts/redteam_verifier.py`.
- **Phần 2 (Sinh, chấm, lọc dataset & Báo cáo):** `scripts/generate_dataset.py`, `scripts/verify_stats.py`, `data/accepted.jsonl`, `data/rejected.jsonl`, `data/summary.json`, `README.md`.

### Đóng góp cụ thể

- **Task & Environment:** Xây dựng `BudgetEnv` (`reset(seed)`, `step(action)`, `format_prompt()`) cho bài toán phân bổ thu nhập tháng vào 6 danh mục (`nha_o`, `an_uong`, `di_lai`, `tiet_kiem`, `giai_tri`, `tra_no`, đơn vị nghìn VNĐ, bội số 100). Sinh nghiệm tham chiếu trước khi tạo ràng buộc để đảm bảo 100% seed có lời giải.
- **Verifier & Red-team:** `verify_allocation()` kiểm tra format JSON, đủ/đúng 6 key, kiểu `int` (loại `bool`/`float`/`str`), không âm, bội số 100, và kiểm tra từng ràng buộc (`exact_sum`, `eq`, `ge`, `le`, `ge_pct`, `gt_field`, `if_gt_then_le`, `sum_le_pct`). Đã thử lừa verifier với 8 ca biên; phát hiện lỗ hổng **lặp key trong JSON (duplicate keys)** lọt qua ở bản đầu và đã vá bằng `object_pairs_hook` (`_no_duplicate_keys_hook`), sau vá chặn 8/8 ca.
- **Dataset:** Chạy model `gemini-3.5-flash-lite` (`temperature=0.7`) trên 20 tasks (`seed=0..19`) × 3 lượt = **60 lượt**. Kết quả: giữ **50** mẫu `PASS` (83.33%), loại **10** mẫu `FAIL` (8 mẫu sai ràng buộc/tổng tiền, 2 mẫu lỗi timeout/kết nối API). Có 6/20 task xuất hiện cả `PASS` lẫn `FAIL`.
- **AI coding assistant:** Có sử dụng AI coding assistant để hỗ trợ thiết kế cấu trúc code, viết test/script và rà soát tài liệu.

### Bằng chứng

- Code chính: `src/env.py`, `src/verifier.py`, `scripts/generate_dataset.py`, `scripts/redteam_verifier.py`, `scripts/verify_stats.py`, `tests/test_env.py`.
- Dữ liệu: `data/accepted.jsonl` (50 dòng), `data/rejected.jsonl` (10 dòng), `data/summary.json`.
- Lệnh kiểm chứng lại toàn bộ:
  - `python -m unittest discover -s tests -v` (5/5 test PASS, gồm 100 seed lời giải tham chiếu)
  - `python scripts/redteam_verifier.py` (8/8 ca thử lừa bị chặn)
  - `python scripts/verify_stats.py` (`PASS=50, FAIL=10, Lệch nhãn=0`)
