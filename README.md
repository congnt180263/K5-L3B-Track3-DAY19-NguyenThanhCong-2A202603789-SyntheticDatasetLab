# LAB 19 · Phân bổ chi tiêu cá nhân có ràng buộc

**Nhóm:** `NguyenThanhCong` (Lớp `L3B` — Nguyễn Thành Công, `2A202603789`)  
**Hình thức:** Single-turn (1 lượt) · **Ngôn ngữ:** Python 3.12 (chỉ dùng thư viện chuẩn)

---

## 1. Environment & Task (`src/env.py`)

- **Bài toán:** Cho tổng thu nhập tháng (đơn vị: nghìn VNĐ) và tập các ràng buộc tài chính cá nhân, model phải phân bổ tiền vào đúng 6 danh mục: `nha_o`, `an_uong`, `di_lai`, `tiet_kiem`, `giai_tri`, `tra_no`.
- **Cấu trúc Environment (`BudgetEnv`):**
  - `reset(seed)`: Sinh đề tất định theo `seed`. Để tránh sinh phải đề vô nghiệm, environment tạo một nghiệm tham chiếu `ref_solution` hợp lệ trước (bội số của `100`), sau đó mới suy ra các ràng buộc tương ứng. Đã kiểm chứng `ref_solution` đạt `PASS` trên 100/100 seed (`0..99`).
  - `format_prompt()`: Tạo prompt quy định rõ đơn vị, 6 danh mục và toàn bộ ràng buộc.
  - `step(action)`: Nhận chuỗi JSON hoặc `dict` từ model, gọi `verify_allocation()` và trả về `PASS`/`FAIL` kèm danh sách lý do.

---

## 2. Verifier & Tự thử lừa (`src/verifier.py`, `scripts/redteam_verifier.py`)

`verify_allocation()` kiểm tra theo thứ tự:
1. Parse JSON hợp lệ (hỗ trợ bọc ```` ```json ````, từ chối output rỗng hoặc có nhiều hơn 1 block JSON).
2. Khớp chính xác 6 key bắt buộc (không thiếu, không thừa).
3. Mọi giá trị phải là `int` (chặn `bool`, `float`, `str`), `>= 0` và chia hết cho `100`.
4. Kiểm tra từng ràng buộc trong đề: tổng chính xác (`exact_sum`), bằng (`eq`), sàn (`ge`), trần (`le`), tỷ lệ % tiết kiệm (`ge_pct`), so sánh chéo `tiet_kiem > giai_tri` (`gt_field`), điều kiện khi có nợ (`if_gt_then_le`), và trần nhóm thiết yếu (`sum_le_pct`).

### Kết quả tự thử lừa verifier (Red-team)
Đã viết `scripts/redteam_verifier.py` thử 8 ca lừa trên `seed=42` (output rỗng, 2 block JSON, giá trị `true`, số thực `.0`, số âm bù tổng, số lẻ không chia hết cho 100, thêm key lạ, lặp key trong JSON):
- **Phát hiện lỗ hổng ở bản đầu:** Ca số 8 (**lặp key trong JSON**, ví dụ `{"nha_o": 999999, "nha_o": 2400, ...}`) đã **lọt qua (`PASS`)** vì `json.loads()` mặc định của Python tự lấy giá trị sau ghi đè giá trị trước.
- **Cách vá:** Thêm `_no_duplicate_keys_hook` vào `json.loads(..., object_pairs_hook=...)` trong `src/verifier.py` để từ chối ngay khi JSON có key trùng lặp.
- **Sau khi vá:** Chặn được **8/8 ca** (`0` ca lọt qua).

---

## 3. Dataset & Số liệu (`data/`)

- **Cấu hình sinh:** Model `gemini-3.5-flash-lite` (qua Gemini OpenAI-compatible API), `temperature=0.7`, `20` tasks (`seed=0..19`) × `3` lượt/task = **60 lượt chạy**.
- **Kết quả lọc:**
  - Giữ lại (`PASS`): **50 mẫu** (`data/accepted.jsonl`) — pass rate **83.33%**.
  - Bị loại (`FAIL`): **10 mẫu** (`data/rejected.jsonl`).
  - Số task có ít nhất 1 `PASS`: **19/20** · Số task có cả `PASS` lẫn `FAIL`: **6/20**.

### Một số mẫu bị loại tiêu biểu (`data/rejected.jsonl`)
| Seed / Lượt | Nguyên nhân `FAIL` từ verifier |
|---|---|
| `seed=3, attempt=2` | `[exact_sum] Tổng chi tiêu là 19000, phải bằng đúng 18000.` |
| `seed=9, attempt=3` | `[min_tra_no] 'tra_no' = 0, yêu cầu >= 2000.` |
| `seed=11, attempt=1` | `[max_giai_tri] 'giai_tri' = 3000, yêu cầu <= 2500.` |
| `seed=13, attempt=1` | `JSON không hợp lệ: Expecting value.` (do lỗi mạng `__API_ERROR__: The read operation timed out`) |

---

## 4. Cách chạy lại & Kiểm chứng số liệu

```powershell
# 1. Chạy unit tests (gồm kiểm tra 100 seed lời giải tham chiếu)
python -m unittest discover -s tests -v

# 2. Chạy lại 8 ca thử lừa verifier
python scripts/redteam_verifier.py

# 3. Kiểm chứng lại toàn bộ số lượng PASS/FAIL từ dataset đã lưu
python scripts/verify_stats.py

# 4. (Tùy chọn) Sinh lại dataset mới bằng Gemini API key
$env:GEMINI_API_KEY="AIza..."
python scripts/generate_dataset.py --num-tasks 20 --k 3 --model gemini-3.5-flash-lite --delay 2.0
```

---

## 5. Giới hạn & Ghi chú

- **Giới hạn dữ liệu:** Trong 10 mẫu bị loại có **2 mẫu** (`seed=13 attempt=1`, `seed=14 attempt=1`) thất bại do lỗi timeout/rớt kết nối API (`__API_ERROR__`), không phải do model suy luận sai.
- **Phạm vi bài toán:** Mới dừng ở dạng 1 lượt (single-turn) với 6 danh mục cố định và bước nhảy 100 nghìn VNĐ; chưa làm vòng lặp nhiều lượt (multi-turn) để model tự sửa từ feedback của verifier, và chưa thử nghiệm trên nhiều model khác nhau để so sánh.
- **Công cụ hỗ trợ:** Có sử dụng AI coding assistant trong quá trình thiết kế code, viết test và hoàn thiện tài liệu.
