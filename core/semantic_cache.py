"""
Module Semantic Cache & Fast-Path Router (Tầng 7 trong Mô hình AI Enterprise 8 lớp)
Giúp phản hồi các câu hỏi thông dụng trong 10-15ms, loại bỏ độ trễ và chống nghẽn quota Gemini.
Đồng bộ 100% quy định vận hành với Backend Spring Boot, Web Khách hàng và Web Nhân viên Sen Việt Luxury.
"""

import re
from typing import Optional, Dict, Any

FAQ_CACHE = [
    # 1. Chào hỏi & mở đầu
    {
        "intent": "GREETING",
        "patterns": [
            r"^(xin\s+)?chào(\s+(bạn|em|ad|shop|admin))?$",
            r"^(hello|hi|hey)(\s+(there|bot|ai))?$",
            r"^alo(\s+em\s+ơi)?$",
            r"^bắt\s+đầu(\s+lại)?$",
        ],
        "reply_vi": (
            "Dạ, Sen Việt Luxury kính chào Quý khách! 🌸\n\n"
            "Em là Trợ lý AI của chuỗi Khách sạn Sen Việt. Em rất hân hạnh được hỗ trợ Quý khách tra cứu chi nhánh, tìm hiểu hạng phòng, xem ưu đãi và đặt phòng trực tuyến tại **8 chi nhánh** trên toàn quốc.\n\n"
            "Quý khách đang có kế hoạch cho chuyến nghỉ dưỡng tại đâu ạ?"
        ),
        "reply_en": (
            "Welcome to Sen Việt Luxury Hotels & Resorts! 🌸\n\n"
            "I am your AI Concierge. I would be delighted to help you check room availability, rates, promotions, hotel policies, or make a reservation across our **8 branches nationwide**.\n\n"
            "Which destination are you planning to visit?"
        ),
    },
    # 2. Hạng phòng chuẩn hóa (đồng bộ 100% Website & branch_room_policies)
    {
        "intent": "ROOM_TYPES",
        "patterns": [
            r"(có\s+)?(những\s+)?(các\s+)?hạng\s+phòng(\s+nào)?",
            r"danh\s+sách\s+(hạng\s+)?phòng",
            r"tư\s+vấn\s+(hạng\s+)?phòng",
            r"(các\s+)?loại\s+phòng(\s+khách\s+sạn)?",
            r"giá\s+các\s+hạng\s+phòng",
            r"(what|which|list)\s+(are\s+)?(the\s+)?room\s+(types|categories)",
        ],
        "reply_vi": (
            "Dạ, hệ thống chuỗi Khách sạn Sen Việt Luxury hiện cung cấp **4 hạng phòng** tiêu chuẩn cao cấp sau để phục vụ Quý khách:\n\n"
            "1. **Phòng Tiêu Chuẩn (Standard Room)**\n"
            "   • Diện tích: 30 m² | Sức chứa chuẩn: 2 người lớn (tối đa thêm 2 khách phụ thu)\n"
            "   • Giá niêm yết cơ bản: **2.000 VNĐ/đêm** (giá thực tế theo chi nhánh & mùa)\n\n"
            "2. **Phòng Cao Cấp (Deluxe Room)**\n"
            "   • Diện tích: 45 m² | Sức chứa chuẩn: 2 người lớn (tối đa thêm 2 khách phụ thu)\n"
            "   • Giá niêm yết cơ bản: **3.000 VNĐ/đêm**\n\n"
            "3. **Phòng Gia Đình (Family Room)**\n"
            "   • Diện tích: 60 m² | Sức chứa chuẩn: 4 người lớn (tối đa thêm 2 khách phụ thu)\n"
            "   • Giá niêm yết cơ bản: **4.000 VNĐ/đêm**\n\n"
            "4. **Phòng Thượng Hạng (Suite Room)**\n"
            "   • Diện tích: 55 m² | Sức chứa chuẩn: 2 người lớn (tối đa thêm 2 khách phụ thu)\n"
            "   • Giá niêm yết cơ bản: **4.500 VNĐ/đêm**\n\n"
            "💡 *Khách sạn phục vụ thêm các dịch vụ tùy chọn như Buffet sáng (150.000 VNĐ/suất), đưa đón sân bay, Spa... và miễn phí hồ bơi, phòng gym, bãi đỗ xe 24/7.*"
        ),
        "reply_en": (
            "Sen Việt Luxury Hotels & Resorts offers **4 standardized room categories**:\n\n"
            "1. **Standard Room**\n"
            "   • Size: 30 m² | Standard capacity: 2 adults (up to 2 extra guests with surcharge)\n"
            "   • Base rate: **2,000 VND/night**\n\n"
            "2. **Deluxe Room**\n"
            "   • Size: 45 m² | Standard capacity: 2 adults (up to 2 extra guests with surcharge)\n"
            "   • Base rate: **3,000 VND/night**\n\n"
            "3. **Family Room**\n"
            "   • Size: 60 m² | Standard capacity: 4 adults (up to 2 extra guests with surcharge)\n"
            "   • Base rate: **4,000 VND/night**\n\n"
            "4. **Suite Room**\n"
            "   • Size: 55 m² | Standard capacity: 2 adults (up to 2 extra guests with surcharge)\n"
            "   • Base rate: **4,500 VND/night**\n\n"
            "💡 *Optional services such as Breakfast Buffet (150,000 VND/serving), airport pickup, and Spa can be added during booking. Swimming pool, gym, Wi-Fi, and 24/7 parking are complimentary.*"
        ),
    },
    # 3. Giờ nhận phòng / trả phòng & Phụ thu check-in sớm / check-out trễ (khớp 100% Nội quy hệ thống)
    {
        "intent": "CHECKIN_CHECKOUT_TIME",
        "patterns": [
            r"(mấy\s+giờ|thời\s+gian)\s+(nhận|trả)\s+phòng",
            r"(giờ|khung\s+giờ)\s+(check\s*in|check\s*out)",
            r"^chính\s+sách\s+nhận\s*[&/và]*\s*trả\s+phòng$",
            r"^(early\s+)?check-?in\s*(&|and|/)\s*(late\s+)?check-?out\s*(policy|time)?$",
        ],
        "reply_vi": (
            "Dạ, quy định thời gian nhận phòng, trả phòng và phụ thu tại toàn bộ hệ thống Sen Việt Luxury như sau ạ:\n\n"
            "• **Giờ nhận phòng tiêu chuẩn (Check-in):** Từ **14:00**\n"
            "• **Giờ trả phòng tiêu chuẩn (Check-out):** Trước **12:00**\n\n"
            "**1. Chính sách Check-in sớm** *(tính theo giá phòng ngày hôm đó)*:\n"
            "• Trước **06:00**: Phụ thu **100%** giá phòng\n"
            "• Từ **06:00 – 09:00**: Phụ thu **50%** giá phòng\n"
            "• Sau **09:00 đến trước 14:00**: Phụ thu **30%** giá phòng\n"
            "• Nhận phòng từ ngày trước ngày đặt: Tính **100%** giá phòng của từng ngày nhận sớm\n\n"
            "**2. Chính sách Check-out trễ** *(tính theo giá phòng ngày check-out)*:\n"
            "• Đến trước **12:30**: **Miễn phí (0%)**\n"
            "• Từ **12:30 – 15:00**: Phụ thu **30%** giá phòng\n"
            "• Sau **15:00 – 18:00**: Phụ thu **50%** giá phòng\n"
            "• Sau **18:00** hoặc trả sang ngày hôm sau: Phụ thu **100%** giá phòng"
        ),
        "reply_en": (
            "Here is the official check-in, check-out, and surcharge policy across all Sen Việt Luxury hotels:\n\n"
            "• **Standard Check-in:** From **14:00**\n"
            "• **Standard Check-out:** Before **12:00**\n\n"
            "**1. Early Check-in Policy** *(based on that day's room rate)*:\n"
            "• Before **06:00**: **100%** room rate surcharge\n"
            "• From **06:00 to 09:00**: **50%** room rate surcharge\n"
            "• After **09:00 until 14:00**: **30%** room rate surcharge\n"
            "• Arriving on an earlier calendar date: **100%** of each early night's rate\n\n"
            "**2. Late Check-out Policy** *(based on the check-out date's room rate)*:\n"
            "• Before **12:30**: **Complimentary (0% surcharge)**\n"
            "• From **12:30 to 15:00**: **30%** room rate surcharge\n"
            "• After **15:00 to 18:00**: **50%** room rate surcharge\n"
            "• After **18:00** or next-day check-out: **100%** room rate surcharge"
        ),
    },
    # 4. Hotline & Kênh liên hệ
    {
        "intent": "CONTACT_HOTLINE",
        "patterns": [
            r"(số\s+)?(hotline|điện\s+thoại|tổng\s+đài|sđt)",
            r"(liên\s+hệ|gọi\s+cho)\s+(ai|khách\s+sạn|nhân\s+viên|lễ\s+tân)",
            r"email(\s+liên\s+hệ)?",
        ],
        "reply_vi": (
            "Dạ, Quý khách có thể liên hệ trực tiếp với bộ phận chăm sóc khách hàng của Sen Việt Luxury qua các kênh 24/7:\n\n"
            "📞 **Hotline Chăm sóc Khách hàng:** `1900 6868` (Hỗ trợ 24/7)\n"
            "📧 **Email:** `hello@senviet.vn`\n"
            "🌐 **Hệ thống 8 chi nhánh:** Sài Gòn, Hà Nội, Đà Nẵng, Nha Trang, Đà Lạt, Gò Công, An Nhơn, Quy Nhơn"
        ),
        "reply_en": (
            "You can reach Sen Việt Luxury 24/7 Customer Support through the following channels:\n\n"
            "📞 **Hotline:** `1900 6868` (24/7 Support)\n"
            "📧 **Email:** `hello@senviet.vn`\n"
            "🌐 **8 Branches Nationwide:** Sài Gòn, Hà Nội, Đà Nẵng, Nha Trang, Đà Lạt, Gò Công, An Nhơn, Quy Nhơn"
        ),
    },
    # 5. Phương thức thanh toán
    {
        "intent": "PAYMENT_METHODS",
        "patterns": [
            r"(các\s+)?phương\s+thức\s+thanh\s+toán",
            r"(có\s+)?(thanh\s+toán|chuyển\s+khoản)\s+(được\s+không|thế\s+nào)",
            r"(thanh\s+toán\s+bằng\s+gì|quẹt\s+thẻ|vietqr|payos)",
            r"payment\s+method",
        ],
        "reply_vi": (
            "Dạ, Sen Việt Luxury hỗ trợ các phương thức thanh toán an toàn và tiện lợi sau:\n\n"
            "1. **Chuyển khoản VietQR tự động (PayOS):** Tạo mã QR giữ phòng ưu tiên trong **5 phút**, hệ thống tự động xác nhận ngay khi thanh toán thành công.\n"
            "2. **Thanh toán trực tiếp tại quầy lễ tân (CASH):** Thanh toán bằng tiền mặt hoặc thẻ POS khi Quý khách làm thủ tục nhận phòng.\n"
            "3. **Thẻ & Ví điện tử:** Hỗ trợ thẻ quốc tế (Visa, MasterCard, JCB) và cổng thanh toán trực tuyến."
        ),
        "reply_en": (
            "Sen Việt Luxury supports the following secure payment methods:\n\n"
            "1. **PayOS VietQR Bank Transfer:** Generates a QR code with a **5-minute** room hold window and confirms automatically upon payment.\n"
            "2. **Pay at Front Desk (CASH):** Settle by cash or POS card when checking in at the hotel.\n"
            "3. **International Cards & E-wallets:** Visa, MasterCard, JCB, and online payment gateways."
        ),
    },
    # 6. Chính sách hủy phòng & hoàn tiền (ĐỒNG BỘ 100% VỚI JAVA BE BookingCancellationPolicyCalculator & HotelRulesWorkspace)
    {
        "intent": "CANCELLATION_POLICY",
        "patterns": [
            r"(chính\s+sách|quy\s+định)\s+hủy(\s+phòng|\s+booking)?",
            r"hủy\s+phòng\s+(có\s+được\s+không|mất\s+phí\s+không|như\s+thế\s+nào)",
            r"hoàn\s+tiền(\s+khi)?\s+hủy(\s+phòng|\s+booking)?",
            r"(cancellation|refund)\s+(and\s+refund\s+)?policy",
            r"chính\s+sách\s+nhận\s*[/và&]\s*hủy\s+phòng",
            r"check-?in\s*[/&]\s*cancellation\s+policy",
        ],
        "reply_vi": (
            "Dạ, quy định chuẩn về **hủy booking & hoàn tiền** trên toàn hệ thống Sen Việt Luxury *(tính theo số giờ trước giờ check-in 14:00)* như sau ạ:\n\n"
            "• **Từ 72 giờ (3 ngày) trước check-in trở lên:** Không áp dụng phạt tiền phòng (**Hoàn 100%** tiền phòng).\n"
            "• **Từ 24 đến dưới 72 giờ (1 đến dưới 3 ngày) trước check-in:** Phạt **50%** tiền phòng được phân bổ (**Hoàn 50%** tiền phòng).\n"
            "• **Dưới 24 giờ trước check-in hoặc không đến (No-show):** Phạt **100%** tiền phòng được phân bổ (**Không hoàn tiền phòng**).\n\n"
            "**Lưu ý quan trọng:**\n"
            "• **Tiền dịch vụ đi kèm đã thanh toán:** Được **hoàn lại 100%** (mức phạt hủy chỉ khấu trừ vào phần tiền phòng).\n"
            "• **Mã khuyến mãi:** Nếu booking có áp mã giảm giá bị hủy, mã được tính là đã dùng và **không hoàn lại**.\n"
            "• **Thời gian hoàn tiền qua ngân hàng:** Dự kiến từ **1 – 3 ngày làm việc**.\n"
            "• **Giờ nhận / trả phòng:** Check-in từ **14:00**, Check-out trước **12:00** (miễn phí trả trễ trước **12:30**)."
        ),
        "reply_en": (
            "Here is the official **Cancellation & Refund Policy** across all Sen Việt Luxury hotels *(calculated against the 14:00 check-in time)*:\n\n"
            "• **72+ hours (3+ days) before check-in:** No room penalty (**100% room refund**).\n"
            "• **24 to under 72 hours (1–3 days) before check-in:** **50% penalty** on allocated room charges (**50% room refund**).\n"
            "• **Under 24 hours before check-in or No-show:** **100% penalty** on allocated room charges (**Non-refundable**).\n\n"
            "**Important Notes:**\n"
            "• **Prepaid Add-on Services:** **100% refunded** (cancellation penalties apply strictly to the room portion).\n"
            "• **Promotion Codes:** Once used on a cancelled booking, promo codes cannot be restored or reused.\n"
            "• **Bank Refund Processing Time:** Expected within **1–3 business days**.\n"
            "• **Standard Hours:** Check-in from **14:00**, Check-out before **12:00** (complimentary late check-out until **12:30**)."
        ),
    },
]


def _is_english_query(user_message: str, user_language: Optional[str]) -> bool:
    if user_language and user_language.lower().startswith("en"):
        # Nếu khách chủ động chọn giao diện EN và không gõ ký tự có dấu tiếng Việt
        has_vi_diacritics = bool(re.search(r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]", user_message.lower()))
        if not has_vi_diacritics:
            return True
    ascii_en_hints = [
        r"\b(hello|hi|hey|policy|cancellation|refund|room|types|check-?in|check-?out|payment|hotline)\b"
    ]
    return any(re.search(p, user_message.lower()) for p in ascii_en_hints)


def check_semantic_cache(
    user_message: str,
    current_state: Optional[Dict[str, Any]] = None,
    user_language: Optional[str] = "vi",
) -> Optional[Dict[str, Any]]:
    """
    Kiểm tra xem câu hỏi có thuộc nhóm câu hỏi tĩnh/FAQ thông dụng không.
    Nếu đang trong luồng đặt phòng cụ thể (đã chọn ngày, chọn phòng, nhập CCCD/SĐT),
    thì không can thiệp để RAG Engine và Function Calling xử lý tự nhiên.
    """
    if not user_message:
        return None

    text = user_message.strip().lower()

    # Nếu tin nhắn có vẻ là dữ liệu nhập liệu hoặc thao tác đặt phòng/thanh toán, bỏ qua cache
    booking_signals = [
        r"\d{1,2}[/-]\d{1,2}",        # Ngày tháng
        r"\b0\d{9}\b",                 # Số điện thoại
        r"\b\d{9,12}\b",               # Số CCCD
        r"\bchọn\b", r"đặt\s+phòng\s+(này|deluxe|standard|family|suite|tiêu\s+chuẩn|cao\s+cấp|gia\s+đình|thượng\s+hạng)",
        r"người\s+lớn", r"trẻ\s+em",
        r"chưa\s+thấy", r"không\s+thấy", r"mã\s+(qr|payos|đơn|booking)",
        r"kiểm\s+tra", r"xác\s+nhận", r"hủy\s+(đơn|phòng|đặt)", r"áp\s+dụng",
        r"\b(standard|deluxe|family|suite|tiêu\s+chuẩn|cao\s+cấp|gia\s+đình|thượng\s+hạng)\b",
    ]
    for sig in booking_signals:
        if re.search(sig, text):
            return None

    active_step = str((current_state or {}).get("currentStep") or "").upper()
    in_booking_flow = active_step in {
        "SELECT_ROOM",
        "SELECT_SERVICES",
        "SUMMARY_PROMO",
        "CONFIRM_BOOKING",
        "PAYMENT_PROCESSING",
    } or bool((current_state or {}).get("bookingId"))

    use_en = _is_english_query(user_message, user_language)

    # Kiểm tra từng mẫu FAQ
    for item in FAQ_CACHE:
        if in_booking_flow and item["intent"] in ("ROOM_TYPES", "PAYMENT_METHODS"):
            continue
        for pat in item["patterns"]:
            if re.search(pat, text, re.IGNORECASE):
                reply = item["reply_en"] if use_en else item["reply_vi"]
                return {
                    "reply": reply,
                    "intent": item["intent"],
                    "source": "SEMANTIC_CACHE_FASTPATH",
                }

    return None
