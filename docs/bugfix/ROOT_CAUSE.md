# Phân tích nguyên nhân gốc (Giai đoạn 0 & 1) — Lỗi Chatbot Đặt Phòng Khách Hàng

- **Phạm vi:** Chỉ Chatbot trang khách hàng (`SenViet_AI_Service` + hiển thị thẻ chat trên `SenViet_Customer_FE`). Không đụng tới Chatbot Admin (`routers/admin_ai.py`).
- **Mốc mã nguồn phân tích:** Clean `HEAD` (`SenViet_AI_Service` commit `bac1d49` trên nhánh `AI`; `SenViet_Customer_FE` commit `41a00f1` trên nhánh `feature/hieu-checkout-payment-invoice`; `KLTN_HotelManagementBE` commit `4378b94` trên nhánh `hieu`). *(Các bản sửa nhanh chưa commit trước đó đã được lưu an toàn bằng `git stash push -m "pre-stage0-quickfixes"` để tái hiện đúng nguyên trạng lỗi.)*
- **Ngày hệ thống giả lập:** `2026-12-21` (`AI_FROZEN_DATE=2026-12-21`).

---

## 1. Kết quả Giai đoạn 0 — Tái hiện tự động (chưa sửa code)

- **File test tái hiện:** `tests/test_repro_multi_room_bug.py`
- **Đường gọi:** `POST /api/chat` qua `httpx.AsyncClient(transport=ASGITransport(app=app))` (không gọi tắt hàm nội bộ), mock kết nối DB trả đúng dữ liệu kịch bản: chi nhánh An Giang (`hotelId=1`), `STANDARD` còn 3 phòng (`base_price=240000`, `standard_capacity=1`, `max_extra_guests=1`, `room_area=45`), `FAMILY` còn 4 phòng (`base_price=840000`, `standard_capacity=4`, `max_extra_guests=4`, `room_area=100`), user đã đăng nhập `Hiếu`, tin nhắn `"tôi muốn đặt 5 phòng tiêu chuẩn ở an Giang"`.
- **Kết quả chạy (`python -m unittest tests/test_repro_multi_room_bug.py -v`):** **FAIL** (tái hiện thành công lỗi trên clean `HEAD`).

### Đầu ra thực tế của bot trong lần chạy tái hiện
- **Reply thực tế (734 ký tự):**
  > Dạ, em xin lỗi anh/chị Hiếu vì hiện tại chi nhánh An Giang đang có 3 phòng STANDARD trống, nên hệ thống chưa thể đáp ứng ngay yêu cầu đặt 5 phòng STANDARD cùng lúc ạ.
  > Tuy nhiên, Sen Việt Luxury An Giang có sẵn các phương án linh hoạt khác rất phù hợp để anh/chị lựa chọn:
  > 1. **Phòng FAMILY** (Sức chứa tiêu chuẩn 4 khách, tối đa 8 khách/phòng, diện tích 100m²): Giá **840.000 VNĐ/đêm** (Hiện chi nhánh còn trống 4 phòng).
  > 2. **Phòng STANDARD** (Sức chứa tiêu chuẩn 1 khách, tối đa 2 khách/phòng, diện tích 45m²): Giá **240.000 VNĐ/đêm** (Hiện chi nhánh còn trống 3 phòng).
  > Anh/chị có muốn điều chỉnh số lượng phòng STANDARD (ví dụ đặt 3 phòng STANDARD) hoặc kết hợp thêm phòng FAMILY để đoàn mình nghỉ ngơi thoải mái nhất không ạ?
- **Quick Replies thực tế:** `["Đặt 3 phòng STANDARD", "Đặt phòng FAMILY", "Tư vấn phương án khác"]`
- **State thực tế (trích yếu):**
  - `branch.id = 1.0` (float), `guests = {"adults": 2.0, "children": 0.0}` (float, tự bịa 2 khách dù khách chưa nói số người)
  - `roomQty = 1` (không ghi nhận `5 phòng`)
  - `checkIn = "2026-12-22"`, `checkOut = "2026-12-23"` (tự điền ngày dù khách chưa nói ngày)
  - `cardAction = "SHOW_ROOM_OPTIONS"`, `availableRooms` chứa cả `FAMILY` (`recommended: true`, đứng đầu) và `STANDARD` (`availableQty: 3`, `isAvailable: true` -> FE vẫn hiện nút **"Đặt ngay"** dù khách cần 5 phòng)
  - Log Pydantic cảnh báo trực tiếp: `PydanticSerializationUnexpectedValue(Expected int ... field_name='guests', input_value=2.0, input_type=float)`.

### Giải thích sai khác giữa lần chạy tái hiện (nhánh `adults=2.0`) và ảnh chụp thực tế (nhánh `adults=5.0`)
Vì `check_availability(branch_id, check_in, check_out, adults, children=0)` (`core/tools.py:108`) **không có tham số `room_qty`** và chỉ có tham số bắt buộc `adults`, nên mỗi lần gọi Gemini sẽ không tất định (non-deterministic):
- **Khi Gemini gán `"5 phòng"` vào `adults=5.0`** (như ảnh chụp thực tế trên Vercel): code rẽ vào nhánh `if adults > 4:` (`core/tools.py:217-382`), kích hoạt đồng loạt **tất cả 9 triệu chứng 1–9** (`5.0 phòng cho 5.0 người`, `2.0 phòng cho 5.0 người`, `"1 phòng đơn (hạng FAMILY)"`, `"Đặt 2 phòng FAMILY"`, chỉ đọc `standard_capacity` bỏ qua `max_extra_guests`, thẻ STANDARD vẫn hiện nút đặt dù `hasEnoughRooms: False`).
- **Khi Gemini tự bịa `adults=2.0`** (như lần chạy test vừa rồi): code rẽ vào nhánh `adults <= 4` (`core/tools.py:390-558`), vẫn tái hiện rõ **S1** (bỏ rơi `roomQty=5`, tự bịa `adults=2.0`), **S2** (tự điền ngày `2026-12-22 → 2026-12-23`), **S3** (đưa `FAMILY` lên đầu + nút nhanh `"Đặt phòng FAMILY"`), **S4** (hiện thẻ đặt `STANDARD` dù `3 < 5`), **S5** (Pydantic cảnh báo `1.0`, `2.0` dạng `float`), và **S9** (reply 734 ký tự lặp lại nội dung thẻ).

### Mốc kiểm thử hiện có trước khi sửa (Baseline — Luật cứng #5)
- `SenViet_AI_Service`:
  - `tests/test_repro_multi_room_bug.py`: **0/1 Pass (1 Fail)** — tái hiện bug.
  - `tests/test_customer_chatbot.py`: 188 kịch bản live Gemini (không chạy trực tiếp trong Giai đoạn 0 để tránh tốn quota; sẽ đối chiếu chọn lọc/chạy theo yêu cầu ở Giai đoạn 3).
  - `tests/test_staff_scheduler.py`: kịch bản Staff AI (ngoài phạm vi chatbot khách hàng).
- `SenViet_Customer_FE`:
  - `npm test` (Vitest v4.1.11 trên Node v26.14.0): 3/3 file test hiện có (`bookings.spec.ts`, `refundValidation.spec.ts`, `utils.spec.ts`) lỗi môi trường sẵn có `TypeError: Cannot read properties of undefined (reading 'config')` khi load Vite config — không liên quan code đang phân tích (ghi nhận làm mốc).

---

## 2. Bảng phân tích nguyên nhân gốc cho 9 triệu chứng (Giai đoạn 1)

| # | Triệu chứng quan sát | File : Dòng | Cơ chế gây lỗi | Chịu trách nhiệm |
|---|---|---|---|---|
| **1** | Hiểu `"5 phòng"` thành `"đoàn 5 khách"` (nhầm số phòng với số người) | `SenViet_AI_Service/core/tools.py:108`<br>`SenViet_AI_Service/core/rag_engine.py:110-114`<br>`SenViet_AI_Service/core/state_manager.py:11,13` | Tool `check_availability(branch_id, check_in, check_out, adults, children=0)` **không có tham số `room_qty`**, bắt buộc phải truyền `adults`. Prompt không phân biệt `roomQty` vs `guests`, nên LLM nhét số `5` vào `adults=5` (hoặc tự bịa `adults=2` và bỏ rơi `roomQty=5`). | **Backend (thiết kế tool) + LLM** |
| **2** | Tự điền ngày `21/12/2026 → 22/12/2026` (hoặc `22/12 → 23/12`) dù khách chưa nói ngày | `SenViet_AI_Service/core/tools.py:108,314,318,497,501`<br>`SenViet_AI_Service/core/rag_engine.py:110-112,285-286` | `check_availability` bắt buộc tham số `check_in`, `check_out`; prompt Bước 1 (`rag_engine.py:110-112`) bảo LLM gọi `check_availability()` ngay khi khách muốn đặt phòng mà **không có luật cấm đoán ngày khi khách chưa cung cấp**. LLM tự lấy `today_date` ở dòng 286 điền vào, rồi tool ghi thẳng vào `state.checkIn`/`state.checkOut`. | **Backend (thiếu guard thiếu ngày) + LLM** |
| **3** | Bỏ qua hạng `STANDARD` khách chọn, gợi ý `FAMILY` và tạo nút nhanh `"Đặt 2 phòng FAMILY"` | `SenViet_AI_Service/core/tools.py:221,358,378,474-479`<br>`SenViet_AI_Service/core/rag_engine.py:80-90`<br>`SenViet_AI_Service/core/bot_settings.py:230-232,248-252` | (a) Nhánh `adults > 4` (`tools.py:221`) `ORDER BY standard_capacity DESC` đẩy `FAMILY` lên đầu; `tools.py:378` (`guidance`) **ép cứng LLM** đề xuất `"Phương án 1: Đặt ... phòng Family"`.<br>(b) Nhánh `adults <= 4` (`tools.py:474-479`) xếp `recommended=True` (`FAMILY`, sức chứa 4 >= 2) lên trước `STANDARD` (`fitsWithExtra=True`).<br>(c) `bot_settings.py:230-232` cho LLM tự sinh `[CHIPS: ...]` mà không kiểm tra ràng buộc hạng phòng khách chọn. | **Backend (ranking + guidance) + LLM** |
| **4** | Thẻ ghi `"Phòng STANDARD (Cần 5.0 phòng cho 5.0 người)"` kèm nút **"Đặt ngay"** dù chỉ còn 3 phòng | `SenViet_AI_Service/core/tools.py:296,330,510`<br>`SenViet_Customer_FE/client/components/ChatWidget.tsx:4223-4229,5018-5045`<br>`SenViet_Customer_FE/client/pages/AiChatPage.tsx:925-932,1182-1192` | `tools.py:296` đã tính `"hasEnoughRooms": avail_qty >= needed_qty` (`False` vì `3 < 5`), nhưng dòng `330` chỉ lọc `if r["availableQty"] > 0` (**không lọc `hasEnoughRooms`**)! Nhánh `<= 4` (`tools.py:510`) cũng chỉ lọc `availableQty > 0`. Phía FE `ChatWidget.tsx:4225-4229` chỉ lọc `availableQty > 0 && isAvailable !== false`, còn `AiChatPage.tsx:927` **không lọc gì cả** — vẫn render nút `"Đặt ngay"`. | **Backend + Frontend** |
| **5** | Số hiển thị dạng số thực: `"Cần 2.0 phòng cho 5.0 người"`, `"Cần 5.0 phòng cho 5.0 người"` | `SenViet_AI_Service/core/tools.py:108,257-261,278,290,322,378`<br>*(Pydantic warning ở Stage 0)* | SDK `google-generativeai` parse mọi số từ Gemini FunctionCall protobuf `Struct` thành `float` (`adults=5.0`, `branch_id=1.0`). `tools.py:108` không ép `int(adults)`. Ở `tools.py:261`: `(5.0 + 1 - 1) // 1` trả về **`5.0` (kiểu `float` trong Python!)** -> `f"Phòng {rtype} (Cần {needed_qty} phòng cho {adults} người)"` (`tools.py:278`) sinh ra `"5.0 phòng cho 5.0 người"` và `"2.0 phòng cho 5.0 người"`. | **Backend** |
| **6** | Ghi `"Tổng giá: 840,000 VNĐ/đêm"` cho 1 phòng FAMILY trong khi đề xuất 2 phòng; nhầm giá/đêm với tổng tiền | `SenViet_AI_Service/core/tools.py:271-272,284-286,292`<br>`SenViet_AI_Service/core/rag_engine.py:77,113` | `tools.py:284-292` trả về cả `pricePerNight` (`840000`), `priceBreakdown` (`"840.000 VNĐ/đêm"`), và `totalPricePerNight` (`1680000`), nhưng `rag_engine.py:77,113` hướng dẫn LLM *"chỉ ghi tổng giá phòng/đêm (`pricePerNight`)"* — dùng cụm từ **"tổng giá phòng/đêm"** dễ gây nhầm lẫn khiến LLM viết `"Tổng giá: 840,000 VNĐ/đêm"` (đơn giá 1 phòng/đêm) dù đang đề xuất 2 phòng, và không tách rõ `giá/phòng/đêm` với `tổng tiền cho N phòng × M đêm`. | **Backend (prompt/label) + LLM** |
| **7** | Tự bịa mô tả: `"1 phòng đơn (hạng FAMILY)"`, `"Hạng phòng tiêu chuẩn cho nhóm lớn"` | `SenViet_AI_Service/core/tools.py:358,378`<br>`SenViet_AI_Service/core/rag_engine.py:80,83`<br>DB `branch_room_policies` không có cột mô tả trả ra tool | (a) Cụm `"1 phòng đơn (hạng FAMILY)"` **do chính Backend hardcode** tại `tools.py:358` (`"vượt quá sức chứa tối đa của 1 phòng đơn (hạng FAMILY chứa tối đa 4 người)"`) và `tools.py:378`, lặp lại ở `rag_engine.py:80,83`.<br>(b) Cụm `"Hạng phòng tiêu chuẩn cho nhóm lớn"` do **LLM tự sáng tác** vì tool `check_availability` không trả về tên/mô tả chuẩn từ DB và prompt chưa cấm LLM tự bịa mô tả hạng phòng. | **Backend (`tools.py:358,378`) + LLM** |
| **8** | Sức chứa bot nói (`Tiêu chuẩn 1 người/phòng`, `Family 4 người/phòng`) không khớp trang chi tiết (`1 Người lớn · 1 Trẻ em`, `4 Người lớn · 4 Trẻ em`) | `KLTN_HotelManagementBE/.../BranchRoomPolicy.java:59-65,78-80`<br>`SenViet_Customer_FE/client/services/roomApi.ts:385-395`<br>`SenViet_Customer_FE/client/pages/HotelDetails.tsx:2369-2371`<br>`SenViet_AI_Service/core/tools.py:221,288,392,465-466` | **Lệch ở cả 2 đầu:**<br>1) DB/BE chỉ có `standard_capacity` (số khách tiêu chuẩn không phụ thu) và `max_extra_guests` (số khách phụ thu tối đa), tổng `maxCapacity = standardCapacity + maxExtraGuests`. Không có cột `maxAdults`/`maxChildren`.<br>2) `roomApi.ts:389-391` gán nhầm `capacity.adults = standardCapacity` và **`capacity.children = maxExtraGuests`**, rồi `HotelDetails.tsx:2371` in thành `"{adults} Người lớn · {children} Trẻ em"`.<br>3) `tools.py:221` (nhánh `adults > 4`) chỉ `SELECT standard_capacity` (bỏ quên `max_extra_guests`), nên bot chỉ nói `"1 người/phòng"` và `"4 người/phòng"`. | **Frontend (`roomApi.ts`/`HotelDetails.tsx`) + Backend (`tools.py:221`)** |
| **9** | Câu trả lời dài, lặp lại nội dung đã có trong thẻ | `SenViet_AI_Service/core/rag_engine.py:47`<br>`SenViet_AI_Service/core/bot_settings.py:26-30,224-228` | `rag_engine.py:47` bắt buộc LLM *"liệt kê ĐẦY ĐỦ 100% tất cả các mục từ kết quả tool trả về (kèm giá, sức chứa...)"* ngay cả khi thẻ UI `SHOW_ROOM_OPTIONS` đã hiển thị danh sách phòng bên dưới, cộng thêm `bot_settings.py:26-29` yêu cầu giải thích lý do từng phòng -> tạo đoạn văn dài (700+ ký tự) lặp lại toàn bộ nội dung thẻ. | **Backend (prompt) + LLM** |

---

## 3. Nguồn sự thật duy nhất (Single Source of Truth) cho sức chứa

| Lớp hệ thống | File : Dòng | Trường dữ liệu sử dụng | Ý nghĩa / Hiển thị thực tế (với STANDARD `1/1`, FAMILY `4/4`) |
|---|---|---|---|
| **PostgreSQL & Spring Boot BE** *(Nguồn sự thật gốc)* | `BranchRoomPolicy.java:59-65,78-80`<br>`RoomPricingCalculator.java:28-36`<br>`BookingServiceManagementServiceImpl.java:1384-1398` | `standard_capacity` (không phụ thu)<br>`max_extra_guests` (phụ thu thêm tối đa)<br>`getMaxCapacity() = standardCapacity + maxExtraGuests` | STANDARD: chuẩn `1` khách, phụ thu tối đa `1` khách (tổng tối đa `2` khách).<br>FAMILY: chuẩn `4` khách, phụ thu tối đa `4` khách (tổng tối đa `8` khách).<br>**Không có trường `maxAdults` / `maxChildren` trong DB.** |
| **Customer FE — Trang danh sách phòng** | `SenViet_Customer_FE/client/pages/HotelRooms.tsx:157,587-590` | `room.standardCapacity`, `room.maxExtraGuests` | Hiển thị đúng ngữ nghĩa DB: `"Chuẩn 1 người (thêm tối đa 1)"` / `"Chuẩn 4 người (thêm tối đa 4)"`. |
| **Customer FE — Trang chi tiết khách sạn** | `SenViet_Customer_FE/client/services/roomApi.ts:385-395`<br>`SenViet_Customer_FE/client/pages/HotelDetails.tsx:2369-2371` | Map `capacity.adults = standardCapacity`, `capacity.children = maxExtraGuests` | **Hiển thị lệch ngữ nghĩa DB:** `"1 Người lớn · 1 Trẻ em"`, `"4 Người lớn · 4 Trẻ em"` (gán nhầm `maxExtraGuests` thành `"Trẻ em"`). |
| **AI Service — Nhánh `adults > 4`** | `SenViet_AI_Service/core/tools.py:221,288` | Chỉ query `standard_capacity` | Bỏ sót `max_extra_guests` -> bot nói `"1 người/phòng"`, `"4 người/phòng"`. |
| **AI Service — Nhánh `adults <= 4`** | `SenViet_AI_Service/core/tools.py:392,437-440,465-466` | Query `standard_capacity`, `max_extra_guests`, tính `maxCapacity = std_cap + extra_cap` | Trả về `"chuẩn 1, tối đa 2 khách"` và `"chuẩn 4, tối đa 8 khách"` (khớp DB & `HotelRooms.tsx`, nhưng khác cách ghi `"Người lớn · Trẻ em"` của `HotelDetails.tsx`). |

> **⚠️ MÂU THUẪN CẦN BẠN QUYẾT ĐỊNH (Luật cứng #7 & Quy tắc f):**
> Trang chi tiết `HotelDetails.tsx:2371` đang hiển thị `standard_capacity` là **"Người lớn"** và `max_extra_guests` là **"Trẻ em"** (`"1 Người lớn · 1 Trẻ em"`), trong khi DB/Backend và `HotelRooms.tsx:588` định nghĩa đó là **"Chuẩn X khách (thêm tối đa Y khách, tổng tối đa X+Y khách)"**.
> **Vui lòng chọn phương án ở Giai đoạn 2:**
> - **Phương án A (Khuyên dùng):** Đồng bộ **cả Chatbot và `HotelDetails.tsx`** về đúng nguồn sự thật DB/BE: `"Chuẩn {standardCapacity} khách · Tối đa {standardCapacity + maxExtraGuests} khách"` (khớp `BranchRoomPolicy.java`, `RoomPricingCalculator.java` và `HotelRooms.tsx`).
> - **Phương án B:** Giữ nguyên `HotelDetails.tsx` (không sửa trang chi tiết), chỉ sửa Chatbot đọc đủ cả `standardCapacity` và `maxExtraGuests` từ DB (nhưng cần lưu ý sẽ còn khác nhãn "Trẻ em" trên `HotelDetails.tsx`).

---

## 4. Kết quả Quét ngang toàn repo (Horizontal Scan)

Quét toàn bộ `SenViet_AI_Service` (trừ `admin_ai.py`) và `SenViet_Customer_FE` theo 6 mẫu lỗi:

| Mẫu lỗi | Vị trí phát hiện (file:dòng) | Chi tiết |
|---|---|---|
| **1. Giá trị mặc định ngầm cho ngày / số khách** | `SenViet_AI_Service/core/tools.py:108,136-137`<br>`SenViet_AI_Service/core/tools.py:1344-1345,1404`<br>`SenViet_AI_Service/core/state_manager.py:11,13`<br>`SenViet_Customer_FE/client/components/ChatWidget.tsx:616,2066,2112,5030,5083,5131`<br>`SenViet_Customer_FE/client/pages/AiChatPage.tsx:176,1186` | - `tools.py:1344-1345` (`calculate_price`) fallback `datetime.now()` nếu `state.checkIn`/`checkOut` rỗng.<br>- `tools.py:1404` fallback `adults = 2 * room_qty` khi `guests.adults` rỗng.<br>- `ChatWidget.tsx:5030,5083,5131` & `AiChatPage.tsx:1186` fallback `adults \|\| 2`, `rooms \|\| 1`. |
| **2. Nhầm số phòng (`roomQty`) với số khách (`guests`)** | `SenViet_AI_Service/core/tools.py:108,217,261,322`<br>`SenViet_AI_Service/core/rag_engine.py:82-90,110-114` | `check_availability` thiếu `room_qty`, chỉ có `adults`; nhánh `adults > 4` không ghi nhận `roomQty` vào `state`. |
| **3. Phép chia / số học sinh số thực (`.0`)** | `SenViet_AI_Service/core/tools.py:108,257-261,278,290,322,378`<br>`SenViet_AI_Service/core/tools.py:439,455,505`<br>`SenViet_AI_Service/core/tools.py:1346` | Gemini truyền `float` (`5.0`, `2.0`, `1.0`) vào `branch_id`, `adults`, `children`, `room_qty`, `nights`. Chỉ `select_room_and_services` (`tools.py:685`) và `calculate_price` (`tools.py:1346`) ép `int(...)`; `check_availability` hoàn toàn không ép `int` nên `(adults + cap - 1) // cap` và `(adults + 3) // 4` sinh `float` (`.0`). |
| **4. Tự đổi hạng phòng / nâng hạng âm thầm** | `SenViet_AI_Service/core/tools.py:221,358,378,474-479`<br>`SenViet_AI_Service/core/rag_engine.py:80-90`<br>`SenViet_AI_Service/core/bot_settings.py:230-232,325-329` | `tools.py:221` sort `standard_capacity DESC` + `guidance` ép chọn `FAMILY`; `tools.py:474` xếp `recommended` (`FAMILY`) lên trước hạng khách yêu cầu; `bot_settings.py:230-232` cho LLM tự sinh chip đặt hạng khác. |
| **5. Ghép chuỗi giá (nhầm giá/đêm với tổng tiền, định dạng tiền không thống nhất)** | `SenViet_AI_Service/core/tools.py:271-272,284-292,437-438`<br>`SenViet_AI_Service/core/rag_engine.py:60,77,113,144`<br>`SenViet_Customer_FE/client/components/ChatWidget.tsx:5010-5012,5103`<br>`SenViet_Customer_FE/client/pages/AiChatPage.tsx:1178-1179,1202` | `tools.py` dùng `"VNĐ/đêm"`, `rag_engine.py:60` dùng `"2,000,000 VND"`, `rag_engine.py:77,113` gọi `pricePerNight` là *"tổng giá phòng/đêm"*; thẻ FE chỉ hiện `opt.price / đêm` (giá 1 phòng/đêm) không ghi rõ tổng cho `N phòng × M đêm`. |
| **6. Nút đặt / thẻ phòng không kiểm tra tồn kho (`availableQty >= neededQty`)** | `SenViet_AI_Service/core/tools.py:330,510`<br>`SenViet_Customer_FE/client/components/ChatWidget.tsx:4223-4236`<br>`SenViet_Customer_FE/client/pages/AiChatPage.tsx:925-932` | `tools.py:330` không lọc `hasEnoughRooms`; `tools.py:510` không đối chiếu với `room_qty`; `ChatWidget.tsx:4225` không kiểm tra `hasEnoughRooms`; `AiChatPage.tsx:927` thậm chí không lọc `availableQty > 0`. |

---

## 5. Đề xuất sửa tối thiểu cho Giai đoạn 2 & Rủi ro hồi quy

### Kế hoạch sửa tối thiểu (áp dụng quy tắc a–i trên nhánh git riêng)
1. **State & Tool `check_availability` (`core/state_manager.py`, `core/tools.py`):**
   - Thêm `requestedRoomType: Optional[str] = None` vào `BookingState` (giữ nguyên tương thích các trường cũ).
   - Bổ sung tham số tùy chọn `room_qty: int = 1`, `requested_room_type: str = None` vào `check_availability`; ép `int` toàn bộ `branch_id`, `adults`, `children`, `room_qty`, `needed_qty`, `nights`.
   - **Không bao giờ tự điền ngày/số khách:** Nếu `check_in`/`check_out` trống (hoặc không hợp lệ) -> không truy vấn tồn kho giả, trả kết quả yêu cầu hỏi rõ ngày nhận/trả (và số khách nếu `adults <= 0`).
   - Truy vấn đầy đủ `room_type, base_price, standard_capacity, COALESCE(max_extra_guests, 0), COALESCE(room_area, 0)` ở **cả hai nhánh** (hoặc gộp 1 nhánh chung duy nhất để tránh lệch logic `adults > 4` vs `<= 4`!).
   - Bỏ hoàn toàn chuỗi hardcode `"1 phòng đơn (hạng FAMILY)"` và `guidance` ép chọn `FAMILY`.
   - Khi có `requested_room_type`: giữ nguyên hạng khách chọn ở đầu, kiểm tra tồn kho `availableQty >= room_qty`. Nếu thiếu phòng (`availableQty < room_qty`): `hasEnoughRooms=False`, **không đưa vào `availableRooms` để hiện nút đặt cho số lượng `room_qty`**, trả rõ `availableQty` còn lại + các phương án thay thế (đặt tối đa `availableQty` phòng, ghép hạng khác, đổi ngày/chi nhánh) dưới dạng dữ liệu có cấu trúc.
   - Tính sẵn ở backend mọi con số: `nights`, `pricePerNight` (đơn giá 1 phòng/đêm), `totalForStay` (`pricePerNight * room_qty * nights`), định dạng thống nhất `"240.000 VND"`.
2. **Pre-check / Trích thông tin & Guardrail hậu xử lý (`core/rag_engine.py`, `core/bot_settings.py`, thêm module nhỏ `core/booking_guardrail.py`):**
   - Thêm bộ phân tích/guardrail phía backend:
     - Trước khi gọi LLM (hoặc khi LLM gọi tool): phân biệt `N phòng` (`roomQty=N`) với `M người/khách` (`guests`), không suy ra `guests` từ `N phòng`. Nếu khách đặt phòng mà thiếu ngày nhận/trả hoặc thiếu số khách -> lưu `branch`, `requestedRoomType`, `roomQty` vào state, giữ `checkIn=None`, `checkOut=None`, `guests={"adults": 0, "children": 0}`, trả câu hỏi ngắn gọn chỉ hỏi phần còn thiếu (không tự gọi `check_availability` với ngày bịa).
     - Hậu xử lý (Guardrail): kiểm tra mọi con số (số phòng, số khách, giá/đêm, tổng tiền, số phòng còn lại), cấm số thực `.0`, cấm bịa mô tả `"1 phòng đơn (hạng FAMILY)"`, cấm chip gợi ý hạng khác khi hạng khách chọn đang khả dụng hoặc nút đặt vượt tồn kho; nếu LLM trả lời lệch dữ liệu thẻ/DB thì ghi đè bằng câu trả lời chuẩn từ dữ liệu backend.
   - Cập nhật `build_system_instruction` (`core/rag_engine.py`): bỏ quy tắc ép liệt kê dài dòng khi đã có thẻ, cấm đoán ngày/số khách mặc định, tôn trọng hạng phòng khách chọn, chỉ dùng tên/sức chứa/giá từ DB.
3. **Frontend thẻ chat (`SenViet_Customer_FE/client/components/ChatWidget.tsx`, `AiChatPage.tsx`, và `HotelDetails.tsx` nếu bạn chọn Phương án A):**
   - `ChatWidget.tsx` & `AiChatPage.tsx`: lọc `hasEnoughRooms !== false && availableQty > 0`, không hiển thị nút `"Đặt ngay"` cho hạng không đủ số lượng yêu cầu; hiển thị rõ giá/đêm và tổng cho `N phòng × M đêm` khi có; không fallback `adults || 2` khi `adults` chưa rõ.

### Rủi ro hồi quy cần kiểm soát
- **Kịch bản hỏi phòng chung chung có sẵn ngày + số khách** (ví dụ: `"kiểm tra phòng trống An Giang ngày 25/12 đến 27/12 cho 2 người"`): vẫn phải hoạt động bình thường, trả đủ các hạng phòng khả dụng và nút đặt.
- **Kịch bản đặt 1 phòng truyền thống (Bước 1 → 2 → 3 → 4 → 5 PayOS):** phải giữ nguyên tương thích `state` (`branch`, `checkIn`, `checkOut`, `guests`, `roomType`, `roomQty`, `availableRooms`, `cardAction`).
- **Kịch bản khách hỏi chính sách / FAQ / tra cứu đơn / hủy đơn:** không được kích hoạt nhầm guard hỏi ngày/số khách.
