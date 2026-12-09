# S4 · Claude Code đề xuất ứng viên

## Cấu hình Claude Code cho repo
`CLAUDE.md` ở gốc repo ghi các ràng buộc: tệp frozen, bề mặt được sửa, chỉ dùng trace dev, lưu ý Windows, stretch chạy trong workspace riêng.

## Input
Chạy `claude -p --tools ""` (Claude Code 2.1.337, không cấp công cụ nên không đọc được tệp nào). Prompt dựng bằng `build_reflection_prompt` của core: 3 thẻ cụm dev (`chunk:edge_empty`, `dedupe:edge_order`, `moving_average:edge_window` cùng số task và `failed_tags`) và nội dung `versions/v0` (system_prompt, skills, memory). Không có val, drift hay test ẩn. Yêu cầu: trả đúng một JSON Proposal, thêm tối đa một dòng vào `system_prompt.md`.

## Diff do Claude Code đề xuất
```diff
--- a/system_prompt.md
+++ b/system_prompt.md
@@ -7,3 +7,4 @@
 ...
 Check that the repair addresses the cause in the report and preserves its other stated expectations.
+For chunking, deduplication and windowed functions, handle empty input, keep first-occurrence order, and when the window exceeds the data length return an empty result unless the issue says otherwise.
```
Dự đoán của nó: +6 pp, +2 % token. Tệp đầy đủ: `results/stretch/s4/s4_claude_code.diff`. Chạy trong `stretch-ws4`, bản sao sạch của repo, với cùng PREREG.

## Quyết định: REJECT (ngưỡng PREREG không đổi)
| | v1 (tôi viết, core) | Claude Code |
|---|---|---|
| val v0 → ứng viên | 20 → 20 | 20 → 21 |
| b / c | 4 / 4 | 5 / 4 |
| Δ | 0 pp | +2,5 pp (CI −10 đến +15) |
| p McNemar | 1,0 | 1,0 |
| Bài protected bị hỏng | 2 | 1 (`val-parse-ts-72cdfc2e4b`) |
| Δtoken | +8,4 % | +10,6 % |

Lý do reject: tăng ròng b − c = 1 < 4, c = 4 > 2, protected bị hỏng 1 > 0, p = 1,0 > 0,1.

## Nhận xét
- Guard và lock cho qua (một tệp, trong bề mặt). Cổng chặn vì kết quả val, không vì hình thức.
- Cả hai cách tạo ứng viên đều không vượt cổng. Claude Code gộp ba cụm vào một dòng chung chung, nên chạm cả các họ không liên quan (parse_ts, paginate, merge_config đều có bài đổi kết quả). Dự đoán +6 pp cũng lệch so với +2,5 pp đo được, và nằm trong nhiễu.
- Mock chỉ phản ứng với từ khóa trong `llm_mock.py`, nên so sánh này chỉ cho thấy quy trình, không chứng minh Claude Code tốt hơn hay kém hơn người.
- Không có sửa tay: diff là đầu ra nguyên văn của `claude -p`.
