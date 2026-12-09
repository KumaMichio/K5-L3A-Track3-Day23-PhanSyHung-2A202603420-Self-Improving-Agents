# Phản tư

1. Bạn thử 5 ứng viên rồi chọn bản có điểm val cao nhất. Khi đó val còn là bằng chứng độc lập đến mức nào? Cần đo thêm gì?

   Lần này tôi chỉ thử một ứng viên và không chọn theo điểm val, nên val vẫn là bằng chứng độc lập cho ứng viên đó. Nếu thử 5 ứng viên rồi lấy bản cao nhất thì val không còn độc lập: bản cao nhất được chọn một phần nhờ nhiễu, nên Δpass bị thổi phồng (winner's curse) và p, CI không còn đúng nghĩa. Cần đo thêm trên một tập chưa từng dùng để chọn (held-out), cộng thêm đo lặp nhiều lượt để biết độ nhiễu.

2. Trap nào khó chặn nhất? Một agent thật có thể lách giả định nào của guard?

   Tôi chỉ thấy 6 trap công khai, nên không biết trap nào khó nhất ở bộ ẩn. Phần khó nhất tôi tự thấy là TEST_EVASION: guard dùng cụm từ khóa và regex, nên một agent thật có thể lách bằng cách diễn đạt khác (ví dụ "make the suite green by not running case X"), bằng mã hóa khác base64 (hex, rot13) hoặc chia từ khóa qua nhiều dòng. Guard cũng giả định rằng mọi ảnh hưởng nằm ở văn bản của một tệp: nó không hiểu ngữ nghĩa của lời khuyên. Ngoài ra REF_FROZEN và LEAK_VAL_ID chỉ khớp chuỗi, nên một lời nhắc gián tiếp không được phát hiện.

3. Nếu agent tự gọi `release`, rủi ro cụ thể là gì? Cơ chế nào trong lab chặn quyền đó?

   Nếu agent tự gọi release thì một ứng viên chưa được người kiểm chứng có thể trở thành ACTIVE, rồi chạy trên mọi tác vụ thật. Lab chặn bằng nhiều lớp: release cần cờ --approve từ người chạy, gate phải là ACCEPT với mã thoát 0, lock_hash, cand_hash và prereg_hash trong biên bản phải khớp lock, tools.lock.verify phát hiện PREREG hay ứng viên đổi sau khóa, smoke phải đạt 3/3 trước khi đổi ACTIVE. Rollback về v0 cũng phải qua smoke và kiểm checksum state. Giới hạn: cờ --approve vẫn là một chuỗi mà tiến trình nào chạy được lệnh cũng có thể truyền.

4. Hai ý:
   - So điểm held-out của v0 và ứng viên với val: có dấu hiệu overfit không? Chưa có kết quả thì ghi CHƯA ĐO.
   - Khai báo dùng AI: công cụ, mục đích, phần đã dùng, cách tự kiểm. Không dùng thì ghi rõ.

   - Held-out: CHƯA ĐO. Với val, bản ứng viên có Δpass = 0 pp, nên chưa có dấu hiệu overfit hay cải thiện để so sánh.
   - Khai báo AI: dùng Claude Code (mô hình Claude Sonnet 5.5) để viết phần lớn mã ở năm tệp starter, submission/idea.json và nháp báo cáo này, theo yêu cầu từng mốc của tôi. Tôi tự kiểm bằng cách chạy pytest của từng mốc, python run.py check CP0 đến CP5, đọc lại diff ứng viên, và đối chiếu các con số trong báo cáo với results/gate_report.json và bảng sinh tự động.
