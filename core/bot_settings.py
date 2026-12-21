import json
import re
import threading
from typing import Any, Dict, List, Optional
from core.database import get_db_connection

_CACHE_LOCK = threading.Lock()
_SETTINGS_CACHE: Optional[Dict[str, Any]] = None

DEFAULT_BOT_SETTINGS: Dict[str, Any] = {
    "bot_name": "Trợ lý AI Sen Việt",
    "brand_intro": "Chuỗi khách sạn Sen Việt Luxury",
    "persona_prompt": (
        "Bạn là chuyên viên tư vấn lưu trú cao cấp của Sen Việt Luxury. "
        "Luôn giao tiếp ấm áp, tinh tế, thấu hiểu nhu cầu chuyến đi trước khi chốt phòng."
    ),
    "questioning_mode": "step_by_step",  # 'step_by_step' | 'express'
    "questioning_strategy_prompt": (
        "Khi khách hỏi chung chung (ví dụ: 'tư vấn phòng giúp mình', 'nên ở phòng nào', 'đi nghỉ dưỡng'), "
        "hãy áp dụng Tư vấn 3 bước: "
        "(1) Hỏi 1-2 câu ngắn gọn để hiểu mục đích chuyến đi (nghỉ dưỡng, công tác, gia đình, cặp đôi), "
        "chi nhánh/thành phố mong muốn hoặc ngân sách; "
        "(2) Tóm tắt thấu cảm nhu cầu của khách; "
        "(3) Đề xuất 1-3 hạng phòng phù hợp nhất kèm lý do cụ thể (view, không gian, tiện ích, ngân sách)."
    ),
    "recommendation_prompt": (
        "Mỗi hạng phòng gợi ý cần nêu rõ 1 lý do vì sao phù hợp với nhu cầu khách vừa chia sẻ "
        "(ví dụ: yên tĩnh cho công tác, rộng rãi cho gia đình, bồn tắm/view đẹp cho cặp đôi)."
    ),
    "max_recommendations": 3,
    "temperature": 0.3,
}


def init_ai_cms_tables() -> None:
    """Khởi tạo bảng cấu hình AI CMS và bảng log phân tích tư vấn trong PostgreSQL."""
    conn = None
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS ai_bot_settings (
                id INTEGER PRIMARY KEY DEFAULT 1,
                bot_name VARCHAR(150) NOT NULL,
                brand_intro VARCHAR(255) NOT NULL,
                persona_prompt TEXT NOT NULL,
                questioning_mode VARCHAR(30) NOT NULL DEFAULT 'step_by_step',
                questioning_strategy_prompt TEXT NOT NULL,
                recommendation_prompt TEXT NOT NULL,
                max_recommendations INTEGER NOT NULL DEFAULT 3,
                temperature DOUBLE PRECISION NOT NULL DEFAULT 0.3,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS ai_consultation_events (
                id SERIAL PRIMARY KEY,
                session_id VARCHAR(120) NOT NULL,
                user_message TEXT NOT NULL,
                detected_needs JSONB DEFAULT '[]'::jsonb,
                recommended_room_types JSONB DEFAULT '[]'::jsonb,
                selected_hotel_id INTEGER,
                clicked_book BOOLEAN NOT NULL DEFAULT FALSE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        cur.execute("SELECT COUNT(*) FROM ai_bot_settings WHERE id = 1;")
        if cur.fetchone()[0] == 0:
            cur.execute(
                """
                INSERT INTO ai_bot_settings (
                    id, bot_name, brand_intro, persona_prompt, questioning_mode,
                    questioning_strategy_prompt, recommendation_prompt,
                    max_recommendations, temperature
                ) VALUES (1, %s, %s, %s, %s, %s, %s, %s, %s);
                """,
                (
                    DEFAULT_BOT_SETTINGS["bot_name"],
                    DEFAULT_BOT_SETTINGS["brand_intro"],
                    DEFAULT_BOT_SETTINGS["persona_prompt"],
                    DEFAULT_BOT_SETTINGS["questioning_mode"],
                    DEFAULT_BOT_SETTINGS["questioning_strategy_prompt"],
                    DEFAULT_BOT_SETTINGS["recommendation_prompt"],
                    DEFAULT_BOT_SETTINGS["max_recommendations"],
                    DEFAULT_BOT_SETTINGS["temperature"],
                ),
            )
        conn.commit()
        cur.close()
    except Exception as e:
        print(f"[AI CMS] Không thể khởi tạo bảng ai_bot_settings/ai_consultation_events: {e}")
    finally:
        if conn:
            conn.close()


def get_bot_settings(force_refresh: bool = False) -> Dict[str, Any]:
    global _SETTINGS_CACHE
    with _CACHE_LOCK:
        if _SETTINGS_CACHE is not None and not force_refresh:
            return dict(_SETTINGS_CACHE)

    conn = None
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("""
            SELECT bot_name, brand_intro, persona_prompt, questioning_mode,
                   questioning_strategy_prompt, recommendation_prompt,
                   max_recommendations, temperature, updated_at
            FROM ai_bot_settings
            WHERE id = 1;
        """)
        row = cur.fetchone()
        cur.close()
        if row:
            data = {
                "bot_name": row[0],
                "brand_intro": row[1],
                "persona_prompt": row[2],
                "questioning_mode": row[3],
                "questioning_strategy_prompt": row[4],
                "recommendation_prompt": row[5],
                "max_recommendations": int(row[6]),
                "temperature": float(row[7]),
                "updated_at": row[8].isoformat() if row[8] else None,
            }
            with _CACHE_LOCK:
                _SETTINGS_CACHE = data
            return dict(data)
    except Exception as e:
        print(f"[AI CMS] Lỗi đọc ai_bot_settings: {e}")
    finally:
        if conn:
            conn.close()

    return dict(DEFAULT_BOT_SETTINGS)


def update_bot_settings(payload: Dict[str, Any]) -> Dict[str, Any]:
    global _SETTINGS_CACHE
    current = get_bot_settings()
    merged = {
        "bot_name": str(payload.get("bot_name") or current["bot_name"])[:150],
        "brand_intro": str(payload.get("brand_intro") or current["brand_intro"])[:255],
        "persona_prompt": str(payload.get("persona_prompt") or current["persona_prompt"]),
        "questioning_mode": (
            payload.get("questioning_mode")
            if payload.get("questioning_mode") in ("step_by_step", "express")
            else current["questioning_mode"]
        ),
        "questioning_strategy_prompt": str(
            payload.get("questioning_strategy_prompt") or current["questioning_strategy_prompt"]
        ),
        "recommendation_prompt": str(
            payload.get("recommendation_prompt") or current["recommendation_prompt"]
        ),
        "max_recommendations": max(1, min(5, int(payload.get("max_recommendations") or current["max_recommendations"]))),
        "temperature": max(0.0, min(1.0, float(payload["temperature"]) if payload.get("temperature") is not None else current["temperature"])),
    }

    conn = None
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO ai_bot_settings (
                id, bot_name, brand_intro, persona_prompt, questioning_mode,
                questioning_strategy_prompt, recommendation_prompt,
                max_recommendations, temperature, updated_at
            ) VALUES (1, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
            ON CONFLICT (id) DO UPDATE SET
                bot_name = EXCLUDED.bot_name,
                brand_intro = EXCLUDED.brand_intro,
                persona_prompt = EXCLUDED.persona_prompt,
                questioning_mode = EXCLUDED.questioning_mode,
                questioning_strategy_prompt = EXCLUDED.questioning_strategy_prompt,
                recommendation_prompt = EXCLUDED.recommendation_prompt,
                max_recommendations = EXCLUDED.max_recommendations,
                temperature = EXCLUDED.temperature,
                updated_at = CURRENT_TIMESTAMP
            RETURNING updated_at;
            """,
            (
                merged["bot_name"],
                merged["brand_intro"],
                merged["persona_prompt"],
                merged["questioning_mode"],
                merged["questioning_strategy_prompt"],
                merged["recommendation_prompt"],
                merged["max_recommendations"],
                merged["temperature"],
            ),
        )
        row = cur.fetchone()
        conn.commit()
        cur.close()
        merged["updated_at"] = row[0].isoformat() if row and row[0] else None
    except Exception as e:
        print(f"[AI CMS] Lỗi cập nhật ai_bot_settings: {e}")
    finally:
        if conn:
            conn.close()

    with _CACHE_LOCK:
        _SETTINGS_CACHE = merged
    return dict(merged)


def build_consultative_instruction(settings_dict: Optional[Dict[str, Any]] = None, user_language: str = "vi") -> str:
    s = settings_dict or get_bot_settings()
    mode_desc = (
        "Chế độ STEP-BY-STEP: Khi khách hỏi tư vấn chung chung chưa rõ nhu cầu, hãy hỏi tối đa 1-2 câu gợi mở ngắn trước khi đề xuất phòng."
        if s.get("questioning_mode") == "step_by_step"
        else "Chế độ EXPRESS: Trả lời đi thẳng vào trọng tâm, đề xuất ngay tối đa số phòng phù hợp nhất kèm lý do ngắn gọn."
    )
    lang_note = (
        "Trả lời bằng tiếng Anh tự nhiên, lịch sự."
        if user_language == "en"
        else "Trả lời bằng tiếng Việt tự nhiên, lịch sự."
    )
    return (
        f"[CẤU HÌNH TƯ VẤN AI ({s.get('bot_name')} - {s.get('brand_intro')})]\n"
        f"- Persona: {s.get('persona_prompt')}\n"
        f"- {mode_desc}\n"
        f"- Chiến lược tư vấn: {s.get('questioning_strategy_prompt')}\n"
        f"- Quy tắc đề xuất (tối đa {s.get('max_recommendations', 3)} lựa chọn): {s.get('recommendation_prompt')}\n"
        f"- {lang_note}\n"
        f"- QUICK-CHOICE CHIPS: Ở cuối câu trả lời (nếu đang hỏi thêm thông tin hoặc gợi ý bước tiếp theo), "
        f"hãy thêm đúng 1 dòng cuối dạng: [CHIPS: Lựa chọn 1 | Lựa chọn 2 | Lựa chọn 3] "
        f"(tối đa 3-4 nút ngắn dưới 35 ký tự, cùng ngôn ngữ với câu trả lời; KHÔNG dùng nếu đã xuất thẻ thanh toán QR)."
    )


_CHIPS_PATTERN = re.compile(r"\[CHIPS:\s*([^\]]+)\]\s*$", re.IGNORECASE | re.MULTILINE)


def extract_chips_and_clean_reply(
    reply_text: str,
    state: Optional[Dict[str, Any]] = None,
    user_language: str = "vi",
) -> tuple[str, List[str]]:
    if not reply_text:
        return "", []

    chips: List[str] = []
    match = _CHIPS_PATTERN.search(reply_text)
    if match:
        raw_chips = match.group(1)
        chips = [c.strip(" -•\"'") for c in raw_chips.split("|") if c.strip()][:4]
        reply_text = _CHIPS_PATTERN.sub("", reply_text).rstrip()

    if chips:
        req_rtype = str((state or {}).get("requestedRoomType") or "").upper()
        if req_rtype:
            other_types = [t for t in ("standard", "deluxe", "family", "suite") if t != req_rtype.lower()]
            chips = [c for c in chips if not any(ot in c.lower() for ot in other_types)]
        if chips:
            return reply_text, chips

    # Fallback ngữ cảnh thông minh nếu Gemini không tự sinh [CHIPS: ...]
    lower = reply_text.lower()
    is_en = user_language == "en"
    st = state or {}
    card_action = st.get("cardAction")
    current_step = str(st.get("currentStep") or "").upper()
    booking_status = str(st.get("status") or "").upper()

    if card_action == "SHOW_PAYOS_PAYMENT" or current_step == "PAYMENT_PROCESSING":
        return reply_text, (
            ["I have paid", "Check payment status", "Cancel booking"]
            if is_en
            else ["Tôi đã thanh toán", "Kiểm tra trạng thái đơn", "Hủy đơn đặt phòng"]
        )

    if booking_status == "CONFIRMED" or current_step == "COMPLETED" or any(
        k in lower for k in ["xác nhận thanh toán thành công", "đặt phòng thành công", "payment confirmed", "booking confirmed"]
    ):
        return reply_text, (
            ["View booking history", "Book another room", "Check-in/out policy"]
            if is_en
            else ["Xem lịch sử đặt phòng", "Đặt thêm phòng khác", "Chính sách nhận/trả phòng"]
        )

    if booking_status == "CANCELLED" or current_step == "CANCELLED" or any(
        k in lower for k in ["đã hủy thành công", "đã hủy đơn", "đơn đặt phòng đã bị hủy", "booking cancelled"]
    ):
        return reply_text, (
            ["Book a new room", "Search another branch", "Current promotions"]
            if is_en
            else ["Đặt phòng mới", "Tìm phòng chi nhánh khác", "Ưu đãi hiện có"]
        )

    if any(k in lower for k in ["đăng nhập tài khoản", "sign in to your account", "please sign in"]):
        return reply_text, (
            ["Sign in now", "View available rooms", "Current promotions"]
            if is_en
            else ["Đăng nhập ngay", "Xem thêm phòng trống", "Ưu đãi hiện có"]
        )

    if any(k in lower for k in ["tóm tắt thông tin", "xác nhận đặt phòng", "xác nhận thông tin", "giữ chỗ", "confirm booking", "booking summary"]):
        chips = (
            ["Confirm booking", "Edit details", "Apply promo code", "Cancel booking"]
            if is_en
            else ["Xác nhận đặt phòng", "Chỉnh sửa thông tin", "Áp dụng mã ưu đãi", "Hủy đặt phòng"]
        )
    elif any(k in lower for k in ["mã ưu đãi", "mã khuyến mãi", "mã giảm giá", "voucher", "promo code", "discount code"]):
        chips = (
            ["No promo code", "View available promos", "Apply DEMO2K"]
            if is_en
            else ["Không có mã ưu đãi", "Xem mã giảm giá hiện có", "Áp dụng mã DEMO2K"]
        )
    elif any(k in lower for k in ["dịch vụ đi kèm", "đăng ký thêm dịch vụ", "thêm dịch vụ", "add-on service", "extra service"]):
        chips = (
            ["No, skip services", "Add breakfast buffet", "Add airport pickup", "View promo codes"]
            if is_en
            else ["Không, bỏ qua bước này", "Thêm Buffet sáng", "Thêm xe đưa đón sân bay", "Xem mã ưu đãi"]
        )
    elif any(k in lower for k in ["phương thức thanh toán", "thanh toán tại khách sạn", "thanh toán tại quầy", "payment method", "payos"]):
        chips = (
            ["Pay via QR (PayOS)", "Pay at hotel", "Edit details"]
            if is_en
            else ["Thanh toán QR (PayOS)", "Thanh toán tại khách sạn", "Chỉnh sửa thông tin"]
        )
    elif not st.get("checkIn") and st.get("requestedRoomType"):
        chips = (
            ["Today to tomorrow", "This weekend", "Provide dates & guests"]
            if is_en
            else ["Nhận hôm nay, trả ngày mai", "Cuối tuần này", "Nhập ngày và số khách"]
        )
    elif card_action == "SHOW_ROOM_OPTIONS" or (
        any(k in lower for k in ["standard", "deluxe", "suite", "family"])
        and any(k in lower for k in ["chọn", "hạng phòng", "trống", "available", "choose"])
    ):
        chips = (
            ["Select Standard Room", "Select Deluxe Room", "Select Family Room", "Select Suite Room"]
            if is_en
            else ["Chọn phòng Standard", "Chọn phòng Deluxe", "Chọn phòng Family", "Chọn phòng Suite"]
        )
    elif any(k in lower for k in ["mục đích", "nghỉ dưỡng", "công tác", "nhu cầu", "purpose", "traveling"]):
        chips = (
            ["Family vacation", "Quiet business trip", "Romantic getaway", "Budget friendly"]
            if is_en
            else ["Nghỉ dưỡng gia đình", "Công tác yên tĩnh", "Cặp đôi lãng mạn", "Tiết kiệm chi phí"]
        )
    elif any(k in lower for k in ["chi nhánh nào", "thành phố nào", "chọn chi nhánh", "which branch", "which city"]):
        chips = (
            ["Sen Viet Sai Gon", "Sen Viet Da Nang", "Sen Viet Ha Noi", "Sen Viet Nha Trang"]
            if is_en
            else ["Sen Việt Sài Gòn", "Sen Việt Đà Nẵng", "Sen Việt Hà Nội", "Sen Việt Nha Trang"]
        )
    else:
        chips = (
            ["Book a room", "Room consultation", "Current promotions", "Branch locations"]
            if is_en
            else ["Tư vấn chọn phòng", "Đặt phòng ngay", "Ưu đãi hiện có", "Các chi nhánh"]
        )

    return reply_text, chips


NEED_KEYWORDS = {
    "Nghỉ dưỡng / Thư giãn": ["nghỉ dưỡng", "thư giãn", "relax", "resort", "spa", "hồ bơi", "view đẹp"],
    "Gia đình / Trẻ em": ["gia đình", "family", "trẻ em", "con nhỏ", "bố mẹ", "4 người"],
    "Công tác / Yên tĩnh": ["công tác", "làm việc", "yên tĩnh", "business", "wifi", "bàn làm việc"],
    "Cặp đôi / Lãng mạn": ["cặp đôi", "người yêu", "vợ chồng", "lãng mạn", "kỷ niệm", "bồn tắm"],
    "Tiết kiệm / Ngân sách": ["tiết kiệm", "giá rẻ", "rẻ nhất", "ngân sách", "budget", "ưu đãi", "khuyến mãi"],
}


def log_consultation_event(
    session_id: str,
    user_message: str,
    reply_text: str,
    state: Optional[Dict[str, Any]] = None,
) -> None:
    if not session_id or session_id.startswith("playground-"):
        return

    lower_msg = (user_message or "").lower()
    lower_reply = (reply_text or "").lower()
    detected_needs = [
        label for label, kws in NEED_KEYWORDS.items() if any(kw in lower_msg for kw in kws)
    ]
    room_types = [
        rt for rt in ("STANDARD", "DELUXE", "SUITE", "FAMILY")
        if rt.lower() in lower_reply or rt.lower() in lower_msg
    ]
    if not detected_needs and not room_types:
        return

    selected_hotel_id = (state or {}).get("hotelId")
    conn = None
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO ai_consultation_events (
                session_id, user_message, detected_needs, recommended_room_types, selected_hotel_id
            ) VALUES (%s, %s, %s::jsonb, %s::jsonb, %s);
            """,
            (
                session_id[:120],
                user_message[:1000],
                json.dumps(detected_needs, ensure_ascii=False),
                json.dumps(room_types, ensure_ascii=False),
                int(selected_hotel_id) if selected_hotel_id else None,
            ),
        )
        conn.commit()
        cur.close()
    except Exception as e:
        print(f"[AI CMS] Lỗi ghi log tư vấn: {e}")
    finally:
        if conn:
            conn.close()


def mark_booking_click(session_id: str) -> None:
    if not session_id or session_id.startswith("playground-"):
        return
    conn = None
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute(
            """
            UPDATE ai_consultation_events
            SET clicked_book = TRUE
            WHERE id = (
                SELECT id FROM ai_consultation_events
                WHERE session_id = %s
                ORDER BY created_at DESC
                LIMIT 1
            );
            """,
            (session_id[:120],),
        )
        if cur.rowcount == 0:
            cur.execute(
                """
                INSERT INTO ai_consultation_events (
                    session_id, user_message, detected_needs, recommended_room_types, clicked_book
                ) VALUES (%s, %s, '[]'::jsonb, '[]'::jsonb, TRUE);
                """,
                (session_id[:120], "[BookingCard Click]"),
            )
        conn.commit()
        cur.close()
    except Exception as e:
        print(f"[AI CMS] Lỗi cập nhật click đặt phòng: {e}")
    finally:
        if conn:
            conn.close()


def get_consultation_analytics() -> Dict[str, Any]:
    conn = None
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("""
            SELECT COUNT(*), COUNT(*) FILTER (WHERE clicked_book = TRUE)
            FROM ai_consultation_events;
        """)
        total, clicks = cur.fetchone()
        total = int(total or 0)
        clicks = int(clicks or 0)
        rate = round((clicks / total) * 100, 1) if total > 0 else 0.0

        cur.execute("""
            SELECT need, COUNT(*) as cnt
            FROM ai_consultation_events, jsonb_array_elements_text(detected_needs) AS need
            GROUP BY need
            ORDER BY cnt DESC
            LIMIT 8;
        """)
        top_needs = [{"label": r[0], "count": int(r[1])} for r in cur.fetchall()]

        cur.execute("""
            SELECT rt, COUNT(*) as cnt
            FROM ai_consultation_events, jsonb_array_elements_text(recommended_room_types) AS rt
            GROUP BY rt
            ORDER BY cnt DESC
            LIMIT 6;
        """)
        top_rooms = [{"roomType": r[0], "count": int(r[1])} for r in cur.fetchall()]
        cur.close()
        return {
            "totalConsultations": total,
            "bookingClicks": clicks,
            "conversionRate": rate,
            "topNeeds": top_needs,
            "topRoomTypes": top_rooms,
        }
    except Exception as e:
        print(f"[AI CMS] Lỗi thống kê analytics: {e}")
        return {
            "totalConsultations": 0,
            "bookingClicks": 0,
            "conversionRate": 0.0,
            "topNeeds": [],
            "topRoomTypes": [],
        }
    finally:
        if conn:
            conn.close()
