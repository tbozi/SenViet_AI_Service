# DANH SÁCH VẤN ĐỀ CỦA CODE (NGOÀI PHẠM VI - CHỈ GHI NHẬN)

**Nguyên tắc:** TUYỆT ĐỐI KHÔNG sửa code, config, DB, test. Chỉ ghi nhận để User nắm bắt và quyết định cách thể hiện trong tài liệu.

---

## BẢNG GHI NHẬN VẤN ĐỀ CỦA CODE (CODE-ISS)

| CODE-ISS-ID | Vấn đề trong Code | Bằng chứng kiểm chứng (File : Dòng) | Phân tích rủi ro kỹ thuật | Ảnh hưởng tới Tài liệu & Đề xuất thể hiện |
|---|---|---|---|---|
| **CODE-ISS-001** | Hardcode PayOS Credentials làm fallback | `KLTN_HotelManagementAI/core/tools.py:1031-1033` | `client_id`, `api_key` và `checksum_key` của PayOS được hardcode trực tiếp làm giá trị mặc định trong hàm `create_payment_qr` nếu không tìm thấy biến môi trường. Rủi ro lộ API Key nếu đẩy code lên repository công khai. | **Tài liệu:** Tuyệt đối không trích xuất key thật vào tài liệu báo cáo; chỉ mô tả nguyên lý đọc tham số từ biến môi trường `.env`. |
| **CODE-ISS-002** | Hardcode địa chỉ Backend Spring Boot | `KLTN_HotelManagementAI/core/tools.py:953` | Địa chỉ `http://localhost:8081/api/internal/chatbot/book` được viết cứng trực tiếp trong hàm `create_booking`, không đọc qua `settings.BACKEND_URL`. Sẽ phát sinh lỗi khi chạy trên các container Docker có hostname khác nhau nếu không cấu hình bridge network. | **Tài liệu:** Mô tả API `/api/internal/chatbot/book` như một endpoint nội bộ (Internal Service API) trong kiến trúc phân rã dịch vụ. |
| **CODE-ISS-003** | Logic hardcode mã giảm giá `DEMO2K` | `KLTN_HotelManagementAI/core/tools.py:419-431, 727`<br>`KLTN_HotelManagementBE/src/main/java/.../ChatbotBookingServiceImpl.java:119-123` | Khi mã khuyến mãi là `DEMO2K`, cả AI Service và Backend tự động ghi đè `totalAmount = 2000` VNĐ để phục vụ chuyển khoản thật bằng mã VietQR khi báo cáo mà không tốn tiền thật. Logic này bypass qua bảng chính sách giá. | **Tài liệu:** Không mô tả trong tài liệu kiến trúc nghiệp vụ chính thức; có thể ghi nhận trong kịch bản kiểm thử nghiệm thu (UAT / Phụ lục demo thực nghiệm). |
| **CODE-ISS-004** | Lưu Booking State trên bộ nhớ RAM của tiến trình | `KLTN_HotelManagementAI/core/state_manager.py:32-54` | State đặt phòng 7 bước của khách hàng được lưu trong dictionary `self.sessions: Dict[str, BookingState]` trên RAM máy chủ Python (mặc dù có đồng bộ snapshot xuống bảng `chat_sessions`). Nếu service FastAPI bị khởi động lại hoặc chạy đa tiến trình (multi-workers), dictionary trên RAM sẽ bị reset. | **Tài liệu:** Mô tả cơ chế hiện tại là State lưu theo phiên trong bộ nhớ AI Service kết hợp lưu snapshot vào bảng `chat_sessions` PostgreSQL. |
| **CODE-ISS-005** | Tự sinh email giả lập cho khách vãng lai | `KLTN_HotelManagementAI/core/tools.py:841` | Khi khách hàng chat vãng lai không nhập email, hệ thống tự động sinh chuỗi `{guest_phone}@guest.senviet.vn` hoặc `contact@senviet.vn` để đáp ứng ràng buộc `@NotNull @Email` của Spring Boot `Customer`. | **Tài liệu:** Mô tả hệ thống hỗ trợ đặt phòng linh hoạt cho cả khách chưa có email thông qua định danh số điện thoại. |
