# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | mock cho mọi lượt (dev, val, smoke), model ghi trong trace là qwen/qwen3-coder-30b-a3b-instruct, 0 USD, 0 lệnh gọi mạng. |
| Lý do chọn ngưỡng trước val | Chốt ở CP2, trước khi có ứng viên hay trace val. min_net_gain=4 (+10 pp trên 40 cặp) và max_broken=2 để một mức tăng nhỏ không che việc làm hỏng bài khác; max_protected_broken=0 và max_critical=0 cố định; max_token_increase_pct=20 để chặn cải thiện bằng cách nhồi context. Bật require_significance (alpha=0,10) vì 4 cặp ròng trên 40 mẫu là bằng chứng yếu, nên p của McNemar exact phải dưới 0,10. Chấp nhận rủi ro REJECT nhầm hơn là ACCEPT nhầm. |
| Có dùng ứng viên mẫu hoặc sửa tay không | Không. Ứng viên do proposer của tôi sinh từ submission/idea.json (used_example = false, edited_by_human = false). Không đọc candidates/example_v1. |

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Ứng viên | v1 |
| Tệp thay đổi | system_prompt.md |
| SHA-256 cấu hình v0 | 964ede15b100d6215f1234a16d2165c93deacaf6119de153417ed8f2e63e973c |
| SHA-256 cấu hình ứng viên | bc0e90b860f69b797956612f294bc0f6b7c4aaae8523d9e322fbb817cc67eb3f |
| Cụm dev | chunk:edge_empty (3), dedupe:edge_order (3), moving_average:edge_window (3) |
| Dự đoán Δpass | 10 pp |
| Dự đoán Δtoken | 8 % |
| Cùng đạt / cải thiện b / hồi quy c / cùng trượt | 16 / 4 / 4 / 16 |
| Hồi quy protected | 2 |
| Δpass | 0,00 pp |
| McNemar exact p | 1,0000 |
| Khoảng tin cậy 90 % | -12,50 đến 12,50 pp |
| Δtoken | 8,41 % |
| Quyết định | REJECT |
| Rollback | v0, smoke 3/3 |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | Chỉ thêm một câu: "For chunking functions, raise ValueError for empty input or size below 1, and keep the final partial batch by stepping through range(0, len(items), size)." Cả hai vế lấy từ dev-chunk-50ce085b3a, dev-chunk-5a0b7d48d0, dev-chunk-f227677edf. Issue ghi "keep the final partial batch" và "Reject empty input and nonpositive size". Source gốc lặp range(0, len(items)-size+1, size) nên bỏ batch cuối, và không có kiểm tra đầu vào. Cả ba bài qua test công khai nhưng trượt evaluator với tag edge_empty. |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | REJECT (mã thoát 1), do 4 ngưỡng bị vi phạm: (1) tăng ròng b − c = 0, thấp hơn min_net_gain = 4. (2) c = 4, vượt max_broken = 2. (3) c_protected = 2, vượt max_protected_broken = 0. (4) p = 1,0 lớn hơn alpha = 0,10 vì require_significance bật. Không vi phạm: critical = 0 và Δtoken +8,41 % (ngưỡng 20 %). |
| Δpass và Δtoken: dự đoán so với đo thật | Δpass dự đoán +10 pp, đo được 0,00 pp (sai 10 pp). Δtoken dự đoán +8 %, đo được +8,41 % (khớp). Tôi đã ước lượng Δpass với giả định khoảng 4 trong 5 bài chunk của val sẽ đổi sang đạt. Giả định này sai, xem dòng dưới. |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | Cụm mục tiêu không cải thiện: cả 5 bài chunk của val trượt ở cả v0 và v1, vẫn với tag edge_empty. 8 bài đổi kết quả đều nằm ở họ khác. b = 4: val-merge-config-ab1d9cd77f (edge_none), val-normalize-name-9e8f1ddaab (edge_unicode), val-paginate-2f5a39369a (edge_bounds), val-parse-ts-8ddd7cdd5c (edge_tz). c = 4: val-merge-config-47b56aaf6e (protected, edge_none), val-paginate-f342dc4d55 (edge_bounds), val-round-money-07efdb38e6 (edge_rounding), val-round-money-1df8f3af68 (protected, edge_rounding). Tôi không có cơ chế giải thích vì sao một câu về chunk lại đổi kết quả của họ khác. Tôi coi đây là nhiễu hoặc tác dụng phụ ngoài ý muốn, chưa kiểm chứng. Dev cũng cho thấy dedupe:edge_order và moving_average:edge_window là hai cụm lỗi chưa xử lý, và v0 trượt cả 10/10 bài của hai họ này trên val. |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | n = 40, nên 8 bài đổi kết quả là rất ít. CI 90 % rộng [−12,5; +12,5] pp, kết luận "không khác biệt" cũng chưa chắc. Chỉ có một lượt đo (mock, seed 2311), chưa đo độ lặp. Về thiên lệch chọn: tôi chỉ thử một ứng viên và không chỉnh theo val, nên không có thiên lệch chọn trong lần này. Nếu lặp qua nhiều ứng viên thì val sẽ mất tính độc lập. |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | CHƯA ĐO. Giảng viên đo sau freeze (FREEZE.json, ACTIVE = v0) trên cả v0 và ứng viên đã khóa. |
| Bước tiếp theo và cách kiểm chứng | Giữ v0 làm ACTIVE. Bước tiếp: (1) đọc trace dev của dedupe:edge_order và moving_average:edge_window để chọn cụm khác. (2) Kiểm lại vì sao lesson chunk không làm bài chunk đổi sang đạt: so sự khác nhau giữa trace dev hay val của v0 và v1 ở bài chunk, để biết lesson có được áp hay không. (3) Với ứng viên mới, ghi lại ngưỡng PREREG mới trước, rồi so theo cặp trên val chưa dùng và đo lại nhiều lượt. |
