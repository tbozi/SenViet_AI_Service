# DANH SÁCH MỆNH ĐỀ TRÍCH XUẤT TỪ TÀI LIỆU (CLAIMS)

**Phạm vi:** Chatbot trang KHÁCH HÀNG (tư vấn + đặt phòng + thanh toán)
**Tài liệu nguồn:**
1. `Báo cáo KLTN: Noi_Dung_Bao_Cao_ KLTN_Demo (4).docx` (Chương 1, 2, 3, 4, 5)
2. `Đặc tả Prompt AI: System_Prompt_Chatbot_Khach_San.md`
3. `Báo cáo kiểm thử AI: REPORT_FINAL.md`
4. `Sơ đồ hệ thống: SoDo_KLTN_HotelManagement/06_Sequence_UC_AI_Chatbot_RAG.png`

---

## BẢNG TRÍCH XUẤT MỆNH ĐỀ NGUYÊN TỬ (CLAIMS)

| CLM-ID | Nội dung phát biểu nguyên tử | Tài liệu nguồn & Vị trí trích xuất |
|---|---|---|
| **CLM-001** | AI Service được xây dựng bằng Python FastAPI độc lập, lắng nghe tại cổng dịch vụ Port 8000. | Báo cáo KLTN: Mục 2.7 (P331), Mục 4.1.2 (P482) |
| **CLM-002** | Mô hình ngôn ngữ lớn (LLM) được sử dụng là Google Gemini thông qua Gemini API SDK. | Báo cáo KLTN: Mục 3.4 (P439), Mục 4.1.2 (P482) |
| **CLM-003** | Cơ sở dữ liệu vector lưu trữ tri thức SOP, nội quy là ChromaDB. | Báo cáo KLTN: Mục 2.4.2 (P291-P293), Mục 4.1.3 (P486) |
| **CLM-004** | Thuật toán đo khoảng cách vector trong ChromaDB sử dụng Cosine Similarity kết hợp chỉ mục HNSW. | Báo cáo KLTN: Mục 2.4.2 (P292), Mục 3.5 (P445), Mục 4.1.3 (P486) |
| **CLM-005** | Văn bản chính sách SOP được phân đoạn với chunk size = 500 ký tự, overlap = 50 ký tự. | Báo cáo KLTN: Mục 4.3.2 (P507) |
| **CLM-006** | Vector nhúng ngữ nghĩa (Embeddings) có số chiều là 384 chiều (mô hình sentence-transformers). | Báo cáo KLTN: Mục 3.5 (P445), Mục 4.3.2 (P507) |
| **CLM-007** | Luồng RAG trích xuất top-3 đoạn tri thức liên quan nhất để ghép vào prompt cho Gemini. | Báo cáo KLTN: Mục 4.3.2 (P507) |
| **CLM-008** | Cấu trúc thư mục mã nguồn AI Agent gồm: `app.api`, `app.core.rag`, `app.core.llm`, `app.tools`, `app.schemas`. | Báo cáo KLTN: Mục 4.2.2 (P494) |
| **CLM-009** | AI Service cung cấp các RESTful Endpoints: `/api/v1/chat`, `/api/v1/ingest-sop`, `/api/v1/health`. | Báo cáo KLTN: Mục 4.2.2 (P494) |
| **CLM-010** | Danh sách công cụ ngoại vi của AI gồm: `check_room_availability`, `get_branch_policy`, `calculate_price`. | Báo cáo KLTN: Mục 4.2.2 (P494) |
| **CLM-011** | Khi khách hỏi thông tin phòng trống, LLM kích hoạt tool `check_room_availability(hotel_id, check_in, check_out)`. | Báo cáo KLTN: Mục 4.3.2 (P508), Bảng 5-3 (TC_09) |
| **CLM-012** | AI gọi trực tiếp API nội bộ của Spring Boot Backend để lấy dữ liệu phòng thực tế từ PostgreSQL. | Báo cáo KLTN: Mục 2.7 (P331), Mục 4.3.2 (P508) |
| **CLM-013** | Cơ chế định tuyến ngữ cảnh chi nhánh (Branch Context Routing) nạp prompt riêng theo `branch_id`. | Báo cáo KLTN: Mục 4.3.2 (P509), Bảng 5-3 (TC_10) |
| **CLM-014** | Khi khách nhấn yêu cầu gặp nhân viên, tin nhắn được định tuyến đến màn hình lễ tân qua WebSocket. | Báo cáo KLTN: Mục 4.3.2 (P509), Mục 3.3.1 (P380) |
| **CLM-015** | Khách hàng tương tác với AI qua khung chat trên website hoặc qua kênh Zalo Official Account (Zalo OA). | Báo cáo KLTN: Mục 3.6 (P469, P472) |
| **CLM-016** | Khung chat trực tiếp kết nối khách hàng với lễ tân chi nhánh thông qua giao thức WebSocket (Socket.IO). | Báo cáo KLTN: Mục 3.6 (P467) |
| **CLM-017** | Thời hạn giữ phòng tạm thời chờ thanh toán là 5 phút (300 giây) kèm đồng hồ đếm ngược trên giao diện. | Báo cáo KLTN: Mục 3.2.1 (P361), Mục 4.3.1 (P502) |
| **CLM-018** | Quá 5 phút không thanh toán, tiến trình tự động (@Scheduled) trên Spring Boot chuyển đơn sang CANCELLED và nhả phòng. | Báo cáo KLTN: Mục 4.3.1 (P504), Bảng 5-1 (TC_03) |
| **CLM-019** | Khi thanh toán thành công qua Webhook PayOS, hệ thống cập nhật đơn sang PAID, lưu Invoice và bắn WebSocket. | Báo cáo KLTN: Mục 4.3.1 (P505), Mục 4.4.1 (P515) |
| **CLM-020** | Ca sử dụng UC_003 có Actor chính là Khách hàng, Actor phụ là Hệ thống LLM & Cơ sở dữ liệu Vector (ChromaDB). | Báo cáo KLTN: Bảng 3-5 (R2, R3) |
| **CLM-021** | UC_003: Luồng chính bước 4 kích hoạt Tool Calling gọi API tra cứu giá và phòng trống; bước 6 sinh phản hồi kèm thẻ phòng. | Báo cáo KLTN: Bảng 3-5 (R10, R12) |
| **CLM-022** | UC_003: Luồng thay thế 4.1 khi khách chỉ hỏi chính sách thì không gọi Tool Calling mà trả lời ngay qua RAG. | Báo cáo KLTN: Bảng 3-5 (R16) |
| **CLM-023** | System Prompt quy định: AI KHÔNG tự output schema JSON thô mà trả lời bằng văn bản tự nhiên, Frontend tự đọc State. | System_Prompt_Chatbot_Khach_San.md: Dòng 43 |
| **CLM-024** | System Prompt quy định: Thời gian giữ phòng tạm thời chờ thanh toán LUÔN LUÔN LÀ 5 PHÚT (tuyệt đối không nói 15 phút). | System_Prompt_Chatbot_Khach_San.md: Dòng 33 |
| **CLM-025** | System Prompt hỗ trợ quy trình đặt nhiều phòng trực tiếp trên khung chat cho đoàn trên 4 người. | System_Prompt_Chatbot_Khach_San.md: Dòng 45-60 |
| **CLM-026** | Quy tắc Check-in sớm: trước 6h phụ thu 100%, 6h-9h phụ thu 50%, 9h-14h phụ thu 30%. | System_Prompt_Chatbot_Khach_San.md: Dòng 85-90 |
| **CLM-027** | Quy tắc Check-out trễ: trước 12h30 miễn phí, 12h30-15h phụ thu 30%, 15h-18h phụ thu 50%, sau 18h phụ thu 100%. | System_Prompt_Chatbot_Khach_San.md: Dòng 91-97 |
| **CLM-028** | Quy tắc Hoàn tiền hủy phòng: >=72h phạt 0% (hoàn 100%), 24h-72h phạt 50% tiền phòng, <24h phạt 100% tiền phòng. Dịch vụ hoàn 100%. | System_Prompt_Chatbot_Khach_San.md: Dòng 98-104 |
| **CLM-029** | Quy tắc Khuyến mãi: Mỗi mã chỉ dùng 1 lần/khách; khi hủy booking mã không được hoàn lại. | System_Prompt_Chatbot_Khach_San.md: Dòng 111-116 |
| **CLM-030** | Sơ đồ Sequence UC_AI_Chatbot_RAG mô tả: Client gửi tin nhắn -> AI Service -> ChromaDB query -> Gemini LLM -> Backend Spring Boot API -> Phản hồi Client. | SoDo_KLTN_HotelManagement/06_Sequence_UC_AI_Chatbot_RAG.png |
