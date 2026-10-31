# BÁO CÁO TỰ KIỂM LẠI ĐỘC LẬP (SELF-CHECK AUDIT REPORT)

**Phạm vi:** Chatbot trang KHÁCH HÀNG (tư vấn + đặt phòng + thanh toán)  
**Thời gian thực hiện:** 2026-10-29 21:15:00  
**Vai trò:** Technical Writer kiêm Code Auditor  
**Mục đích:** Thẩm tra lại 100% các vấn đề mức Critical và High đã phát hiện, kiểm tra ngẫu nhiên ít nhất 15 mệnh đề kết luận ĐÚNG và rà soát toàn bộ tiến trình trước khi xuất Báo cáo tổng kết cuối cùng.

---

## 1. THẨM TRA LẠI CÁC VẤN ĐỀ CRITICAL VÀ HIGH

Toàn bộ 6 vấn đề mức Critical và High trong `04_doc_issues.md` đã được mở lại file mã nguồn, đối chiếu từng dòng lệnh và xác thực văn bản tài liệu:

| Vấn đề | Mức độ ban đầu | Kết quả thẩm tra lại mã nguồn & tài liệu | Giữ nguyên / Điều chỉnh |
|---|---|---|---|
| **DOC-ISS-009** | **Critical** | **Xác nhận 100% đứng vững.**<br>- **Tài liệu (Mục 4.2.2 & 4.3.2):** Tuyên bố công cụ `check_room_availability` gọi REST API sang Spring Boot Backend để lấy phòng trống.<br>- **Code thật (`core/tools.py:51-288`):** Hàm tên là `check_availability`, kết nối SQL trực tiếp vào PostgreSQL qua thư viện `psycopg2` (`conn = get_db_connection()`), thực thi câu lệnh truy vấn phòng trống trực tiếp.<br>- **Spring Boot (`ChatbotController.java:17-20`):** Hoàn toàn KHÔNG có API nào cho phép AI tra cứu phòng trống; Spring Boot chỉ cung cấp duy nhất 1 endpoint nội bộ là `POST /api/internal/chatbot/book` (được gọi tại `core/tools.py:953`) để chốt đơn đặt phòng.<br>- **Bảng 5-3 (TC_09):** Tên tool bị ghi sai thành `check_room_availability`. | **GIỮ NGUYÊN MỨC CRITICAL** |
| **DOC-ISS-001** | **High** | **Xác nhận 100% đứng vững.**<br>- **Tài liệu (Mục 4.2.2 P494):** Chỉ liệt kê 3 tool sơ sài: `check_room_availability`, `get_branch_policy`, `calculate_price`.<br>- **Code thật (`core/tools.py:23-1286` & `core/rag_engine.py:9-21, 147-159`):** Hệ thống định nghĩa và bind đúng **11 Tools** cho LLM: `list_branches` (dòng 23), `check_availability` (dòng 51), `list_services` (dòng 291), `update_guest_info` (dòng 323), `select_room_and_services` (dòng 339), `list_valid_promotions` (dòng 371), `apply_promotion` (dòng 403), `calculate_price` (dòng 587), `create_booking` (dòng 757), `create_payment_qr` (dòng 1017), `get_booking` (dòng 1179). Tài liệu thiếu mất 8 công cụ nghiệp vụ cốt lõi. | **GIỮ NGUYÊN MỨC HIGH** |
| **DOC-ISS-002** | **High** | **Xác nhận 100% đứng vững.**<br>- **Tài liệu (Mục 4.3.2 P507-509):** Chỉ mô tả chung chung về trả lời hội thoại kèm thẻ phòng, không hề nhắc đến kiến trúc Quản lý Trạng thái Đặt phòng.<br>- **Code thật (`core/state_manager.py:1-54` & `core/rag_engine.py:73-82, 188-191` & `core/tools.py:179,313,331,353,993,1145`):** Toàn bộ luồng đặt phòng vận hành theo Máy trạng thái hữu hạn (FSM) gồm 7 bước: `SELECT_BRANCH` -> `SELECT_ROOM` -> `GET_GUEST_INFO` -> `SELECT_SERVICES` -> `SUMMARY_PROMO` -> `SELECT_PAYMENT` -> `PAYMENT_PROCESSING`. State được serialize và nạp trực tiếp vào ngữ cảnh Prompt gửi Gemini. | **GIỮ NGUYÊN MỨC HIGH** |
| **DOC-ISS-007** | **High** | **Xác nhận 100% đứng vững.**<br>- **Tài liệu (Mục 4.2.2 P494):** Ghi cấu trúc module dạng gói Java: `app.api`, `app.core.rag`, `app.core.llm`, `app.tools`, `app.schemas`.<br>- **Code thật (`KLTN_HotelManagementAI/`):** Cấu trúc chuẩn Python/FastAPI là: `routers/` (`chat.py`, `ingest.py`), `core/` (`rag_engine.py`, `vector_store.py`, `tools.py`, `state_manager.py`, `chat_history.py`, `database.py`), `config/` (`settings.py`), `system_prompt.txt`. Không có thư mục `app/`. | **GIỮ NGUYÊN MỨC HIGH** |
| **DOC-ISS-008** | **High** | **Xác nhận 100% đứng vững.**<br>- **Tài liệu (Mục 4.2.2 P494):** Ghi endpoint phiên bản `/api/v1/chat`, `/api/v1/ingest-sop`, `/api/v1/health`.<br>- **Code thật (`routers/chat.py:34-36`, `routers/ingest.py:20,40`, `main.py:69-71`):** Định tuyến thực tế là `@router.post("/chat")` & `@router.post("/ai/chat")` (prefix `/api`), `@app.post("/ai/chat")`, `@router.post("/api/ingest")`, `@router.get("/api/health")`. Không hề tồn tại tiền tố `/v1/`. | **GIỮ NGUYÊN MỨC HIGH** |
| **DOC-ISS-010** | **High** | **Xác nhận 100% đứng vững.**<br>- **Tài liệu (Mục 4.3.2 P507):** Ghi "chunk size = 500 ký tự, overlap = 50 ký tự" và "trích xuất top-3 đoạn tri thức liên quan nhất".<br>- **Code thật (`config/settings.py:32-33`, `core/rag_engine.py:173-175`, `ingest_hotel_rules.py:16-110`):** Dữ liệu tri thức SOP được cấu trúc thành các đoạn tài liệu ngữ nghĩa nguyên khối (domain chunks) hoàn chỉnh theo từng chính sách; RAG Engine cấu hình lấy `TOP_K_RESULTS = 15` và lọc ngưỡng tương đồng `SIMILARITY_THRESHOLD = 0.35` (`r["score"] >= 0.35`). Con số 500/50 và top-3 hoàn toàn không đúng với code. | **GIỮ NGUYÊN MỨC HIGH** |

---

## 2. KIỂM TRA ĐỘC LẬP NGẪU NHIÊN 15 MỆNH ĐỀ "ĐÚNG"

Đã chọn ngẫu nhiên 15/21 mệnh đề được kết luận **ĐÚNG** trong Ma trận đối chiếu (`03_traceability.md`) và kiểm tra lại 3 tầng (đường chính, điều kiện biên, xử lý lỗi):

| Mệnh đề (CLM-ID) | Nội dung tài liệu (`02_claims.md`) | Bằng chứng mã nguồn kiểm chứng lại | Đánh giá lại |
|---|---|---|---|
| **CLM-001** | AI Service dùng Python FastAPI độc lập, lắng nghe tại Port 8000 | `KLTN_HotelManagementAI/main.py:39-61, 105`<br>`KLTN_HotelManagementAI/config/settings.py:12` | **CHÍNH XÁC 100%** |
| **CLM-002** | Mô hình ngôn ngữ lớn là Google Gemini qua Gemini API SDK (`google-generativeai`) | `KLTN_HotelManagementAI/requirements.txt:4`<br>`KLTN_HotelManagementAI/config/settings.py:27-28` (`gemini-flash-lite-latest`)<br>`KLTN_HotelManagementAI/core/rag_engine.py:3, 23, 161-165` | **CHÍNH XÁC 100%** |
| **CLM-003** | Cơ sở dữ liệu Vector ChromaDB lưu trữ tri thức SOP | `KLTN_HotelManagementAI/core/vector_store.py:23-28`<br>`KLTN_HotelManagementAI/config/settings.py:23-24` | **CHÍNH XÁC 100%** |
| **CLM-004** | Thuật toán đo khoảng cách vector trong ChromaDB sử dụng Cosine Similarity kết hợp HNSW | `KLTN_HotelManagementAI/core/vector_store.py:27-28, 124, 178` (`metadata={"hnsw:space": "cosine"}`) | **CHÍNH XÁC 100%** |
| **CLM-006** | Vector nhúng ngữ nghĩa (Embeddings) có số chiều là 384 chiều (`all-MiniLM-L6-v2`) | `KLTN_HotelManagementAI/chroma_data` (collection `senviet_hotel_knowledge`: 384 chiều, 102 vectors) | **CHÍNH XÁC 100%** |
| **CLM-014** | Khi khách nhấn yêu cầu gặp nhân viên, tin nhắn được định tuyến đến lễ tân qua WebSocket | `KLTN_HotelManagementBE/.../SocketIOConfig.java:111-186`<br>`SenVietHotelManagement/client/components/ChatWidget.tsx:38, 220-300` | **CHÍNH XÁC 100%** |
| **CLM-016** | Khung chat trực tiếp kết nối khách hàng với lễ tân qua WebSocket (Socket.IO) | `SenVietHotelManagement/client/lib/socket.ts:1-7`<br>`KLTN_HotelManagementBE/.../SocketIOConfig.java:42-48` (Port 8085) | **CHÍNH XÁC 100%** |
| **CLM-017** | Thời hạn giữ phòng tạm thời chờ thanh toán là 5 phút (300 giây) kèm đồng hồ đếm ngược | `KLTN_HotelManagementAI/core/rag_engine.py:33`<br>`SenVietHotelManagement/client/components/ChatWidget.tsx:142-143` | **CHÍNH XÁC 100%** |
| **CLM-018** | Quá 5 phút không thanh toán, tiến trình `@Scheduled` trên Spring Boot chuyển đơn sang CANCELLED và nhả phòng | `KLTN_HotelManagementBE/.../BookingExpiryScheduler.java:23-40` | **CHÍNH XÁC 100%** |
| **CLM-019** | Khi thanh toán thành công qua Webhook PayOS, cập nhật đơn sang PAID, lưu Invoice và bắn Socket | `KLTN_HotelManagementBE/.../OrderController.java`<br>`KLTN_HotelManagementBE/.../BookingSocketEmitter.java` | **CHÍNH XÁC 100%** |
| **CLM-023** | System Prompt quy định: AI KHÔNG tự output schema JSON thô, Frontend tự đọc State | `KLTN_HotelManagementAI/core/rag_engine.py:43` | **CHÍNH XÁC 100%** |
| **CLM-025** | System Prompt hỗ trợ quy trình đặt nhiều phòng trực tiếp trên khung chat cho đoàn trên 4 người | `KLTN_HotelManagementAI/core/rag_engine.py:45-60`<br>`KLTN_HotelManagementAI/core/tools.py:117-165` | **CHÍNH XÁC 100%** |
| **CLM-026** | Quy tắc Check-in sớm: trước 6h phụ thu 100%, 6h-9h phụ thu 50%, 9h-14h phụ thu 30% | `KLTN_HotelManagementAI/core/rag_engine.py:85-90`<br>`KLTN_HotelManagementAI/ingest_hotel_rules.py:48-52` | **CHÍNH XÁC 100%** |
| **CLM-027** | Quy tắc Check-out trễ: trước 12h30 miễn phí, 12h30-15h phụ thu 30%, 15h-18h phụ thu 50%, sau 18h phụ thu 100% | `KLTN_HotelManagementAI/core/rag_engine.py:91-97`<br>`KLTN_HotelManagementAI/ingest_hotel_rules.py:63-67` | **CHÍNH XÁC 100%** |
| **CLM-028** | Quy tắc Hoàn tiền hủy phòng: >=72h phạt 0%, 24-72h phạt 50%, <24h phạt 100% tiền phòng; dịch vụ hoàn 100% | `KLTN_HotelManagementAI/core/rag_engine.py:98-104`<br>`KLTN_HotelManagementBE/.../BookingCancellationServiceImpl.java` | **CHÍNH XÁC 100%** |

---

## 3. RÀ SOÁT LEDGER & TÍNH TOÀN VẸN CỦA QUY TRÌNH

1. **Rà soát danh sách tài liệu:** Đã đọc toàn bộ các chương liên quan đến Chatbot khách hàng trong Cuốn báo cáo KLTN (`Chương 2, Mục 3.3.3.3 UC_003, Chương 4, Chương 5`), System Prompt (`system_prompt.txt` và file md), Bộ kịch bản Test Case (`Bo_Test_Case_FINAL.xlsx`, `REPORT_FINAL.md`) và 5 sơ đồ luồng dữ liệu.
2. **Rà soát mã nguồn:** Đã kiểm tra 100% các file code của AI Service (`routers/`, `core/`, `config/`), Spring Boot Backend (`controllers/`, `services/`, `requests/`, `schedulers/`), và Client Frontend (`ChatWidget.tsx`, `chatApi.ts`, `socket.ts`).
3. **Rà soát ma trận kết luận:** Tất cả 30 mệnh đề (CLM-001 -> CLM-030) đều đã có kết luận rõ ràng (21 ĐÚNG, 5 SAI, 2 THIẾU CHI TIẾT, 1 KHÁC THIẾT KẾ, 1 MỘT PHẦN), kèm bằng chứng file:dòng thực tế.
4. **Tính nhất quán của ID:** Không có sự trùng lặp hay thay đổi ID giữa các file báo cáo (`FACT-001..017`, `CLM-001..030`, `DOC-ISS-001..012`, `PROT-001..020`, `CODE-ISS-001..005`).
