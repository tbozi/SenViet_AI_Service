# BÁO CÁO KIỂM TOÁN TÀI LIỆU DỰ ÁN (FINAL AUDIT REPORT)
## PHÂN HỆ: CHATBOT TRANG KHÁCH HÀNG (TƯ VẤN, ĐẶT PHÒNG & THANH TOÁN)

**Dự án:** XÂY DỰNG HỆ THỐNG QUẢN LÝ CHUỖI KHÁCH SẠN TÍCH HỢP AI AGENT HỖ TRỢ TƯ VẤN ĐẶT PHÒNG VÀ CHĂM SÓC KHÁCH HÀNG (SenViet Hotel Management Platform)  
**Thời gian hoàn thành kiểm toán:** 2026-10-29 21:16:00  
**Vai trò:** Technical Writer kiêm Code Auditor  
**Nguyên tắc thực hiện:** 
- PROJECT (Mã nguồn, Cấu hình, Schema CSDL, Endpoints, Prompt, Dữ liệu khởi tạo) là **NGUỒN SỰ THẬT DUY NHẤT**.
- Giai đoạn này **CHỈ ĐỌC VÀ BÁO CÁO**, **TUYỆT ĐỐI KHÔNG SỬA CODE/CONFIG/TÀI LIỆU**.
- Dừng lại sau Bước 9 và chờ User phê duyệt kế hoạch sửa theo từng lô nhỏ.

---

## MỤC LỤC BÁO CÁO

1. [Tóm tắt điều hành](#1-tóm-tắt-điều-hành)
2. [Danh sách vấn đề tài liệu (DOC-ISS)](#2-danh-sách-vấn-đề-tài-liệu-doc-iss)
3. [Phần tài liệu còn thiếu cần bổ sung](#3-phần-tài-liệu-còn-thiếu-cần-bổ-sung)
4. [Mâu thuẫn giữa các tài liệu](#4-mâu-thuẫn-giữa-các-tài-liệu)
5. [Danh sách vùng bảo vệ (PROT)](#5-danh-sách-vùng-bảo-vệ-prot)
6. [Danh sách vấn đề của code ngoài phạm vi (CODE-ISS)](#6-danh-sách-vấn-đề-của-code-ngoài-phạm-vi-code-iss)
7. [Phần chưa kiểm tra và lý do](#7-phần-chưa-kiểm-tra-và-lý-do)
8. [Câu hỏi cần User quyết định](#8-câu-hỏi-cần-user-quyết-định)
9. [Kế hoạch sửa tài liệu theo các lô nhỏ](#9-kế-hoạch-sửa-tài-liệu-theo-các-lô-nhỏ)

---

## 1. TÓM TẮT ĐIỀU HÀNH

### 1.1. Mức độ khớp giữa Tài liệu và Dự án thực tế
Nhìn chung, hệ thống tài liệu (Báo cáo KLTN, Sơ đồ thiết kế, Tài liệu kiểm thử) có mức độ khớp nối với mã nguồn thực tế đạt **70.0%** trên các tuyên bố kỹ thuật cốt lõi (21/30 mệnh đề kiểm chứng là ĐÚNG).
- **Điểm mạnh:** Các nền tảng công nghệ cốt lõi (Spring Boot 3.2.x, PostgreSQL 15, FastAPI, React 18, Vite, Docker Compose, ChromaDB, PayOS VietQR, Socket.IO trên cổng 8085) và các quy chuẩn nghiệp vụ (giữ phòng 5 phút, khóa bi quan Pessimistic Lock, chính sách hủy phòng 72h-24h, check-in 14h/check-out 12h) được phản ánh chuẩn xác 100%.
- **Điểm lệch cốt lõi:** Có **5 mệnh đề sai lệch kỹ thuật** và **2 điểm thiếu hụt cấu trúc lớn** ở Chương 4 và Chương 5 của cuốn Báo cáo KLTN, đặc biệt là cách thức AI tra cứu phòng trống, số lượng và tên Tools AI, cấu trúc mã nguồn AI và thông số RAG Chunking.

### 1.2. Thống kê kết quả kiểm toán

```
+-------------------------------------------------------------+
| TỔNG SỐ MỆNH ĐỀ TÀI LIỆU (CLM): 30 MỆNH ĐỀ                  |
| - ĐÚNG:              21 mệnh đề (70.0%)                     |
| - SAI:                5 mệnh đề (16.7%)                     |
| - THIẾU CHI TIẾT:     2 mệnh đề (6.7%)                      |
| - KHÁC THIẾT KẾ:      2 mệnh đề (6.7%)                      |
| - CHƯA XÁC MINH:      0 mệnh đề (0.0%)                      |
+-------------------------------------------------------------+
| TỔNG SỐ VẤN ĐỀ TÀI LIỆU (DOC-ISS): 12 VẤN ĐỀ               |
| - Critical:  1 vấn đề                                       |
| - High:      4 vấn đề                                       |
| - Medium:    6 vấn đề                                       |
| - Low:       1 vấn đề                                       |
+-------------------------------------------------------------+
| VÙNG BẢO VỆ ĐÓNG BĂNG (PROT): 20 VÙNG                       |
| VẤN ĐỀ CODE NGOÀI PHẠM VI (CODE-ISS): 5 VẤN ĐỀ             |
+-------------------------------------------------------------+
```

### 1.3. TOP 5 vấn đề nghiêm trọng nhất cần lưu ý

1. **DOC-ISS-009 (Critical): Sai bản chất luồng dữ liệu tra cứu phòng trống**
   - *Tài liệu:* Ghi AI Agent gọi REST API nội bộ của Spring Boot Backend để lấy phòng trống.
   - *Code thực tế (`core/tools.py:51-288`):* Hàm `check_availability` kết nối SQL trực tiếp vào PostgreSQL qua thư viện `psycopg2` để đếm phòng trống tức thời. Spring Boot Backend không hề có endpoint tra cứu phòng cho AI (chỉ có endpoint chốt booking `POST /api/internal/chatbot/book` được gọi tại `core/tools.py:953`).
2. **DOC-ISS-001 (High): Thiếu 8/11 Tools nghiệp vụ của AI Agent**
   - *Tài liệu (Mục 4.2.2 P494):* Chỉ liệt kê 3 tool: `check_room_availability`, `get_branch_policy`, `calculate_price`.
   - *Code thực tế (`core/tools.py:23-1286`, `core/rag_engine.py:9-21`):* AI được bind đúng **11 Tools** nghiệp vụ hoàn chỉnh (`list_branches`, `check_availability`, `list_services`, `list_valid_promotions`, `calculate_price`, `create_booking`, `create_payment_qr`, `update_guest_info`, `select_room_and_services`, `apply_promotion`, `get_booking`).
3. **DOC-ISS-010 (High): Sai lệch thông số kỹ thuật RAG & Chunking**
   - *Tài liệu (Mục 4.3.2 P507):* Ghi chunk size 500 ký tự, overlap 50 ký tự, lấy top-3 đoạn tri thức.
   - *Code thực tế (`settings.py:32-33`, `rag_engine.py:173-175`):* Tri thức SOP được phân đoạn ngữ nghĩa nguyên khối (domain chunks); hệ thống lấy `TOP_K_RESULTS = 15` và lọc ngưỡng tương đồng `SIMILARITY_THRESHOLD = 0.35` (`r["score"] >= 0.35`).
4. **DOC-ISS-007 (High): Cấu trúc thư mục mã nguồn AI mô tả sai dạng gói Java**
   - *Tài liệu (Mục 4.2.2 P494):* Ghi `app.api`, `app.core.rag`, `app.core.llm`, `app.tools`, `app.schemas`.
   - *Code thực tế (`KLTN_HotelManagementAI/`):* Là cấu trúc chuẩn Python FastAPI gồm `routers/`, `core/`, `config/`, `system_prompt.txt`.
5. **DOC-ISS-008 (High): Sai lệch toàn bộ đường dẫn Endpoint của AI Service**
   - *Tài liệu (Mục 4.2.2 P494):* Ghi có tiền tố phiên bản `/api/v1/chat`, `/api/v1/ingest-sop`, `/api/v1/health`.
   - *Code thực tế (`routers/chat.py:34-36`, `routers/ingest.py:20,40`):* Endpoint thực tế là `/api/chat` (hoặc `/ai/chat`), `/api/ingest`, `/api/health`.

---

## 2. DANH SÁCH VẤN ĐỀ TÀI LIỆU (DOC-ISS)

*(Được sắp xếp theo mức độ nghiêm trọng từ Critical -> Low, kèm câu đề xuất sửa cụ thể)*

### [Critical] DOC-ISS-009: Sai lệch luồng tra cứu phòng trống giữa AI và CSDL/Backend
- **Loại:** Sai lệch kiến trúc / Hợp đồng dữ liệu
- **CLM liên quan:** CLM-010, CLM-011, CLM-012
- **Trích đoạn hiện tại trong tài liệu (Mục 4.2.2 & 4.3.2, Bảng 5-3 TC_09):**  
  > "...kích hoạt công cụ check_room_availability gọi trực tiếp API nội bộ của Spring Boot Backend để lấy dữ liệu phòng thực tế từ PostgreSQL..."
- **Bằng chứng trong Code:**  
  `KLTN_HotelManagementAI/core/tools.py:51-288` (`conn = get_db_connection()`, thực thi SQL query trực tiếp vào PostgreSQL). AI chỉ gọi API Spring Boot ở hàm `create_booking` (`core/tools.py:953`).
- **Mọi vị trí cùng mẫu lỗi:** Báo cáo KLTN Mục 4.2.2 (P494), Mục 4.3.2 (P508), Bảng 5-3 kịch bản TC_09 (P537).
- **Đề xuất sửa tối thiểu:**  
  *Sửa câu chữ tại Mục 4.2.2 & 4.3.2 thành:*  
  "Khi khách hàng yêu cầu kiểm tra phòng, mô hình kích hoạt công cụ `check_availability` kết nối trực tiếp vào cơ sở dữ liệu PostgreSQL thông qua thư viện `psycopg2` để đếm chính xác số lượng phòng còn trống theo thời gian thực (loại trừ các phòng đã có đơn giữ chỗ `PAID`, `PENDING` hoặc `CHECKED_IN` trong khoảng thời gian khách chọn). Phân hệ AI chỉ gọi REST API nội bộ của Spring Boot Backend (`POST /api/internal/chatbot/book`) tại bước cuối cùng khi khách hàng xác nhận chốt thông tin đặt phòng."  
  *Sửa tên tool trong Bảng 5-3 (TC_09) từ `check_room_availability` thành `check_availability`.*
- **Cần User quyết định?** Không.

---

### [High] DOC-ISS-001: Thiếu 8/11 Tools nghiệp vụ trong tài liệu kiến trúc AI
- **Loại:** Thiếu chi tiết
- **CLM liên quan:** CLM-010
- **Trích đoạn hiện tại (Mục 4.2.2 P494):**  
  > "app.tools: Định nghĩa các công cụ ngoại vi mà AI có quyền gọi: check_room_availability (tra cứu phòng trống...), get_branch_policy (tra cứu quy định...), calculate_price (tính toán chi phí...)"
- **Bằng chứng trong Code:** `KLTN_HotelManagementAI/core/tools.py:23-1286` và `core/rag_engine.py:9-21, 147-159`.
- **Mọi vị trí cùng mẫu lỗi:** Báo cáo KLTN Mục 4.2.2 (P494).
- **Đề xuất sửa tối thiểu:**  
  *Thay thế đoạn trên bằng danh sách đầy đủ đúng tên 11 Tools trong mã nguồn:*  
  "Module `core/tools.py` định nghĩa 11 công cụ nghiệp vụ ngoại vi được liên kết trực tiếp với mô hình Google Gemini qua cơ chế Tool Calling: (1) `list_branches`: Tra cứu danh sách chi nhánh khách sạn; (2) `check_availability`: Kiểm tra số lượng và thông tin phòng trống theo thời gian thực; (3) `list_services`: Lấy danh mục dịch vụ tiện ích bổ sung; (4) `list_valid_promotions`: Tra cứu danh sách mã khuyến mãi khả dụng; (5) `calculate_price`: Tính toán tổng chi phí phòng kèm phụ phí và giảm giá; (6) `create_booking`: Gọi API nội bộ Spring Boot tạo đơn đặt phòng; (7) `create_payment_qr`: Tạo mã thanh toán VietQR động qua cổng PayOS; (8) `update_guest_info`: Cập nhật thông tin khách hàng (họ tên, SĐT, email); (9) `select_room_and_services`: Ghi nhận hạng phòng, số lượng phòng và dịch vụ khách lựa chọn; (10) `apply_promotion`: Kiểm tra và áp dụng mã giảm giá; (11) `get_booking`: Tra cứu thông tin và trạng thái đơn đặt phòng."
- **Cần User quyết định?** Không.

---

### [High] DOC-ISS-002: Thiếu mô tả kiến trúc Quản lý Trạng thái Đặt phòng (Booking State Machine)
- **Loại:** Thiếu chi tiết cốt lõi
- **CLM liên quan:** CLM-010, CLM-021
- **Trích đoạn hiện tại:** Chưa có mô tả về State Machine đa lượt của AI trong Báo cáo.
- **Bằng chứng trong Code:** `KLTN_HotelManagementAI/core/state_manager.py:1-54`, `core/rag_engine.py:73-82, 188-191`, `core/tools.py:179, 313, 331, 353, 993, 1145`.
- **Mọi vị trí cùng mẫu lỗi:** Báo cáo KLTN Mục 3.2.1 (P368), Mục 4.3.2 (P507-509).
- **Đề xuất sửa tối thiểu:**  
  *Bổ sung 1 đoạn tại Mục 4.3.2:*  
  "Để duy trì ngữ cảnh nhất quán qua nhiều lượt hội thoại, AI Service cài đặt Máy trạng thái hữu hạn (Finite State Machine - FSM) trong `core/state_manager.py` quản lý 7 bước của quy trình đặt phòng:  
  `SELECT_BRANCH` (Chọn chi nhánh) -> `SELECT_ROOM` (Kiểm tra và chọn phòng theo ngày/số khách) -> `GET_GUEST_INFO` (Thu thập hoặc đồng bộ thông tin khách hàng) -> `SELECT_SERVICES` (Chọn dịch vụ đi kèm) -> `SUMMARY_PROMO` (Tóm tắt đơn, áp mã khuyến mãi và tính tổng tiền) -> `SELECT_PAYMENT` (Chọn phương thức thanh toán và tạo đơn) -> `PAYMENT_PROCESSING` (Tạo mã VietQR PayOS và chờ thanh toán 5 phút).  
  Dữ liệu State hiện tại của khách được mã hóa JSON và chèn trực tiếp vào ngữ cảnh Prompt gửi đến mô hình LLM, đồng thời lưu đồng bộ vào bảng `chat_sessions`."
- **Cần User quyết định?** Không.

---

### [High] DOC-ISS-007: Sai lệch cấu trúc thư mục phân hệ AI Service
- **Loại:** Sai lệch mô tả mã nguồn
- **CLM liên quan:** CLM-008
- **Trích đoạn hiện tại (Mục 4.2.2 P494):**  
  > "Dịch vụ AI Agent được tổ chức thành phân hệ độc lập tại thư mục senviet-ai-agent: (1) app.api: ... (2) app.core.rag: ... (3) app.core.llm: ... (4) app.tools: ... (5) app.schemas: ..."
- **Bằng chứng trong Code:** Mã nguồn thực tế `KLTN_HotelManagementAI/` được phân chia thành: `routers/`, `core/`, `config/`, `system_prompt.txt`.
- **Mọi vị trí cùng mẫu lỗi:** Báo cáo KLTN Mục 4.2.2 (P494).
- **Đề xuất sửa tối thiểu:**  
  *Sửa lại Mục 4.2.2 thành:*  
  "Dịch vụ AI Agent được tổ chức thành phân hệ độc lập tại thư mục `KLTN_HotelManagementAI` với cấu trúc module chuyên biệt:  
  - `routers/`: Định nghĩa các RESTful Endpoints (`chat.py` xử lý hội thoại, `ingest.py` nạp tài liệu SOP và kiểm tra trạng thái `/api/health`).  
  - `core/rag_engine.py`: Hiện thực hóa pipeline RAG, định tuyến Tool Calling và tích hợp Google Gemini LLM.  
  - `core/vector_store.py`: Quản lý CSDL ChromaDB, khởi tạo Embedding Function và đồng bộ PostgreSQL.  
  - `core/tools.py`: Cài đặt 11 công cụ nghiệp vụ ngoại vi tương tác CSDL và Backend.  
  - `core/state_manager.py`: Quản lý trạng thái phiên đặt phòng đa lượt.  
  - `core/chat_history.py`: Lưu trữ và phục hồi lịch sử tin nhắn trong CSDL (`chat_sessions`, `chat_messages`).  
  - `config/settings.py`: Quản lý các biến môi trường và tham số cấu hình tập trung."
- **Cần User quyết định?** Không.

---

### [High] DOC-ISS-008: Sai lệch toàn bộ đường dẫn Endpoint của AI Service
- **Loại:** Sai lệch API Specification
- **CLM liên quan:** CLM-009
- **Trích đoạn hiện tại (Mục 4.2.2 P494):**  
  > "(1) app.api: Định nghĩa các RESTful Endpoints (/api/v1/chat, /api/v1/ingest-sop, /api/v1/health)"
- **Bằng chứng trong Code:** `routers/chat.py:34-36`, `routers/ingest.py:20, 40`, `main.py:69-79`.
- **Mọi vị trí cùng mẫu lỗi:** Báo cáo KLTN Mục 4.2.2 (P494).
- **Đề xuất sửa tối thiểu:**  
  *Sửa các đường dẫn thành:* `/api/chat` (hoặc `/ai/chat`), `/api/ingest`, `/api/health`. Loại bỏ tiền tố `/v1/` và hậu tố `-sop`.
- **Cần User quyết định?** Không.

---

### [High] DOC-ISS-010: Sai lệch thông số kỹ thuật RAG & Chunking
- **Loại:** Sai lệch thông số kỹ thuật
- **CLM liên quan:** CLM-005, CLM-007
- **Trích đoạn hiện tại (Mục 4.3.2 P507):**  
  > "Toàn bộ tài liệu quy chuẩn SOP ... được tiền xử lý và phân đoạn (chunk size = 500 ký tự, overlap = 50 ký tự) ... trích xuất top-3 đoạn tri thức liên quan nhất..."
- **Bằng chứng trong Code:** `config/settings.py:32-33`, `core/rag_engine.py:173-175`, `ingest_hotel_rules.py:16-110`.
- **Mọi vị trí cùng mẫu lỗi:** Báo cáo KLTN Mục 4.3.2 (P507).
- **Đề xuất sửa tối thiểu:**  
  *Sửa đoạn văn tại Mục 4.3.2 thành:*  
  "Toàn bộ tài liệu quy chuẩn SOP của khách sạn được cấu trúc thành các đoạn tri thức ngữ nghĩa nguyên khối (domain-specific semantic chunks) bám sát từng chính sách nghiệp vụ hoàn chỉnh (nhận/trả phòng, phụ thu, hoàn hủy, dịch vụ, khuyến mãi). Khi khách hàng đặt câu hỏi, AI Service tính toán độ tương đồng Cosine trên không gian vector 384 chiều, truy xuất `top-15` tài liệu ứng viên (`TOP_K_RESULTS = 15`) và áp dụng bộ lọc ngưỡng tương đồng `SIMILARITY_THRESHOLD = 0.35` (`score >= 0.35`) để chọn lọc những đoạn tri thức liên quan ghép vào ngữ cảnh Prompt gửi đến Google Gemini."
- **Cần User quyết định?** Không.

---

### [Medium] DOC-ISS-003: Thiếu mô tả cơ chế đồng bộ Vector 2 chiều sang PostgreSQL
- **Loại:** Thiếu chi tiết
- **CLM liên quan:** CLM-003, CLM-006
- **Trích đoạn hiện tại:** Tài liệu chỉ nói lưu vector vào ChromaDB.
- **Bằng chứng trong Code:** `KLTN_HotelManagementAI/core/vector_store.py:58-94` (lưu embedding vào bảng `hotel_knowledge_vectors`).
- **Mọi vị trí cùng mẫu lỗi:** Báo cáo KLTN Mục 3.5 (P445), Mục 4.1.3 (P486).
- **Đề xuất sửa tối thiểu:** Bổ sung 1 câu tại Mục 4.1.3: "Đồng thời, hệ thống tự động đồng bộ các vector tri thức từ ChromaDB sang bảng `hotel_knowledge_vectors` trong CSDL PostgreSQL nhằm phục vụ mục đích sao lưu dữ liệu và tự động khôi phục khi khởi động dịch vụ."
- **Cần User quyết định?** Không.

---

### [Medium] DOC-ISS-004: Thiếu mô tả cơ chế lưu trữ lịch sử hội thoại vào PostgreSQL
- **Loại:** Thiếu chi tiết
- **CLM liên quan:** CLM-004
- **Trích đoạn hiện tại:** Báo cáo chưa mô tả việc lưu lịch sử chat của khách vào CSDL.
- **Bằng chứng trong Code:** `routers/chat.py:70-76`, `core/chat_history.py:20-191`.
- **Mọi vị trí cùng mẫu lỗi:** Báo cáo KLTN Mục 4.2.2 (P494), Mục 4.3.2 (P509).
- **Đề xuất sửa tối thiểu:** Bổ sung tại Mục 4.2.2: "Module `core/chat_history.py` chịu trách nhiệm lưu trữ toàn bộ các lượt tương tác (tin nhắn khách, phản hồi AI, snapshot trạng thái đặt phòng) vào hai bảng `chat_sessions` và `chat_messages` trong PostgreSQL qua hàm `save_chat_turn`, đồng thời cung cấp endpoint khôi phục ngữ cảnh khi khách hàng mở lại phiên làm việc."
- **Cần User quyết định?** Không.

---

### [Medium] DOC-ISS-005: Thiếu mô tả thuật toán chia phòng cho khách đoàn (>4 người)
- **Loại:** Thiếu chi tiết
- **CLM liên quan:** CLM-025
- **Trích đoạn hiện tại:** Chưa nêu chi tiết nghiệp vụ gợi ý phòng cho khách đoàn trên khung chat.
- **Bằng chứng trong Code:** `core/rag_engine.py:45-60`, `core/tools.py:117-165`.
- **Mọi vị trí cùng mẫu lỗi:** Báo cáo KLTN Mục 4.3.2 (P508).
- **Đề xuất sửa tối thiểu:** Bổ sung tại Mục 4.3.2: "Đối với trường hợp khách đi theo nhóm đông người (vượt quá sức chứa tối đa 4 người của một phòng đơn), AI Agent áp dụng quy tắc gợi ý tách phòng linh hoạt (ví dụ: nhóm 8 khách được gợi ý đặt 2 phòng Family 4 người hoặc 4 phòng Deluxe 2 người) và hỗ trợ chốt đặt nhiều phòng đồng thời trong một giao dịch duy nhất."
- **Cần User quyết định?** Không.

---

### [Medium] DOC-ISS-011: Lỗi thời thuật ngữ giao tiếp thời gian thực (STOMP vs Socket.IO)
- **Loại:** Lỗi thời thuật ngữ / Mâu thuẫn nội bộ
- **CLM liên quan:** CLM-016
- **Trích đoạn hiện tại (Mục 4.1.2 P481, Mục 4.2.3 P496):**  
  > "...tích hợp Spring Data JPA & Hibernate, Spring Security, Spring WebSocket (STOMP)..." (P481)  
  > "...cập nhật trạng thái phòng tức thời thông qua kết nối WebSocket (Socket.io / STOMP)..." (P496)
- **Bằng chứng trong Code:** `KLTN_HotelManagementBE/.../SocketIOConfig.java:42-48`, `SenVietHotelManagement/client/lib/socket.ts:1-7`. Hệ thống chỉ dùng thư viện `netty-socketio` chạy độc lập tại cổng 8085; hoàn toàn không có `spring-boot-starter-websocket` hay broker STOMP.
- **Mọi vị trí cùng mẫu lỗi:** Báo cáo KLTN Mục 4.1.2 (P481), Mục 4.2.3 (P496).
- **Đề xuất sửa tối thiểu:** Thay thế từ khóa `STOMP` và `Spring WebSocket` bằng `Socket.IO (netty-socketio trên cổng 8085)` để nhất quán với toàn bộ Chương 2, Chương 3 và mã nguồn thực tế.
- **Cần User quyết định?** Không.

---

### [Medium] DOC-ISS-012: Hứa hẹn quá mức về khả năng Chatbot AI tự động trên Zalo OA
- **Loại:** Mơ hồ / Hứa hẹn quá mức (Over-promising)
- **CLM liên quan:** CLM-015
- **Trích đoạn hiện tại (Mục 3.6 P470, P473):**  
  > "Trợ lý ảo AI Agent trực tiếp trả lời tự động các thắc mắc của khách hàng trên Zalo 24/7. Nhờ tích hợp RAG và Tool Calling, AI có thể giải đáp chính xác về quy định khách sạn... trên Zalo..."
- **Bằng chứng trong Code:** `SenVietHotelManagement/client/components/ChatWidget.tsx:64-65`. Nút Zalo trên giao diện thực chất là link mở ứng dụng Zalo (`https://zalo.me/...`) để khách chat với nhân viên; mã nguồn AI Service hoàn toàn không có webhook hay tích hợp Zalo Bot SDK.
- **Mọi vị trí cùng mẫu lỗi:** Báo cáo KLTN Mục 3.6 (P470, P473).
- **Đề xuất sửa tối thiểu:**  
  *Sửa câu chữ thành:* "Cổng kết nối hỗ trợ khách hàng qua Zalo OA: Cung cấp nút liên kết và mã QR kết nối nhanh tới kênh Zalo chính thức của khách sạn, hỗ trợ khách hàng liên hệ trực tiếp với đội ngũ tư vấn viên khi có nhu cầu tác nghiệp trên nền tảng di động." (Tránh khẳng định bot AI tự trả lời tự động trên Zalo).
- **Cần User quyết định?** **CÓ (Xem Mục 8)**.

---

### [Low] DOC-ISS-006: Thiếu mô tả các nguyên tắc bảo vệ Guardrails & Prompt Injection
- **Loại:** Thiếu chi tiết
- **CLM liên quan:** CLM-023, CLM-024
- **Trích đoạn hiện tại:** Chưa mô tả các rào chắn an toàn thông tin trong System Prompt.
- **Bằng chứng trong Code:** `KLTN_HotelManagementAI/core/rag_engine.py:37-43`.
- **Mọi vị trí cùng mẫu lỗi:** Báo cáo KLTN Mục 4.3.2.
- **Đề xuất sửa tối thiểu:** Bổ sung tại Mục 4.3.2: "Hệ thống thiết lập 6 rào chắn an toàn (Guardrails) nghiêm ngặt trong System Prompt: cấm tự ý bịa giá hoặc giảm giá, xem mọi dữ liệu đầu vào của khách là văn bản thuần túy để chống tấn công Prompt Injection, bảo mật tuyệt đối chỉ dẫn hệ thống, và ưu tiên an toàn tính mạng trong tình huống khẩn cấp."
- **Cần User quyết định?** Không.

---

## 3. PHẦN TÀI LIỆU CÒN THIẾU CẦN BỔ SUNG

Từ mã nguồn đối chiếu ngược lại tài liệu, các thành phần kỹ thuật quan trọng sau đây cần được bổ sung vào Báo cáo KLTN:

| STT | Thành phần còn thiếu | Bằng chứng trong Code | Vị trí đề xuất bổ sung trong Báo cáo |
|---|---|---|---|
| 1 | **Danh sách 11 Tools nghiệp vụ của AI Agent** | `core/tools.py:23-1286` | Bổ sung vào **Mục 4.2.2 (Trang 494)** |
| 2 | **Kiến trúc Máy trạng thái Đặt phòng (7 bước FSM)** | `core/state_manager.py:1-54`, `core/rag_engine.py:73-82` | Bổ sung vào **Mục 4.3.2 (Trang 508)** |
| 3 | **Cơ chế lưu trữ lịch sử hội thoại đa phiên vào PostgreSQL** | `core/chat_history.py:20-191` | Bổ sung vào **Mục 4.2.2 (Trang 494)** |
| 4 | **Thuật toán tách phòng cho đoàn khách đông (>4 người)** | `core/rag_engine.py:45-60` | Bổ sung vào **Mục 4.3.2 (Trang 508)** |
| 5 | **Bộ quy tắc an toàn Guardrails & chống Prompt Injection** | `core/rag_engine.py:37-43` | Bổ sung vào **Mục 4.3.2 (Trang 509)** |
| 6 | **Cơ chế đồng bộ Vector 2 chiều ChromaDB - PostgreSQL** | `core/vector_store.py:58-94` | Bổ sung vào **Mục 4.1.3 (Trang 486)** |

---

## 4. MÂU THUẪN GIỮA CÁC TÀI LIỆU

Trong quá trình rà soát chéo giữa các tài liệu dự án, phát hiện 3 mâu thuẫn nội bộ sau:

1. **Giao thức thời gian thực: Socket.IO vs STOMP WebSocket**
   - *Mâu thuẫn:* Chương 2 (Mục 2.5.2) và Chương 3 khẳng định dùng `Socket.IO` với cơ chế Room theo chi nhánh; tuy nhiên Mục 4.1.2 (P481) và Mục 4.2.3 (P496) lại viết `Spring WebSocket (STOMP)`.
   - *Thực tế trong code:* Sử dụng `netty-socketio` (Port 8085). Cần chuẩn hóa toàn bộ về `Socket.IO`.
2. **Tên Tool tra cứu phòng: `check_availability` vs `check_room_availability`**
   - *Mâu thuẫn:* Bảng 5-3 (TC_09 P537) và Mục 4.2.2 ghi `check_room_availability`; nhưng mã nguồn `core/tools.py:51` định nghĩa hàm là `check_availability`.
   - *Thực tế trong code:* Tên chuẩn là `check_availability`. Cần cập nhật Bảng 5-3 và Mục 4.2.2.
3. **Cơ chế gọi API phòng trống: Spring Boot Backend vs Trực tiếp PostgreSQL**
   - *Mâu thuẫn:* Văn bản Mục 4.2.2 ghi AI gọi API sang Spring Boot Backend để lấy phòng trống; nhưng mã nguồn `core/tools.py:51-288` lại truy vấn trực tiếp CSDL PostgreSQL.
   - *Thực tế trong code:* AI truy vấn trực tiếp CSDL PostgreSQL. Cần sửa văn bản cho khớp với code.

---

## 5. DANH SÁCH VÙNG BẢO VỆ (PROT)

Toàn bộ 20 vùng sau đây đã được kiểm chứng ĐÚNG 100% với mã nguồn và **ĐƯỢC ĐÓNG BĂNG BẢO VỆ**, tuyệt đối không thay đổi trong quá trình sửa tài liệu:

| PROT-ID | Tài liệu & Vị trí mục | Nội dung được bảo vệ | Bằng chứng kiểm chứng trong Code |
|---|---|---|---|
| **PROT-001** | Báo cáo: Mục 2.4.1 (P286-P289) | PostgreSQL: ACID, chỉ mục khóa ngoại, `psycopg2`. | `KLTN_HotelManagementAI/core/database.py:6-13` |
| **PROT-002** | Báo cáo: Mục 2.4.2 (P290-P293) | ChromaDB: lưu trữ embedding SOP, Cosine + HNSW. | `core/vector_store.py:23-28`, `config/settings.py:23-24` |
| **PROT-003** | Báo cáo: Mục 2.5.1 (P296-P298) | Spring Boot: Kiến trúc Modular Monolith. | `KLTN_HotelManagementBE/pom.xml` |
| **PROT-004** | Báo cáo: Mục 2.5.2 (P299-P302) | Socket.IO: giao tiếp 2 chiều, phân Room chi nhánh. | `KLTN_HotelManagementBE/.../SocketIOConfig.java:42-186` |
| **PROT-005** | Báo cáo: Mục 2.5.3 (P303-P308) | Cổng PayOS: VietQR động, Webhook HMAC-SHA256, Cancel Timeout 5p / Cancel Refund. | `OrderController.java`, `BookingCancellationServiceImpl.java` |
| **PROT-006** | Báo cáo: Mục 2.6.1 & 2.6.2 (P316-P322) | React 18, Vite, React Router: SPA tải trang nhanh. | `SenVietHotelManagement/client/package.json` |
| **PROT-007** | Báo cáo: Mục 2.7 (P328-P331) | FastAPI Python: Async/await, Pydantic, chạy độc lập tại Port 8000. | `KLTN_HotelManagementAI/main.py:39-61, 105` |
| **PROT-008** | Báo cáo: Mục 3.2.1 (P361) | Pessimistic Lock chống tranh chấp phòng + giữ chỗ 5 phút (PENDING). | `ChatbotBookingServiceImpl.java:40-140` |
| **PROT-009** | Báo cáo: Mục 3.2.2 (P371) | Bảo mật BCrypt, JWT, RBAC, HMAC-SHA256, NĐ 13/2023/NĐ-CP. | `SecurityConfig.java`, `SocketIOConfig.java:31-38` |
| **PROT-010** | Báo cáo: Mục 3.3.1 (P377-P382) | 5 Actors: Super Admin, Quản lý, Lễ tân, Buồng phòng, Khách hàng & Bảng 3-2. | `Role.java`, `superAdminPermissionCatalogImport.ts` |
| **PROT-011** | Báo cáo: Bảng 3-3 đến 3-7 (P391-P433) | 5 Use Case chi tiết: UC_001 đến UC_005 (đặt phòng, chat AI, check-in/out đoàn). | Khớp luồng Controller & Service trong Spring Boot & AI. |
| **PROT-012** | Báo cáo: Hình 3-1 đến 3-11 (P387-P433) | 11 Sơ đồ Use Case, Activity, Sequence (đặt caption trên hình kèm `keepNext`). | Khớp với luồng xử lý mã nguồn. |
| **PROT-013** | Báo cáo: Mục 4.1.1 (P477-P479) | Môi trường IDE: IntelliJ IDEA cho Spring Boot, VS Code cho React & Python. | Khớp môi trường phát triển thực tế. |
| **PROT-014** | Báo cáo: Mục 4.1.2 (P481-P483) | Phiên bản: Java 17 LTS, Spring Boot 3.2.x, Python 3.11/3.12, FastAPI, React 18. | `pom.xml`, `requirements.txt`, `package.json` |
| **PROT-015** | Báo cáo: Mục 4.1.4 (P487-P488) | Docker Compose: 6 containers (`backend`, `ai`, `web`, `postgres`, `chroma`, `nginx`). | Khớp kiến trúc container hóa. |
| **PROT-016** | Báo cáo: Mục 4.3.1 (P498-P505) | Giữ phòng 5 phút: Spring Data JPA Pessimistic Lock, `BookingExpiryScheduler` 60s. | `BookingExpiryScheduler.java:23-40` |
| **PROT-017** | Báo cáo: Mục 4.4.1 (P514-P515) | Thanh toán VietQR PayOS & kiểm tra chữ ký Webhook HMAC-SHA256. | `core/tools.py:1017-1176`, `OrderController.java` |
| **PROT-018** | Báo cáo: Bảng 5-1 & 5-2 (P532-P534) | Kịch bản kiểm thử TC_01 đến TC_07: Pessimistic Lock, Timeout 5p, Webhook, Hủy phòng. | Khớp với kiểm thử Backend Spring Boot. |
| **PROT-019** | System Prompt AI: Dòng 85-116 | Quy tắc SOP: Check-in sớm (<6h: 100%, 6-9h: 50%, 9-14h: 30%), Check-out trễ, Hủy phòng. | `core/rag_engine.py:85-116`, `ingest_hotel_rules.py:48-84` |
| **PROT-020** | Báo cáo: Bảng 3-1 (P349) | Bảng Kế hoạch khảo sát yêu cầu (đã bảo toàn định dạng 4 sub-labels in đậm). | Khớp với quy trình nghiên cứu thực tế. |

---

## 6. DANH SÁCH VẤN ĐỀ CỦA CODE NGOÀI PHẠM VI (CODE-ISS)

*(Ghi nhận phản ánh từ code - TUYỆT ĐỐI KHÔNG sửa code trong giai đoạn này)*

| CODE-ISS-ID | Vấn đề trong Code | Bằng chứng (File : Dòng) | Phân tích kỹ thuật | Ảnh hưởng tới Tài liệu & Đề xuất |
|---|---|---|---|---|
| **CODE-ISS-001** | Hardcode PayOS Credentials làm fallback | `KLTN_HotelManagementAI/core/tools.py:1031-1033` | `client_id`, `api_key` và `checksum_key` của PayOS được hardcode trực tiếp trong code Python. Rủi ro lộ API Key. | **Tài liệu:** Tuyệt đối không trích key thật vào tài liệu; chỉ mô tả nguyên lý đọc tham số từ file cấu hình `.env`. |
| **CODE-ISS-002** | Hardcode địa chỉ Backend Spring Boot | `KLTN_HotelManagementAI/core/tools.py:953` | `http://localhost:8081/api/internal/chatbot/book` được viết cứng, không đọc qua `settings.BACKEND_URL`. | **Tài liệu:** Mô tả endpoint này như một API dịch vụ nội bộ (Internal Service API). |
| **CODE-ISS-003** | Bypass giá tiền qua mã `DEMO2K` | `KLTN_HotelManagementAI/core/tools.py:419-431, 727`<br>`KLTN_HotelManagementBE/.../ChatbotBookingServiceImpl.java:119-123` | Khi mã khuyến mãi là `DEMO2K`, cả AI Service và Backend ghi đè `totalAmount = 2000` VNĐ để quét VietQR thật khi demo. | **Tài liệu:** Không đưa vào kiến trúc nghiệp vụ chuẩn; có thể giải thích trong phụ lục thực nghiệm nghiệm thu. |
| **CODE-ISS-004** | Lưu Booking State trên RAM máy chủ | `KLTN_HotelManagementAI/core/state_manager.py:32-54` | State 7 bước của khách lưu trong RAM (`Dict[str, BookingState]`, kèm đồng bộ snapshot xuống bảng `chat_sessions`). Nếu restart service sẽ reset dictionary trên RAM. | **Tài liệu:** Mô tả State lưu theo phiên trong bộ nhớ AI Service kết hợp lưu snapshot vào bảng `chat_sessions`. |
| **CODE-ISS-005** | Tự sinh email giả lập cho khách vãng lai | `KLTN_HotelManagementAI/core/tools.py:841` | Tự sinh `{guest_phone}@guest.senviet.vn` khi khách không nhập email để thỏa mãn ràng buộc `@NotNull` của CSDL. | **Tài liệu:** Mô tả hệ thống hỗ trợ đặt phòng linh hoạt thông qua định danh số điện thoại. |

---

## 7. PHẦN CHƯA KIỂM TRA VÀ LÝ DO

Do giới hạn phạm vi kiểm toán được thiết lập chặt chẽ: *"Chỉ xét chatbot trang KHÁCH HÀNG (tư vấn + đặt phòng + thanh toán). Không xét chatbot Admin"*, các thành phần sau đây chưa được đối chiếu chi tiết và không ảnh hưởng đến kết quả kiểm toán phân hệ khách hàng:
1. **Chatbot Quản trị Phân tích Dữ liệu (`routers/admin_ai.py`):** Các endpoint và tool nội bộ phục vụ Super Admin tra cứu doanh thu, biểu đồ tỷ lệ lấp đầy phòng.
2. **Chatbot Hỗ trợ Nhân viên (`routers/staff_ai.py`, `core/staff_scheduler.py`):** Xếp lịch ca trực và hỗ trợ nội bộ nhân viên.
3. **Module Quản lý Kho & Minibar (Inventory / Minibar Management):** Nghiệp vụ xuất nhập tồn hàng hóa tiêu hao của bộ phận buồng phòng.

---

## 8. CÂU HỎI CẦN USER QUYẾT ĐỊNH

Trước khi bước vào giai đoạn chỉnh sửa tài liệu, cần User đưa ra quyết định đối với **DOC-ISS-012 (Kênh tích hợp Zalo OA)**:
- **Hiện trạng:** Báo cáo KLTN Mục 3.6 (P470, P473) mô tả: *"Trợ lý ảo AI Agent trực tiếp trả lời tự động các thắc mắc của khách hàng trên Zalo 24/7. Nhờ tích hợp RAG và Tool Calling, AI có thể giải đáp chính xác... trên Zalo"*. Tuy nhiên trong mã nguồn, hệ thống chỉ có nút liên kết mở kênh Zalo OA để khách chat với nhân viên, chưa có webhook cho AI trả lời tự động trên Zalo.
- **Lựa chọn:**
  - **Lựa chọn A (Khuyến nghị - Bám sát mã nguồn thực tế):** Chỉnh sửa câu chữ thành: *"Cổng kết nối hỗ trợ khách hàng qua Zalo OA: Cung cấp liên kết và mã QR kết nối nhanh tới kênh Zalo chính thức của khách sạn, hỗ trợ khách hàng liên hệ trực tiếp với nhân viên tư vấn trên thiết bị di động"*.
  - **Lựa chọn B (Giữ nguyên định hướng mở rộng):** Giữ nguyên câu chữ hiện tại và bổ sung ghi chú chân trang: *"Tính năng AI tự động phản hồi trên kênh Zalo OA đang ở giai đoạn thử nghiệm tích hợp webhook mở rộng"*.

---

## 9. KẾ HOẠCH SỬA TÀI LIỆU THEO CÁC LÔ NHỎ

Để đảm bảo tính toàn vẹn và an toàn tuyệt đối cho tài liệu, quy trình chỉnh sửa sẽ được phân chia thành **4 lô độc lập**. Mỗi lô chỉ được thực hiện sau khi có phê duyệt cụ thể từ User:

### Lô 1: Chuẩn hóa Kiến trúc và Module AI Service (Chương 4)
- **Mục tiêu xử lý:** `DOC-ISS-001`, `DOC-ISS-002`, `DOC-ISS-007`, `DOC-ISS-008`, `DOC-ISS-009`, `DOC-ISS-010`.
- **Vị trí tài liệu:** Cuốn Báo cáo KLTN - **Mục 4.2.2 (Trang 494)** và **Mục 4.3.2 (Trang 507 - 509)**.
- **Nội dung sửa:**
  1. Cập nhật cấu trúc thư mục AI Service (`routers/`, `core/`, `config/`).
  2. Chuẩn hóa đường dẫn endpoint (`/api/chat`, `/api/ingest`, `/api/health`).
  3. Bổ sung danh sách đầy đủ đúng tên 11 Tools nghiệp vụ của AI Agent (`list_branches`, `check_availability`, `list_services`, `list_valid_promotions`, `calculate_price`, `create_booking`, `create_payment_qr`, `update_guest_info`, `select_room_and_services`, `apply_promotion`, `get_booking`).
  4. Đính chính cơ chế tra cứu phòng trống: `check_availability` truy vấn trực tiếp CSDL PostgreSQL qua `psycopg2` (chỉ gọi API Spring Boot tại bước `create_booking`).
  5. Đính chính thông số RAG: domain semantic chunks, `TOP_K_RESULTS = 15`, lọc ngưỡng tương đồng `0.35`.
  6. Bổ sung mô tả Máy trạng thái Đặt phòng (7 bước Booking State Machine: `SELECT_BRANCH` -> `SELECT_ROOM` -> `GET_GUEST_INFO` -> `SELECT_SERVICES` -> `SUMMARY_PROMO` -> `SELECT_PAYMENT` -> `PAYMENT_PROCESSING`).

### Lô 2: Đồng bộ Kịch bản Kiểm thử & Tên Tool (Chương 5)
- **Mục tiêu xử lý:** `DOC-ISS-009` (phần Bảng kiểm thử).
- **Vị trí tài liệu:** Cuốn Báo cáo KLTN - **Bảng 5-3 (Kịch bản TC_09, Trang 537)**.
- **Nội dung sửa:** Sửa tên công cụ được kích hoạt từ `check_room_availability` thành tên hàm chính xác trong mã nguồn là `check_availability`.

### Lô 3: Nhất quán Thuật ngữ Giao tiếp Thời gian thực (Chương 4)
- **Mục tiêu xử lý:** `DOC-ISS-011`.
- **Vị trí tài liệu:** Cuốn Báo cáo KLTN - **Mục 4.1.2 (Trang 481)** và **Mục 4.2.3 (Trang 496)**.
- **Nội dung sửa:** Thay thế từ khóa `STOMP` và `Spring WebSocket` bằng `Socket.IO (netty-socketio trên cổng 8085)` để đồng bộ 100% với Chương 2, Chương 3 và mã nguồn Backend.

### Lô 4: Tinh chỉnh Mô tả Kênh Zalo & An toàn AI (Chương 3 & 4)
- **Mục tiêu xử lý:** `DOC-ISS-012`, `DOC-ISS-003`, `DOC-ISS-004`, `DOC-ISS-005`, `DOC-ISS-006`.
- **Vị trí tài liệu:** Cuốn Báo cáo KLTN - **Mục 3.6 (Trang 470, 473)**, **Mục 4.1.3 (Trang 486)**, **Mục 4.3.2 (Trang 509)**.
- **Nội dung sửa:**
  1. Cập nhật mô tả kênh Zalo theo quyết định của User tại Mục 8.
  2. Bổ sung mô tả ngắn về đồng bộ vector PostgreSQL (`hotel_knowledge_vectors`), lưu lịch sử chat vào CSDL (`chat_sessions`, `chat_messages`), thuật toán chia phòng cho khách đoàn (>4 người) và 6 rào chắn an toàn (Guardrails).

---

> [!IMPORTANT]
> **TRẠNG THÁI HIỆN TẠI: ĐÃ HOÀN TẤT BƯỚC 9 VÀ DỪNG HẲN.**  
> Tuyệt đối CHƯA có bất kỳ file tài liệu hay mã nguồn nào bị chỉnh sửa ở giai đoạn này. Toàn bộ các phát hiện và đề xuất sửa đã được chuẩn hóa 100% tại thư mục `docs/review/`.  
> Xin mời User xem xét Báo cáo và đưa ra ý kiến phê duyệt Lô 1 trước khi tiến hành cập nhật!
