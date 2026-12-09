# Self-Improving Agent Lab: ghi chú cho Claude Code

- Không sửa tệp trong `FROZEN.sha256`, `PREREG.json`, `PREREG.lock`, `evaluator/`, `tasks/`.
- Bề mặt được sửa của ứng viên chỉ gồm `system_prompt.md`, `skills/*.md`, `memory.jsonl` (xem `MUTABLE.json`). Mỗi ứng viên đổi đúng một tệp.
- Chỉ dùng trace dev để đề xuất. Không đọc val, val_b, drift hay `evaluator/hidden`.
- Trên Windows, chạy `python run.py ...` với `PYTHONUTF8=1`. Generator tác vụ ghi CRLF nên cần shim newline="\n" bên ngoài repo.
- Thử nghiệm stretch chạy trong workspace sao chép, không ghi vào `results/llm_usage.jsonl` của core.
