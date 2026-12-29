import json
import os
import re

from typing import Dict, Any, List, Optional


def _backend_url() -> str:
    return os.getenv("BACKEND_URL", "http://127.0.0.1:8081").rstrip("/")


def _customer_fe_url() -> str:
    return os.getenv("CUSTOMER_FE_URL", "http://localhost:8080").rstrip("/")



from core.database import get_db_connection



from core.state_manager import state_manager



from core.context import current_session_id, current_user_message, current_chat_history







def _get_branch_payment_timeout(cur, branch_id) -> int:
    """Lấy thời gian chờ thanh toán (phút) riêng của chi nhánh; mặc định 5 phút nếu chưa cấu hình."""
    try:
        cur.execute("SELECT COALESCE(payment_timeout_minutes, 5) FROM hotels WHERE id = %s", (branch_id,))
        row = cur.fetchone()
        val = int(row[0]) if row and row[0] is not None else 5
        return val if 1 <= val <= 1440 else 5
    except Exception:
        return 5


def _update_state(updates: dict):



    sid = current_session_id.get()



    if sid:



        state_manager.update_state(sid, updates)







def list_branches() -> str:



    """Lấy danh sách các chi nhánh khách sạn hiện có."""



    try:



        conn = get_db_connection()



        cur = conn.cursor()



        cur.execute("SELECT id, name, address, COALESCE(payment_timeout_minutes, 5) FROM hotels")



        rows = cur.fetchall()



        cur.close()



        conn.close()



        branches = [{"id": r[0], "name": r[1], "address": r[2], "paymentTimeoutMinutes": int(r[3] or 5)} for r in rows]



        return json.dumps({"status": "success", "data": branches}, ensure_ascii=False)



    except Exception as e:



        return json.dumps({"status": "error", "message": str(e)}, ensure_ascii=False)







_DATE_MENTION_RE = re.compile(
    r"(\d{1,2}\s*[/-]\s*\d{1,2}(?:\s*[/-]\s*\d{2,4})?"
    r"|ngày\s+\d{1,2}"
    r"|\b(hôm nay|ngày mai|mai|mốt|cuối tuần|tuần sau|tuần tới|tuần này|tháng sau|tháng tới|today|tomorrow|tonight|weekend|next week)\b"
    r"|\d+\s*(đêm|nights?)\b)",
    re.IGNORECASE,
)

_GUEST_MENTION_RE = re.compile(
    r"(\d+\s*(người lớn|trẻ em|người|khách|adults?|children|kids?|guests?|people|pax)\b"
    r"|\b(đoàn\s+\d+|một mình|1 mình|cặp đôi|hai vợ chồng|gia đình\s+\d+)\b)",
    re.IGNORECASE,
)

_ROOM_QTY_RE = re.compile(r"\b(\d+)\s*(?:phòng|rooms?)\b", re.IGNORECASE)
_BOOKING_INTENT_RE = re.compile(
    r"(\bđặt\b|\bbook\b|\bgiữ\s+phòng\b|\bchốt\b|\bmuốn\s+thuê\b|\bthuê\s+\d*\s*phòng\b)",
    re.IGNORECASE,
)
_INQUIRY_RE = re.compile(
    r"(bao\s+nhiêu\s+phòng|con\s+bao\s+nhieu|còn\s+bao\s+nhiêu|còn\s+trống|còn\s+phòng|mấy\s+phòng|những\s+hạng\s+phòng|các\s+hạng\s+phòng|tham\s+khảo|giá\s+phòng|how\s+many|what\s+rooms)",
    re.IGNORECASE,
)


def _is_inquiry_only(text: str) -> bool:
    t = (text or "").strip()
    if not t:
        return False
    if _BOOKING_INTENT_RE.search(t):
        return False
    return bool(_INQUIRY_RE.search(t))


def _extract_room_type_from_text(text: str) -> Optional[str]:
    low = (text or "").lower()
    if any(k in low for k in ["tiêu chuẩn", "tieu chuan", "standard"]):
        return "STANDARD"
    if any(k in low for k in ["gia đình", "gia dinh", "family"]):
        return "FAMILY"
    if any(k in low for k in ["deluxe", "cao cấp", "cao cap"]):
        return "DELUXE"
    if any(k in low for k in ["suite", "thượng hạng", "thuong hang"]):
        return "SUITE"
    return None


def _extract_room_qty_from_text(text: str) -> Optional[int]:
    m = _ROOM_QTY_RE.search(text or "")
    if m:
        val = int(m.group(1))
        if val >= 1:
            return val
    return None


def _conversation_user_text() -> str:
    parts = []
    for h in (current_chat_history.get() or []):
        if isinstance(h, dict) and h.get("role") == "user" and h.get("content"):
            parts.append(str(h["content"]))
    cur_msg = current_user_message.get() or ""
    if cur_msg:
        parts.append(str(cur_msg))
    return " ".join(parts)


def _format_vnd(amount: float) -> str:
    return f"{int(round(float(amount or 0))):,}".replace(",", ".") + " VND"


def check_availability(
    branch_id: int,
    check_in: str = "",
    check_out: str = "",
    adults: int = 0,
    children: int = 0,
    room_qty: int = 1,
    requested_room_type: str = "",
) -> str:
    """Kiểm tra phòng trống thực tế tại một chi nhánh qua Database theo ngày, số khách, số lượng phòng và hạng phòng mong muốn."""
    try:
        from datetime import datetime as _dt

        branch_id = int(round(float(branch_id))) if branch_id is not None else 1
        adults = max(0, int(round(float(adults or 0))))
        children = max(0, int(round(float(children or 0))))
        room_qty = max(1, int(round(float(room_qty or 1))))
        req_rtype = (requested_room_type or "").strip().upper() or None

        sid = current_session_id.get()
        st_cur = state_manager.get_state(sid) if sid else None
        cur_msg_text = current_user_message.get() or ""
        user_text = _conversation_user_text()
        prev_user_msgs = [
            str(h.get("content") or "")
            for h in (current_chat_history.get() or [])
            if isinstance(h, dict) and h.get("role") == "user"
        ]
        last_prev_user = prev_user_msgs[-1] if prev_user_msgs else ""
        inquiry_only = _is_inquiry_only(cur_msg_text) or (
            not _BOOKING_INTENT_RE.search(cur_msg_text)
            and not _DATE_MENTION_RE.search(cur_msg_text)
            and _is_inquiry_only(last_prev_user)
        )

        # Đồng bộ số phòng & hạng phòng từ tin nhắn; không để LLM tự bịa room_qty từ số thứ tự
        msg_qty = _extract_room_qty_from_text(cur_msg_text)
        if msg_qty:
            room_qty = msg_qty
        elif st_cur and getattr(st_cur, "roomQty", 1) > 1 and not inquiry_only:
            room_qty = int(st_cur.roomQty)
        else:
            room_qty = 1

        if not req_rtype:
            req_rtype = _extract_room_type_from_text(cur_msg_text) or (
                getattr(st_cur, "requestedRoomType", None) if st_cur else None
            )

        # Không suy diễn số khách từ số phòng nếu khách chưa nói số người
        has_guest_info = bool(
            (st_cur and (st_cur.guests or {}).get("adults", 0) > 0)
            or _GUEST_MENTION_RE.search(user_text)
        )
        if not has_guest_info:
            adults = 0
            children = 0

        # Không tự điền ngày mặc định nếu khách chưa cung cấp ngày nhận/trả
        has_date_info = bool(
            (st_cur and st_cur.checkIn and st_cur.checkOut)
            or _DATE_MENTION_RE.search(user_text)
        )
        check_in_clean = (check_in or "").strip()
        check_out_clean = (check_out or "").strip()
        valid_dates = False
        nights = 1
        if has_date_info and check_in_clean and check_out_clean:
            try:
                d_in = _dt.strptime(check_in_clean[:10], "%Y-%m-%d")
                d_out = _dt.strptime(check_out_clean[:10], "%Y-%m-%d")
                if d_out > d_in:
                    valid_dates = True
                    nights = int((d_out - d_in).days)
            except Exception:
                valid_dates = False

        if inquiry_only and not valid_dates:
            from datetime import timedelta as _td
            from core.clock import get_current_date
            today_str = get_current_date()
            d_today = _dt.strptime(today_str, "%Y-%m-%d")
            check_in_clean = today_str
            check_out_clean = (d_today + _td(days=1)).strftime("%Y-%m-%d")
            nights = 1
        elif not valid_dates or adults <= 0:
            conn_b = get_db_connection()
            cur_b = conn_b.cursor()
            cur_b.execute("SELECT name FROM hotels WHERE id = %s", (branch_id,))
            hname_b = cur_b.fetchone()
            cur_b.close()
            conn_b.close()
            missing_fields = []
            if not valid_dates:
                missing_fields.extend(["ngày nhận phòng", "ngày trả phòng"])
            if adults <= 0:
                missing_fields.append("tổng số khách")
            _update_state({
                "branch": {"id": branch_id, "name": hname_b[0] if hname_b else "Chi nhánh Sen Việt"},
                "checkIn": check_in_clean if valid_dates else None,
                "checkOut": check_out_clean if valid_dates else None,
                "guests": {"adults": adults, "children": children},
                "roomQty": room_qty,
                "requestedRoomType": req_rtype,
                "availableRooms": [],
                "cardAction": None,
            })
            return json.dumps({
                "status": "missing_info",
                "missing": missing_fields,
                "recorded": {
                    "branch_id": branch_id,
                    "branch_name": hname_b[0] if hname_b else "",
                    "check_in": check_in_clean if valid_dates else None,
                    "check_out": check_out_clean if valid_dates else None,
                    "room_qty": room_qty,
                    "requested_room_type": req_rtype,
                    "guests_adults": adults if adults > 0 else None,
                },
                "message": (
                    f"Chưa thể kiểm tra phòng trống vì khách chưa cung cấp: {', '.join(missing_fields)}. "
                    "KHÔNG tự điền ngày mặc định, KHÔNG tự bịa số khách và KHÔNG gợi ý hạng phòng khác. "
                    "Hãy xác nhận ngắn gọn thông tin đã ghi nhận và chỉ hỏi phần còn thiếu."
                ),
            }, ensure_ascii=False)

        conn = get_db_connection()
        cur = conn.cursor()

        # Mốc thời gian check-in / check-out
        ci_time = f"{check_in_clean} 14:00:00" if " " not in check_in_clean else check_in_clean
        co_time = f"{check_out_clean} 12:00:00" if " " not in check_out_clean else check_out_clean
        from core.clock import get_current_date
        ci_date_str = str(check_in_clean)[:10]
        is_today_or_past = ci_date_str <= get_current_date()
        status_clause = "r.room_status = 'READY'" if is_today_or_past else "r.room_status NOT IN ('MAINTENANCE', 'CLEANING')"
        branch_timeout_mins = _get_branch_payment_timeout(cur, branch_id)

        # Truy vấn số lượng phòng trống thực tế theo từng room_type từ database (khớp 100% RoomServiceImpl)
        cur.execute(f"""
            WITH avail_rooms AS (
                SELECT
                    r.room_id,
                    r.room_type,
                    COALESCE(SUM(a.price), 0) AS amenities_price
                FROM rooms r
                JOIN floors f ON r.floor_id = f.floor_id
                JOIN buildings b ON f.building_id = b.building_id
                LEFT JOIN room_amenities ra ON ra.room_id = r.room_id
                LEFT JOIN amenities a ON a.amenity_id = ra.amenity_id
                WHERE b.hotel_id = %s
                  AND {status_clause}
                  AND NOT EXISTS (
                      SELECT 1
                      FROM booking_details bd
                      JOIN bookings bk ON bd.booking_id = bk.booking_id
                      WHERE bd.room_id = r.room_id
                        AND bk.booking_status IN (0, 1, 2)
                        AND bd.status NOT IN ('CHECKED_OUT', 'CANCELLED')
                        AND (bk.booking_status <> 0 OR bk.created_at >= NOW() - MAKE_INTERVAL(mins => %s))
                        AND bd.checkin_time < %s
                        AND bd.checkout_time > %s
                  )
                GROUP BY r.room_id, r.room_type
            )
            SELECT
                ar.room_type,
                COUNT(ar.room_id) AS available_count,
                MIN(ar.amenities_price) AS min_amenities_price
            FROM avail_rooms ar
            GROUP BY ar.room_type
        """, (branch_id, branch_timeout_mins, co_time, ci_time))

        avail_rows = cur.fetchall()
        real_avail = {row[0]: int(row[1]) for row in avail_rows}
        min_amenities_by_type = {row[0]: float(row[2] or 0) for row in avail_rows}

        # Fallback tiền tiện ích tối thiểu cho các hạng phòng tạm hết chỗ để không bị tụt về giá gốc
        cur.execute("""
            WITH all_rooms AS (
                SELECT r.room_id, r.room_type, COALESCE(SUM(a.price), 0) AS amenities_price
                FROM rooms r
                JOIN floors f ON r.floor_id = f.floor_id
                JOIN buildings b ON f.building_id = b.building_id
                LEFT JOIN room_amenities ra ON ra.room_id = r.room_id
                LEFT JOIN amenities a ON a.amenity_id = ra.amenity_id
                WHERE b.hotel_id = %s AND r.room_status NOT IN ('MAINTENANCE', 'CLEANING')
                GROUP BY r.room_id, r.room_type
            )
            SELECT room_type, MIN(amenities_price) FROM all_rooms GROUP BY room_type
        """, (branch_id,))
        for rtype_fb, amen_fb in cur.fetchall():
            if rtype_fb not in min_amenities_by_type:
                min_amenities_by_type[rtype_fb] = float(amen_fb or 0)

        cur.execute("""
            SELECT room_type, price
            FROM room_seasonal_rates
            WHERE hotel_id = %s AND start_date <= %s AND end_date >= %s
        """, (branch_id, ci_date_str, ci_date_str))
        seasonal_by_type = {row[0]: float(row[1]) for row in cur.fetchall() if row[1] is not None}



        



        # Nếu số khách > 4 hoặc khách yêu cầu đặt nhiều phòng (room_qty > 1)
        if adults > 4 or room_qty > 1:
            cur.execute(
                """
                SELECT room_type, base_price, standard_capacity, COALESCE(max_extra_guests, 0), COALESCE(room_area, 0)
                FROM branch_room_policies
                WHERE hotel_id = %s
                ORDER BY base_price ASC
                """,
                (branch_id,),
            )
            policies = cur.fetchall()
            cur.execute("SELECT name FROM hotels WHERE id = %s", (branch_id,))
            hname = cur.fetchone()
            cur.close()
            conn.close()

            branch_rooms = []
            for p in policies:
                rtype = p[0]
                std_cap = max(1, int(p[2] or 1))
                extra_cap = max(0, int(p[3] or 0))
                max_cap = int(std_cap + extra_cap)
                area_raw = float(p[4]) if len(p) > 4 and p[4] else 0.0
                area_val = int(area_raw) if area_raw == int(area_raw) else area_raw
                if adults > 0:
                    needed_qty = int(max(room_qty, (adults + max_cap - 1) // max_cap))
                else:
                    needed_qty = int(room_qty)

                avail_qty = int(real_avail.get(rtype, 0))
                base_unit = seasonal_by_type.get(rtype, float(p[1]) if p[1] else 0.0)
                amenities_unit = min_amenities_by_type.get(rtype, 0.0)
                unit_price = base_unit + amenities_unit
                total_per_night = unit_price * needed_qty
                total_for_stay = total_per_night * nights
                has_enough = bool(avail_qty > 0 and avail_qty >= needed_qty)

                branch_rooms.append({
                    "roomType": rtype,
                    "roomTypeName": f"Phòng {rtype} ({needed_qty} phòng)",
                    "basePricePerNight": base_unit,
                    "amenitiesPricePerNight": amenities_unit,
                    "pricePerNight": unit_price,
                    "priceBreakdown": f"{_format_vnd(unit_price)}/phòng/đêm",
                    "area": area_val,
                    "standardCapacity": std_cap,
                    "maxExtraGuests": extra_cap,
                    "maxCapacity": max_cap,
                    "capacityText": f"Chuẩn {std_cap} khách · Tối đa {max_cap} khách",
                    "suggestedRooms": needed_qty,
                    "nights": nights,
                    "totalPricePerNight": total_per_night,
                    "totalForStay": total_for_stay,
                    "totalForStayFormatted": f"{_format_vnd(total_for_stay)} ({needed_qty} phòng × {nights} đêm)",
                    "availableQty": avail_qty,
                    "isAvailable": has_enough,
                    "hasEnoughRooms": has_enough,
                })

            # Tôn trọng hạng phòng khách chọn và không hiện nút đặt cho số lượng vượt tồn kho
            if req_rtype:
                branch_rooms.sort(key=lambda r: (0 if r["roomType"] == req_rtype else 1, r["pricePerNight"]))
                req_match = next((r for r in branch_rooms if r["roomType"] == req_rtype), None)
                if req_match and req_match["hasEnoughRooms"]:
                    card_rooms = [req_match]
                else:
                    card_rooms = []
            else:
                card_rooms = [r for r in branch_rooms if r["hasEnoughRooms"]]

            _update_state({
                "branch": {"id": branch_id, "name": hname[0] if hname else "Chi nhánh Sen Việt"},
                "checkIn": check_in_clean,
                "checkOut": check_out_clean,
                "guests": {"adults": adults, "children": children},
                "currentStep": "SELECT_ROOM",
                "roomQty": room_qty,
                "requestedRoomType": req_rtype,
                "availableRooms": card_rooms,
                "cardAction": "SHOW_ROOM_OPTIONS" if card_rooms else None,
                "promoCode": None,
                "services": [],
                "isConfirmed": False,
            })

            insufficient = [
                {"roomType": r["roomType"], "availableQty": r["availableQty"], "requestedQty": r["suggestedRooms"]}
                for r in branch_rooms if not r["hasEnoughRooms"]
            ]
            msg_parts = [f"Đã kiểm tra phòng trống tại {hname[0] if hname else 'chi nhánh'} ({check_in_clean} đến {check_out_clean}, {nights} đêm)."]
            if req_rtype:
                req_match = next((r for r in branch_rooms if r["roomType"] == req_rtype), None)
                if req_match and not req_match["hasEnoughRooms"]:
                    msg_parts.append(
                        f"Hạng {req_rtype} khách chọn chỉ còn {req_match['availableQty']} phòng trống (khách yêu cầu {req_match['suggestedRooms']} phòng). "
                        "Hãy nêu rõ số phòng còn lại và đưa các lựa chọn thay thế (đặt số phòng còn lại, kết hợp hạng khác, đổi ngày hoặc chi nhánh khác)."
                    )

            return json.dumps({
                "status": "success",
                "is_multi_room": True,
                "requested_rooms": room_qty,
                "requested_room_type": req_rtype,
                "requested_adults": adults,
                "nights": nights,
                "branch_name": hname[0] if hname else "",
                "insufficient_types": insufficient,
                "available_room_types": branch_rooms,
                "message": " ".join(msg_parts),
            }, ensure_ascii=False)







        cur.execute(
            """
            SELECT room_type, base_price, standard_capacity, COALESCE(max_extra_guests, 0), COALESCE(room_area, 0)
            FROM branch_room_policies
            WHERE hotel_id = %s
            ORDER BY base_price ASC
            """,
            (branch_id,),
        )



        policies = cur.fetchall()



        



        cur.execute("SELECT name FROM hotels WHERE id = %s", (branch_id,))



        hname = cur.fetchone()



        cur.close()



        conn.close()



        



        rooms = []

        for p in policies:
            rtype = p[0]
            base_unit = seasonal_by_type.get(rtype, float(p[1]) if p[1] else 0.0)
            amenities_val = min_amenities_by_type.get(rtype, 0.0)
            price_val = base_unit + amenities_val
            price_breakdown = f"{_format_vnd(price_val)}/phòng/đêm"
            std_cap = int(p[2] or 0)
            extra_cap = int(p[3] or 0)
            area_raw = float(p[4]) if len(p) > 4 and p[4] else 0.0
            area_val = int(area_raw) if area_raw == int(area_raw) else area_raw
            max_cap = int(std_cap + extra_cap)
            avail_qty = int(real_avail.get(rtype, 0))
            has_enough = bool(avail_qty >= room_qty and avail_qty > 0)
            fits_standard = (adults == 0) or (std_cap >= adults)
            fits_with_extra = (not fits_standard) and (max_cap >= adults)
            is_recommended = has_enough and fits_standard

            if avail_qty <= 0:
                fit_note = "Hết phòng trong khoảng ngày này"
            elif not has_enough:
                fit_note = f"Chỉ còn {avail_qty} phòng trống (không đủ {room_qty} phòng)"
            elif fits_standard:
                fit_note = f"Chuẩn {std_cap} khách · Tối đa {max_cap} khách"
            elif fits_with_extra:
                fit_note = f"Chuẩn {std_cap} khách · Tối đa {max_cap} khách (có phụ thu khách thêm)"
            else:
                fit_note = f"Tối đa {max_cap} khách/phòng (cần đặt thêm phòng cho {adults} khách)"

            total_for_stay = price_val * room_qty * nights
            rooms.append({
                "roomType": rtype,
                "roomTypeName": f"Phòng {rtype}",
                "basePricePerNight": base_unit,
                "amenitiesPricePerNight": amenities_val,
                "pricePerNight": price_val,
                "priceBreakdown": price_breakdown,
                "area": area_val,
                "standardCapacity": std_cap,
                "maxExtraGuests": extra_cap,
                "maxCapacity": max_cap,
                "capacityText": f"Chuẩn {std_cap} khách · Tối đa {max_cap} khách",
                "nights": nights,
                "totalForStay": total_for_stay,
                "totalForStayFormatted": f"{_format_vnd(total_for_stay)} ({room_qty} phòng × {nights} đêm)",
                "availableQty": avail_qty,
                "isAvailable": has_enough,
                "hasEnoughRooms": has_enough,
                "recommended": is_recommended,
                "fitsWithExtra": fits_with_extra,
                "fitNote": fit_note,
            })

        rooms.sort(
            key=lambda item: (
                0 if (req_rtype and item["roomType"] == req_rtype) else 1,
                0 if item["recommended"] else (1 if item["isAvailable"] and item["fitsWithExtra"] else (2 if item["isAvailable"] else 3)),
                item["pricePerNight"],
            )
        )

        if req_rtype:
            req_match = next((r for r in rooms if r["roomType"] == req_rtype), None)
            card_rooms = [req_match] if (req_match and req_match["hasEnoughRooms"]) else []
        else:
            card_rooms = [r for r in rooms if r["hasEnoughRooms"]]

        if inquiry_only and not valid_dates:
            _update_state({
                "branch": {"id": branch_id, "name": hname[0] if hname else "Chi nhánh Sen Việt"},
                "hotelId": branch_id,
                "checkIn": None,
                "checkOut": None,
                "guests": {"adults": adults, "children": children},
                "roomQty": 1,
                "requestedRoomType": req_rtype,
                "availableRooms": [],
                "cardAction": None,
            })
            return json.dumps({
                "status": "success",
                "is_inquiry_only": True,
                "as_of_date": check_in_clean,
                "branch_id": branch_id,
                "branch_name": hname[0] if hname else "",
                "requested_room_type": req_rtype,
                "rooms": rooms,
                "message": (
                    "Khách CHỈ ĐANG HỎI THAM KHẢO số lượng phòng/thông tin phòng hiện có (chưa có ý định đặt phòng). "
                    "Hãy trả lời ngắn gọn, trực tiếp số lượng phòng trống hiện tại (tính tại thời điểm hiện tại), giá/phòng/đêm và sức chứa; "
                    "KHÔNG nói 'đã ghi nhận yêu cầu đặt phòng' và KHÔNG hỏi số khách."
                ),
            }, ensure_ascii=False)

        _update_state({
            "branch": {"id": branch_id, "name": hname[0] if hname else "Chi nhánh Sen Việt"},
            "hotelId": branch_id,
            "checkIn": check_in_clean,
            "checkOut": check_out_clean,
            "guests": {"adults": adults, "children": children},
            "currentStep": "SELECT_ROOM",
            "roomQty": room_qty,
            "requestedRoomType": req_rtype,
            "availableRooms": card_rooms,
            "paymentTimeoutMinutes": branch_timeout_mins,
            "cardAction": "SHOW_ROOM_OPTIONS" if card_rooms else None,
            "promoCode": None,
            "services": [],
            "isConfirmed": False,
            "bookingId": None,
            "orderId": None,
            "orderCode": None,
            "qrUrl": None,
            "checkoutUrl": None,
            "status": "IDLE",
            "paymentMethod": None,
        })

        return json.dumps({
            "status": "success",
            "branch_id": branch_id,
            "branch_name": hname[0] if hname else "",
            "check_in": check_in_clean,
            "check_out": check_out_clean,
            "nights": nights,
            "requested_rooms": room_qty,
            "requested_room_type": req_rtype,
            "rooms": rooms,



        }, ensure_ascii=False)



    except Exception as e:



        return json.dumps({"status": "error", "message": str(e)}, ensure_ascii=False)







def list_services(branch_id: int) -> str:



    """Lấy danh sách các dịch vụ đi kèm của chi nhánh."""



    try:



        conn = get_db_connection()
        cur = conn.cursor()
        if branch_id and int(branch_id) > 0:
            cur.execute(
                "SELECT service_id, name, price, unit FROM services WHERE active = true AND (hotel_id = %s OR hotel_id IS NULL) ORDER BY (hotel_id IS NULL), service_id",
                (int(branch_id),),
            )
        else:
            cur.execute("SELECT service_id, name, price, unit FROM services WHERE active = true ORDER BY service_id")
        rows = cur.fetchall()



        cur.close()



        conn.close()



        



        services = [{"id": r[0], "name": r[1], "price": float(r[2]), "unit": r[3]} for r in rows]



        _update_state({"currentStep": "SELECT_SERVICES", "availableServices": services})



        return json.dumps({"status": "success", "data": services}, ensure_ascii=False)



    except Exception as e:



        return json.dumps({"status": "error", "message": str(e)}, ensure_ascii=False)







def update_guest_info(name: str, phone: str, email: str) -> str:



    """Cập nhật thông tin liên hệ của khách hàng."""



    _update_state({



        "guestInfo": {"name": name, "phone": phone, "email": email},



        "currentStep": "SUMMARY_PROMO"



    })



    return json.dumps({"status": "success", "message": "Đã cập nhật thông tin khách hàng."})







def select_room_and_services(room_type_id: str, room_qty: int, service_ids: list) -> str:
    """Khách hàng chốt loại phòng và số lượng phòng cùng các dịch vụ đi kèm."""
    sid = current_session_id.get()
    if sid:
        st = state_manager.get_state(sid)
        if not getattr(st, "isAuthenticated", False):
            return json.dumps({
                "status": "error",
                "code": "LOGIN_REQUIRED",
                "message": "CHÍNH SÁCH KHÁCH VÃNG LAI: Khách hàng hiện chưa đăng nhập tài khoản (isAuthenticated = False). Theo quy định của hệ thống Sen Việt Luxury, khách vãng lai chỉ được hỏi thăm thông tin, tra cứu phòng trống, giá phòng, dịch vụ và ưu đãi. Để tiến hành giữ chỗ hoặc đặt phòng thực tế, bạn BẮT BUỘC phải lịch sự mời khách hàng bấm nút [Đăng nhập] ở góc trên bên phải màn hình (hoặc bấm vào nút Đặt phòng trên thẻ để chuyển sang trang Đăng nhập) rồi mới tiếp tục đặt phòng!"
            }, ensure_ascii=False)
        if not st.checkIn or not st.checkOut or int((st.guests or {}).get("adults") or 0) <= 0:
            return json.dumps({
                "status": "error",
                "code": "MISSING_INFO",
                "message": "Chưa có đầy đủ ngày nhận/trả hoặc tổng số khách. Vui lòng hỏi khách thông tin còn thiếu trước khi chọn phòng."
            }, ensure_ascii=False)




    qty = int(room_qty) if room_qty else 1



    _update_state({



        "roomType": {"id": room_type_id},



        "roomQty": max(1, qty),



        "services": [{"id": sid, "quantity": 1} for sid in service_ids],
        "currentStep": "GET_GUEST_INFO",
        "bookingId": None,
        "orderId": None,
        "orderCode": None,
        "qrUrl": None,
        "checkoutUrl": None,
        "status": "IDLE",
        "paymentMethod": None



    })



    return json.dumps({



        "status": "success",



        "room_type": room_type_id,



        "room_qty": max(1, qty),



        "message": f"Đã ghi nhận đặt {max(1, qty)} phòng {room_type_id} và dịch vụ. Chuyển sang xin thông tin khách hàng."



    }, ensure_ascii=False)







def _get_customer_used_promo_codes(cur, cust_id=None, guest_email=None, guest_phone=None) -> set:
    """Lấy tất cả mã khuyến mãi đã được khách hàng sử dụng theo user_promotion_usage, customer_promotions và bookings."""
    cust_ids = set()
    if cust_id:
        cust_ids.add(str(cust_id).strip())
    if guest_email:
        cur.execute("SELECT customer_id FROM customers WHERE LOWER(email) = LOWER(%s)", (guest_email.strip(),))
        cust_ids.update(str(r[0]) for r in cur.fetchall() if r[0])
    if guest_phone:
        cur.execute("SELECT customer_id FROM customers WHERE phone = %s", (guest_phone.strip(),))
        cust_ids.update(str(r[0]) for r in cur.fetchall() if r[0])

    used_codes = set()
    if not cust_ids:
        return used_codes

    id_list = list(cust_ids)
    cur.execute(
        "SELECT DISTINCT UPPER(promotion_code) FROM user_promotion_usage WHERE customer_id = ANY(%s)",
        (id_list,),
    )
    used_codes.update(r[0] for r in cur.fetchall() if r[0])

    cur.execute("""
        SELECT DISTINCT UPPER(p.code)
        FROM customer_promotions cp
        JOIN promotions p ON cp.promotion_id = p.id
        WHERE cp.customer_id = ANY(%s)
          AND (cp.is_used = true OR cp.booking_id IS NOT NULL)
    """, (id_list,))
    used_codes.update(r[0] for r in cur.fetchall() if r[0])

    cur.execute("""
        SELECT DISTINCT UPPER(p.code)
        FROM bookings b
        JOIN promotions p ON b.promotion_id = p.id
        WHERE b.customer_id = ANY(%s)
          AND (b.booking_status IS NULL OR b.booking_status NOT IN (2, 3, 4, 5))
    """, (id_list,))
    used_codes.update(r[0] for r in cur.fetchall() if r[0])
    return used_codes


def list_valid_promotions() -> str:
    """Lấy danh sách các mã khuyến mãi ĐỦ ĐIỀU KIỆN áp dụng cho phiên đặt phòng hiện tại (lọc bỏ mã đã dùng hoặc chưa đạt điều kiện)."""
    try:
        from core.state_manager import state_manager
        from core.context import current_session_id
        from core.clock import get_current_date

        sid = current_session_id.get()
        st = state_manager.get_state(sid) if sid else None
        branch_id = getattr(st, "hotelId", None) if st else None
        cust_id = getattr(st, "customerId", None) if st else None
        guest_email = (st.guestInfo.get("email") if st and getattr(st, "guestInfo", None) else None)
        guest_phone = (st.guestInfo.get("phone") if st and getattr(st, "guestInfo", None) else None)
        selected_rooms = getattr(st, "selectedRooms", None) or []
        selected_services = getattr(st, "selectedServices", None) or []

        room_subtotal = sum(
            float(r.get("pricePerNight") or r.get("price") or 0)
            * max(1, int(r.get("nights") or 1))
            * max(1, int(r.get("quantity") or 1))
            for r in selected_rooms
            if isinstance(r, dict)
        )
        service_subtotal = sum(
            float(s.get("price") or 0) * max(1, int(s.get("quantity") or 1))
            for s in selected_services
            if isinstance(s, dict)
        )
        booking_total = room_subtotal + service_subtotal
        has_order_context = bool(selected_rooms) or booking_total > 0

        conn = get_db_connection()
        cur = conn.cursor()

        used_codes = _get_customer_used_promo_codes(cur, cust_id, guest_email, guest_phone)

        cur.execute("""
            SELECT p.code, p.discount_value, p.discount_type, p.type, p.description,
                   p.min_booking_value, p.min_room_value, p.min_service_value,
                   p.max_discount_amount, p.hotel_id, h.name,
                   p.start_date, p.end_date, p.usage_limit, p.used_count
            FROM promotions p
            LEFT JOIN hotels h ON p.hotel_id = h.id
            WHERE p.status = 'ACTIVE' AND (p.deleted IS FALSE OR p.deleted IS NULL)
            ORDER BY p.hotel_id NULLS LAST, p.code
        """)
        rows = cur.fetchall()
        cur.close()
        conn.close()

        today_str = get_current_date()
        eligible_promos = []
        excluded_promos = []

        for r in rows:
            (code, dval, dtype, ptype, desc, min_b, min_r, min_s, max_d,
             p_hotel_id, p_hotel_name, s_date, e_date, u_limit, u_count) = r
            code_up = (code or "").strip().upper()
            reason = None

            if code_up in used_codes:
                reason = "Đã sử dụng"
            elif s_date and str(s_date)[:10] > today_str:
                reason = "Chưa đến thời gian áp dụng"
            elif e_date and str(e_date)[:10] < today_str:
                reason = "Đã hết hạn"
            elif u_limit is not None and u_count is not None and int(u_count) >= int(u_limit):
                reason = "Đã hết lượt sử dụng"
            elif p_hotel_id is not None and branch_id and int(p_hotel_id) != int(branch_id):
                reason = f"Chỉ áp dụng tại {p_hotel_name or 'chi nhánh khác'}"
            elif has_order_context:
                if (ptype or "").upper() == "SERVICE" and service_subtotal <= 0:
                    reason = "Cần chọn thêm dịch vụ đi kèm"
                elif min_b and float(min_b) > 0 and booking_total < float(min_b):
                    reason = f"Đơn tối thiểu {int(float(min_b)):,}đ (hiện tại {int(booking_total):,}đ)".replace(",", ".")
                elif min_r and float(min_r) > 0 and room_subtotal < float(min_r):
                    reason = f"Tiền phòng tối thiểu {int(float(min_r)):,}đ".replace(",", ".")
                elif min_s and float(min_s) > 0 and service_subtotal < float(min_s):
                    reason = f"Tiền dịch vụ tối thiểu {int(float(min_s)):,}đ".replace(",", ".")

            item = {
                "code": code,
                "discountValue": float(dval or 0),
                "discountType": dtype or "PERCENTAGE",
                "type": ptype,
                "description": desc,
                "hotelId": p_hotel_id,
                "hotelName": p_hotel_name or "Toàn hệ thống",
                "minBookingValue": float(min_b or 0),
            }
            if reason:
                item["reason"] = reason
                excluded_promos.append(item)
            else:
                eligible_promos.append(item)

        _update_state({"currentStep": "SUMMARY_PROMO", "availablePromotions": eligible_promos})
        instruction = (
            "CHỈ đề xuất cho khách các mã nằm trong 'data'. Tuyệt đối KHÔNG gợi ý mã đã dùng hoặc chưa đủ điều kiện."
            if eligible_promos
            else "Hiện khách hàng chưa có mã ưu đãi nào khả dụng hoặc chưa sử dụng cho đơn này. Tuyệt đối KHÔNG gợi ý mã đã dùng; hãy báo khách không có mã phù hợp hiện tại và tiếp tục xác nhận đặt phòng hoặc thanh toán theo giá gốc."
        )
        return json.dumps({
            "status": "success",
            "data": eligible_promos,
            "excludedCount": len(excluded_promos),
            "instruction": instruction,
        }, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)}, ensure_ascii=False)







def apply_promotion(promo_code: str) -> str:



    """Kiểm tra và áp dụng mã khuyến mãi vào đơn hàng."""



    if not promo_code or not promo_code.strip():



        return json.dumps({"status": "error", "message": "Vui lòng cung cấp mã khuyến mãi hợp lệ."}, ensure_ascii=False)



        



    code_clean = promo_code.strip().upper()



    



    # Kiểm tra xem khách hàng hiện tại đã từng dùng mã này chưa (user_promotion_usage / customer_promotions / bookings)
    try:
        from core.state_manager import state_manager
        from core.context import current_session_id
        sid = current_session_id.get()
        st = state_manager.get_state(sid) if sid else None
        cust_id = getattr(st, "customerId", None) if st else None
        guest_email = (st.guestInfo.get("email") if st and getattr(st, "guestInfo", None) else None)
        guest_phone = (st.guestInfo.get("phone") if st and getattr(st, "guestInfo", None) else None)
        conn_chk = get_db_connection()
        cur_chk = conn_chk.cursor()
        used_codes = _get_customer_used_promo_codes(cur_chk, cust_id, guest_email, guest_phone)
        cur_chk.close()
        conn_chk.close()
        if code_clean in used_codes:
            return json.dumps({
                "status": "error",
                "valid": False,
                "message": f"Bạn đã sử dụng mã ưu đãi '{code_clean}' cho một đơn đặt phòng trước đó rồi. Mỗi khách hàng chỉ được áp dụng mã này 1 lần."
            }, ensure_ascii=False)
    except Exception as chk_err:
        print(f"[apply_promotion] Usage check warning: {chk_err}")

    # Cho phép mã thử nghiệm DEMO2K



    if code_clean == "DEMO2K":



        _update_state({"promoCode": "DEMO2K"})



        return json.dumps({



            "status": "success",



            "valid": True,



            "code": "DEMO2K",



            "message": "Mã thử nghiệm DEMO2K hợp lệ (áp dụng thanh toán thử nghiệm 2.000 VNĐ)."



        }, ensure_ascii=False)







    try:



        from core.clock import get_current_date



        today = get_current_date() # Ví dụ '2026-10-13'



        



        conn = get_db_connection()



        cur = conn.cursor()



        cur.execute("""



            SELECT p.code, p.name, p.status, p.start_date, p.end_date, p.discount_value, p.discount_type, p.min_booking_value, p.usage_limit, p.used_count, p.hotel_id, h.name



            FROM promotions p
            LEFT JOIN hotels h ON p.hotel_id = h.id



            WHERE UPPER(p.code) = %s AND (p.deleted IS FALSE OR p.deleted IS NULL)



        """, (code_clean,))



        row = cur.fetchone()



        cur.close()



        conn.close()







        if not row:



            return json.dumps({



                "status": "error",



                "valid": False,



                "code": code_clean,



                "message": f"Mã khuyến mãi '{promo_code}' không tồn tại trên hệ thống. Quý khách vui lòng kiểm tra lại mã hoặc tiếp tục đặt phòng theo giá gốc."



            }, ensure_ascii=False)







        code, name, status, s_date, e_date, d_val, d_type, min_val, u_limit, u_count, promo_hotel_id, promo_hotel_name = row



        s_date_str = str(s_date)[:10] if s_date else ""



        e_date_str = str(e_date)[:10] if e_date else ""







        if status == "EXPIRED" or (e_date_str and e_date_str < today):



            return json.dumps({



                "status": "error",



                "valid": False,



                "code": code,



                "message": f"Mã khuyến mãi '{code}' ({name}) đã hết hạn sử dụng vào ngày {e_date_str}. Mã này hiện không còn hiệu lực. Quý khách vui lòng sử dụng mã khác hoặc thanh toán theo giá niêm yết."



            }, ensure_ascii=False)







        if status in ["INACTIVE", "DISABLED"]:



            return json.dumps({



                "status": "error",



                "valid": False,



                "code": code,



                "message": f"Mã khuyến mãi '{code}' hiện đang tạm khóa hoặc là mã nội bộ không thể áp dụng cho khách hàng trực tuyến. Quý khách vui lòng sử dụng mã khuyến mãi khác."



            }, ensure_ascii=False)







        if s_date_str and s_date_str > today:



            return json.dumps({



                "status": "error",



                "valid": False,



                "code": code,



                "message": f"Mã khuyến mãi '{code}' chưa đến thời gian áp dụng (bắt đầu từ ngày {s_date_str})."



            }, ensure_ascii=False)







        if u_limit and u_count and u_count >= u_limit:



            return json.dumps({



                "status": "error",



                "valid": False,



                "code": code,



                "message": f"Mã khuyến mãi '{code}' đã hết lượt sử dụng."



            }, ensure_ascii=False)







        # Kiểm tra phạm vi chi nhánh của mã khuyến mãi
        try:
            from core.state_manager import state_manager as _sm
            from core.context import current_session_id as _csid
            _st = _sm.get_state(_csid.get()) if _csid.get() else None
            selected_branch_id = (_st.branch.get("id") if _st and getattr(_st, "branch", None) else None)
            if promo_hotel_id is not None and selected_branch_id is not None and int(promo_hotel_id) != int(selected_branch_id):
                return json.dumps({
                    "status": "error",
                    "valid": False,
                    "code": code,
                    "message": f"Mã khuyến mãi '{code}' chỉ áp dụng riêng cho chi nhánh {promo_hotel_name or f'#{promo_hotel_id}'}, không áp dụng cho chi nhánh bạn đang chọn."
                }, ensure_ascii=False)
            if min_val and float(min_val) > 0 and _st:
                est_total = float(getattr(_st, "amountToPay", 0) or 0)
                if est_total > 0 and est_total < float(min_val):
                    return json.dumps({
                        "status": "error",
                        "valid": False,
                        "code": code,
                        "minBookingValue": float(min_val),
                        "message": f"Mã khuyến mãi '{code}' yêu cầu giá trị đơn tối thiểu {int(min_val):,} VNĐ (đơn hiện tại khoảng {int(est_total):,} VNĐ nên chưa đủ điều kiện áp dụng)."
                    }, ensure_ascii=False)
        except Exception:
            pass

        # Hợp lệ -> cập nhật vào session state



        _update_state({"promoCode": code})



        discount_desc = f"{d_val:g}%" if str(d_type or "").upper() == "PERCENTAGE" else f"{int(d_val):,} VNĐ"



        return json.dumps({



            "status": "success",



            "valid": True,



            "code": code,



            "discount": discount_desc,



            "minBookingValue": float(min_val or 0),



            "message": f"Áp dụng thành công mã khuyến mãi '{code}' ({name}), giảm {discount_desc} cho đơn đặt phòng của quý khách."



        }, ensure_ascii=False)







    except Exception as e:
        print(f"[apply_promotion] DB validation error: {e}")
        return json.dumps({
            "status": "error",
            "valid": False,
            "code": code_clean,
            "message": f"Không thể kiểm tra điều kiện mã khuyến mãi '{code_clean}' lúc này. Vui lòng thử lại hoặc đặt phòng theo giá gốc."
        }, ensure_ascii=False)







def calculate_price(room_price: float, nights: int, room_qty: int, promo_code: str = None) -> str:



    """Tính toán tổng tiền tạm tính dựa trên giá thực tế (có tính theo mùa)."""



    from datetime import datetime, timedelta



    try:



        state = state_manager.get_state(current_session_id.get())



        branch_id = state.branch.get('id', 1) if state.branch else 1
        room_type = state.roomType.get('id', 'STANDARD') if state.roomType else 'STANDARD'
        check_in = state.checkIn if state.checkIn else datetime.now().strftime('%Y-%m-%d')
        check_out = state.checkOut if state.checkOut else (datetime.now() + timedelta(days=nights)).strftime('%Y-%m-%d')
        room_qty = max(1, int(room_qty or getattr(state, "roomQty", 1) or 1))
        effective_promo = (promo_code or getattr(state, "promoCode", None) or "").strip() or None

        start_date = datetime.strptime(check_in, '%Y-%m-%d')
        end_date = datetime.strptime(check_out, '%Y-%m-%d')
        nights = max(1, (end_date - start_date).days)

        conn = get_db_connection()
        cur = conn.cursor()

        # 1. Lấy chính sách chi nhánh (base_price + phụ thu người lớn/trẻ em) để khớp 100% với BookingServiceImpl
        cur.execute("""
            SELECT base_price, standard_capacity, max_extra_guests, extra_adult_fee, extra_child_fee
            FROM branch_room_policies
            WHERE hotel_id = %s AND UPPER(room_type) = UPPER(%s)
            LIMIT 1
        """, (branch_id, room_type))
        policy_row = cur.fetchone()
        policy_base_price = float(policy_row[0]) if policy_row and policy_row[0] is not None else float(room_price or 0)
        std_cap = int(policy_row[1]) if policy_row and policy_row[1] is not None else 2
        max_extra = int(policy_row[2]) if policy_row and policy_row[2] is not None else 0
        extra_adult_fee = float(policy_row[3] or 0) if policy_row else 0.0
        extra_child_fee = float(policy_row[4] or 0) if policy_row else 0.0

        # 2. Lấy tiền tiện ích (amenities) của đúng các phòng sẽ được create_booking chọn
        from core.clock import get_current_date
        ci_ts = f"{check_in}T14:00:00"
        co_ts = f"{check_out}T12:00:00"
        calc_timeout_mins = _get_branch_payment_timeout(cur, branch_id)
        calc_status_clause = "r.room_status = 'READY'" if str(check_in)[:10] <= get_current_date() else "r.room_status NOT IN ('MAINTENANCE', 'CLEANING')"
        cur.execute(f"""
            SELECT r.room_id, COALESCE(SUM(a.price), 0) AS amenities_price
            FROM rooms r
            JOIN floors f ON r.floor_id = f.floor_id
            JOIN buildings b ON f.building_id = b.building_id
            LEFT JOIN room_amenities ra ON ra.room_id = r.room_id
            LEFT JOIN amenities a ON a.amenity_id = ra.amenity_id
            WHERE b.hotel_id = %s
              AND {calc_status_clause}
              AND UPPER(r.room_type) = UPPER(%s)
              AND r.room_id NOT IN (
                  SELECT bd.room_id
                  FROM booking_details bd
                  JOIN bookings bk ON bd.booking_id = bk.booking_id
                  WHERE bd.status NOT IN ('CHECKED_OUT', 'CANCELLED')
                    AND bk.booking_status IN (0, 1, 2)
                    AND (bk.booking_status <> 0 OR bk.created_at >= NOW() - MAKE_INTERVAL(mins => %s))
                    AND bd.checkin_time < %s
                    AND bd.checkout_time > %s
              )
            GROUP BY r.room_id
            ORDER BY amenities_price ASC, r.room_id ASC
            LIMIT %s
        """, (branch_id, room_type, calc_timeout_mins, co_ts, ci_ts, room_qty))
        candidate_rooms = cur.fetchall()
        amenities_per_night_total = sum(float(r[1] or 0) for r in candidate_rooms)

        # 3. Tính phụ thu khách phát sinh (khớp RoomPricingCalculator.java & ChatbotBookingServiceImpl.java)
        guests_info = getattr(state, "guests", None) or {}
        total_adults = max(1, int(guests_info.get("adults") or (2 * room_qty)))
        total_children = max(0, int(guests_info.get("children") or 0))
        base_adults = total_adults // room_qty
        rem_adults = total_adults % room_qty
        base_children = total_children // room_qty
        rem_children = total_children % room_qty
        extra_fee_per_night_total = 0.0
        for idx in range(room_qty):
            r_adults = base_adults + (1 if idx < rem_adults else 0)
            r_children = base_children + (1 if idx < rem_children else 0)
            if r_adults == 0 and total_adults > 0:
                r_adults = 1
            total_guests = r_adults + r_children
            if total_guests > std_cap:
                covered_adults = min(r_adults, std_cap)
                rem_std_slots = std_cap - covered_adults
                ex_adults = max(0, r_adults - covered_adults)
                ex_children = max(0, r_children - rem_std_slots)
                if ex_adults + ex_children <= max_extra:
                    extra_fee_per_night_total += ex_adults * extra_adult_fee + ex_children * extra_child_fee

        # 4. Cộng dồn tiền phòng từng đêm (seasonal rate hoặc base_price) + amenities + phụ thu khách
        current = start_date
        room_base_subtotal = 0.0
        amenities_subtotal = 0.0
        extra_guest_fee_subtotal = 0.0
        true_room_subtotal = 0.0
        while current < end_date:
            cur.execute("""
                SELECT price FROM room_seasonal_rates
                WHERE hotel_id = %s AND UPPER(room_type) = UPPER(%s)
                  AND start_date <= %s AND end_date >= %s
                LIMIT 1
            """, (branch_id, room_type, current.strftime('%Y-%m-%d'), current.strftime('%Y-%m-%d')))
            row = cur.fetchone()
            base_daily = float(row[0]) if row and row[0] is not None else policy_base_price
            room_base_subtotal += base_daily * room_qty
            amenities_subtotal += amenities_per_night_total
            extra_guest_fee_subtotal += extra_fee_per_night_total
            true_room_subtotal += (base_daily * room_qty) + amenities_per_night_total + extra_fee_per_night_total
            current += timedelta(days=1)

        cur.close()
        conn.close()

        room_subtotal = true_room_subtotal
        subtotal = true_room_subtotal

        # Calculate services from state
        services_total = 0

        if state.services and len(state.services) > 0:
            conn = get_db_connection()
            cur = conn.cursor()
            qty_by_id = {str(s["id"]).strip(): max(1, int(s.get("quantity", 1))) for s in state.services if s.get("id") is not None}
            service_ids = list(qty_by_id.keys())
            if service_ids:
                cur.execute("SELECT service_id::text, price FROM services WHERE service_id::text = ANY(%s)", (service_ids,))
                rows = cur.fetchall()
                for sid_val, price_val in rows:
                    services_total += float(price_val or 0) * qty_by_id.get(str(sid_val).strip(), 1)
            cur.close()
            conn.close()

        subtotal += services_total

        discount = 0

        if effective_promo:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute(
                "SELECT discount_value, discount_type, type, max_discount_amount, min_booking_value, hotel_id FROM promotions WHERE UPPER(code) = UPPER(%s) AND status = 'ACTIVE' AND (deleted = FALSE OR deleted IS NULL)",
                (effective_promo,),
            )
            promo = cur.fetchone()
            cur.close()
            conn.close()

            if promo:
                val, d_type, p_scope, max_val, min_booking, p_hotel_id = promo
                val = float(val or 0)
                d_type_u = str(d_type or "").upper()
                p_scope_u = str(p_scope or "TOTAL").upper()
                max_val_f = float(max_val) if max_val else float("inf")
                min_booking_f = float(min_booking or 0)

                hotel_ok = p_hotel_id is None or int(p_hotel_id) == int(branch_id)
                min_ok = subtotal >= min_booking_f if min_booking_f > 0 else True
                if hotel_ok and min_ok:
                    base_amt = (
                        services_total
                        if p_scope_u == "SERVICE"
                        else (subtotal if p_scope_u == "TOTAL" else room_subtotal)
                    )
                    if d_type_u == "PERCENTAGE" or "PERCENT" in p_scope_u:
                        discount = min(round(base_amt * (val / 100.0)), max_val_f)
                    else:
                        discount = min(val, base_amt)
                    discount = min(discount, subtotal)

        if effective_promo and effective_promo.upper() == "DEMO2K":
            discount = max(0, subtotal - 2000)
            total = 2000
        else:
            total = max(0, subtotal - discount)

        sid = current_session_id.get()
        if sid:
            state_manager.update_state(sid, {"amountToPay": float(total)})

        total_formatted = f"{int(round(total)):,}".replace(",", ".") + " VNĐ"

        return json.dumps({
            "status": "success",
            "room_base_subtotal": room_base_subtotal,
            "amenities_subtotal": amenities_subtotal,
            "extra_guest_fee_subtotal": extra_guest_fee_subtotal,
            "room_subtotal": room_subtotal,
            "services_total": services_total,
            "subtotal": subtotal,
            "discount": discount,
            "total": total,
            "total_formatted": total_formatted,
        }, ensure_ascii=False)



    except Exception as e:



        return json.dumps({"status": "error", "message": str(e)}, ensure_ascii=False)








def confirm_booking() -> str:
    """Xác nhận đặt phòng từ khách hàng. Bắt buộc gọi khi khách hàng đã xem tóm tắt thông tin đơn phòng và nói 'xác nhận', 'đồng ý', 'chốt đơn', 'ok đặt' hoặc bấm nút xác nhận đặt phòng."""
    sid = current_session_id.get()
    if sid:
        st = state_manager.get_state(sid)
        if not getattr(st, "isAuthenticated", False):
            return json.dumps({
                "status": "error",
                "code": "LOGIN_REQUIRED",
                "message": "CHÍNH SÁCH KHÁCH VÃNG LAI: Khách hàng hiện chưa đăng nhập tài khoản! Vui lòng lịch sự yêu cầu khách hàng Đăng nhập tài khoản trên website trước khi xác nhận giữ phòng."
            }, ensure_ascii=False)
    _update_state({"isConfirmed": True, "currentStep": "CONFIRM_BOOKING"})
    return json.dumps({
        "status": "success",
        "message": "Đã ghi nhận khách hàng XÁC NHẬN ĐẶT PHÒNG thành công! Bây giờ bạn có thể gọi create_booking để chốt đơn tạo mã booking và tạo mã QR thanh toán PayOS."
    }, ensure_ascii=False)

def create_booking(payment_method: str) -> str:



    """Chốt đơn tạo booking. payment_method có thể là 'BANK_TRANSFER' hoặc 'CASH'."""



    try:



        from core.state_manager import state_manager



        from core.context import current_session_id



        import urllib.request



        import traceback



        



        sid = current_session_id.get()



        state = state_manager.get_state(sid)

        # GUARD: Chính sách khách vãng lai - bắt buộc đăng nhập mới được đặt phòng!
        if not getattr(state, "isAuthenticated", False):
            return json.dumps({
                "status": "error",
                "code": "LOGIN_REQUIRED",
                "message": "KHÔNG THỂ TẠO BOOKING VÌ KHÁCH HÀNG CHƯA ĐĂNG NHẬP (Khách vãng lai)! Vui lòng thông báo lịch sự: Quý khách vui lòng Đăng nhập tài khoản trên website Sen Việt Luxury để tiếp tục giữ phòng và nhận mã thanh toán QR nhé ạ!"
            }, ensure_ascii=False)

        # GUARD: Bắt buộc khách hàng phải xác nhận trước khi tạo booking!
        if not getattr(state, "isConfirmed", False):
            return json.dumps({
                "status": "error",
                "message": "CHƯA THỂ TẠO BOOKING VÌ KHÁCH HÀNG CHƯA XÁC NHẬN! Bạn BẮT BUỘC phải thực hiện đủ các bước: 1) Hỏi khách có muốn dùng thêm dịch vụ nào không (list_services). 2) Hỏi khách có mã ưu đãi / voucher nào muốn dùng không (list_valid_promotions). 3) Tóm tắt chi tiết booking kèm tổng tiền và hỏi khách: 'Anh/chị vui lòng kiểm tra và xác nhận để em tiến hành đặt phòng nhé ạ!'. TUYỆT ĐỐI KHÔNG TỰ Ý CHỐT ĐƠN khi khách chưa nói xác nhận!"
            }, ensure_ascii=False)








        branch_id = state.branch.get('id')



        check_in = state.checkIn + "T14:00:00" if state.checkIn else "2026-10-15T14:00:00"



        check_out = state.checkOut + "T12:00:00" if state.checkOut else "2026-10-16T12:00:00"



        room_type = state.roomType.get('id', 'STANDARD')



        room_qty = state.roomQty if state.roomQty else 1



        adults = int((state.guests or {}).get('adults') or 0)
        if adults <= 0:
            return json.dumps({
                "status": "error",
                "message": "Chưa có thông tin tổng số khách. Vui lòng hỏi khách số lượng người lớn/trẻ em trước khi tạo đơn."
            }, ensure_ascii=False)



        children = state.guests.get('children', 0)



        guest_name = state.guestInfo.get('name', 'Khách Ẩn Danh')



        guest_phone = state.guestInfo.get('phone', '0000000000')



        guest_email = state.guestInfo.get('email')



        



        # Tự động tìm email từ PostgreSQL nếu khách chưa nhập email



        if not guest_email and guest_phone and guest_phone != '0000000000':



            try:



                conn_mail = get_db_connection()



                cur_mail = conn_mail.cursor()



                cur_mail.execute("SELECT email FROM customers WHERE phone = %s AND email IS NOT NULL AND email != '' LIMIT 1", (guest_phone,))



                r_mail = cur_mail.fetchone()



                if r_mail and r_mail[0]:



                    guest_email = r_mail[0]



                else:



                    cur_mail.execute("""
                        SELECT a.email
                        FROM account a
                        JOIN customers c ON c.account_id = a.account_id
                        WHERE c.phone = %s AND a.email IS NOT NULL AND a.email != ''
                        LIMIT 1
                    """, (guest_phone,))



                    r_acc = cur_mail.fetchone()



                    if r_acc and r_acc[0]:



                        guest_email = r_acc[0]



                cur_mail.close()



                conn_mail.close()



            except Exception:



                pass



        



        if not guest_email:



            guest_email = f"{guest_phone}@guest.senviet.vn" if guest_phone != '0000000000' else 'contact@senviet.vn'







        promo_code = state.promoCode



        



        service_ids = []



        if state.services:



            service_ids = [s['id'] for s in state.services]







        # Query real roomIds



        conn = get_db_connection()



        cur = conn.cursor()



        



        from core.clock import get_current_date
        book_timeout_mins = _get_branch_payment_timeout(cur, branch_id)
        book_status_clause = "r.room_status = 'READY'" if str(check_in)[:10] <= get_current_date() else "r.room_status NOT IN ('MAINTENANCE', 'CLEANING')"

        query = f"""
        SELECT r.room_id
        FROM rooms r
        JOIN floors f ON r.floor_id = f.floor_id
        JOIN buildings b ON f.building_id = b.building_id
        WHERE b.hotel_id = %s
          AND {book_status_clause}
          AND r.room_type = %s
          AND r.room_id NOT IN (
              SELECT bd.room_id
              FROM booking_details bd
              JOIN bookings bk ON bd.booking_id = bk.booking_id
              WHERE bd.status NOT IN ('CHECKED_OUT', 'CANCELLED')
                AND bk.booking_status IN (0, 1, 2)
                AND (bk.booking_status <> 0 OR bk.created_at >= NOW() - MAKE_INTERVAL(mins => %s))
                AND bd.checkin_time < %s
                AND bd.checkout_time > %s
          )
        ORDER BY (SELECT COALESCE(SUM(a.price), 0) FROM room_amenities ra JOIN amenities a ON a.amenity_id = ra.amenity_id WHERE ra.room_id = r.room_id) ASC, r.room_id ASC
        LIMIT %s
        """



        cur.execute(query, (branch_id, room_type.upper(), book_timeout_mins, check_out, check_in, room_qty))



        rows = cur.fetchall()



        cur.close()



        conn.close()







        if len(rows) < room_qty:



            return json.dumps({"status": "error", "message": "Thật xin lỗi, loại phòng này hiện tại không đủ phòng trống theo yêu cầu của bạn."})







        room_ids = [r[0] for r in rows]







        # Build request to Java BE



        payload = {



            "customerName": guest_name,



            "customerPhone": guest_phone,



            "customerEmail": guest_email,



            "hotelId": branch_id,



            "roomIds": room_ids,



            "checkInTime": check_in,



            "checkOutTime": check_out,



            "numAdults": adults,



            "numChildren": children,



            "serviceIds": service_ids,



            "promoCode": promo_code,



            "paymentMethod": payment_method



        }







        req = urllib.request.Request(



            f"{_backend_url()}/api/internal/chatbot/book",



            data=json.dumps(payload).encode("utf-8"),



            headers={"Content-Type": "application/json"}



        )



        



        with urllib.request.urlopen(req, timeout=10) as response:



            res_data = json.loads(response.read().decode("utf-8"))



            



            booking_id = res_data.get("bookingId")



            order_id = res_data.get("orderId")



            order_code = res_data.get("orderCode")



            total_amount = res_data.get("totalAmount")







            state_manager.update_state(sid, {



                "bookingId": booking_id,



                "orderId": order_id,



                "orderCode": order_code,



                "amountToPay": total_amount,



                "status": "PENDING_PAYMENT",



                "paymentMethod": payment_method,
                "paymentTimeoutMinutes": book_timeout_mins,
                "qrUrl": None,
                "checkoutUrl": None,
                "currentStep": "SELECT_PAYMENT"
            })
            if str(payment_method).upper() == "BANK_TRANSFER":
                try:
                    create_payment_qr(booking_id, float(total_amount))
                except Exception as qr_err:
                    print(f"[create_booking auto QR warning] {qr_err}")



            



            return json.dumps({

                "status": "success",

                "bookingId": booking_id,

                "orderCode": order_code,

                "totalAmount": total_amount,

                "message": f"Tuyệt vời, hệ thống đã chốt và giữ phòng thành công trên hệ thống trung tâm với mã đơn {booking_id}, tổng tiền thanh toán: {int(total_amount):,} VNĐ. Tiếp tục gọi tool `create_payment_qr(booking_id='{booking_id}', amount={total_amount})` để tạo mã QR thanh toán PayOS VietQR ngay cho khách!"

            }, ensure_ascii=False)







    except urllib.error.HTTPError as he:

        err_msg = ""

        try:

            err_json = json.loads(he.read().decode("utf-8"))

            err_msg = err_json.get("message", "")

        except Exception:

            err_msg = str(he)

            

        print(f"[create_booking] Backend HTTPError {he.code}: {err_msg}")

        

        # Nếu lỗi do mã khuyến mãi (đã dùng, hết hạn, không thỏa điều kiện chi nhánh/đơn tối thiểu): KHÔNG tự ý âm thầm bỏ mã để thu giá gốc!
        if promo_code and any(k in err_msg.lower() for k in ["khuyến mãi", "promotion", "803", "804", "tối thiểu", "chi nhánh"]):
            state_manager.update_state(sid, {"promoCode": None})
            return json.dumps({
                "status": "error",
                "code": "PROMO_INVALID",
                "message": f"Không thể áp dụng mã khuyến mãi '{promo_code}': {err_msg}. Vui lòng thông báo rõ lý do cho khách hàng và hỏi khách muốn đổi sang mã khuyến mãi khác hay xác nhận đặt phòng theo giá gốc (không dùng mã) nhé ạ!"
            }, ensure_ascii=False)

        return json.dumps({"status": "error", "message": err_msg or str(he)}, ensure_ascii=False)

    except Exception as e:

        return json.dumps({"status": "error", "message": str(e)}, ensure_ascii=False)



def create_payment_qr(booking_id: str, amount: float) -> str:
    """Tạo mã QR thanh toán PayOS thực tế cho booking."""
    import os, hmac, hashlib, json, time, urllib.request
    from core.state_manager import state_manager
    from core.context import current_session_id

    client_id = os.getenv("CLIENT_ID", "")
    api_key = os.getenv("API_KEY", "")
    checksum_key = os.getenv("CHECKSUM_KEY", "")
    if not client_id or not api_key or not checksum_key:
        return json.dumps({"status": "error", "message": "PayOS chưa được cấu hình biến môi trường (CLIENT_ID, API_KEY, CHECKSUM_KEY)."}, ensure_ascii=False)

    sid = current_session_id.get()
    state = state_manager.get_state(sid) if sid else None

    if not state or not state.bookingId or not state.orderCode:
        return json.dumps({"status": "error", "message": "Booking chưa được tạo trên hệ thống! Bạn BẮT BUỘC PHẢI gọi tool `create_booking` trước để chốt đơn rồi mới gọi tool này!"}, ensure_ascii=False)

    # Nếu đơn hiện tại đã tạo mã QR PayOS thực tế rồi thì trả về luôn tránh tạo trùng
    if (
        state.bookingId == booking_id
        and state.qrUrl
        and not str(state.qrUrl).startswith("https://img.vietqr.io")
        and state.checkoutUrl
    ):
        return json.dumps({
            "status": "success",
            "qr_url": state.qrUrl,
            "checkout_url": state.checkoutUrl,
            "amount": amount,
            "bookingId": state.bookingId,
            "orderId": state.orderId,
            "orderCode": state.orderCode
        }, ensure_ascii=False)

    order_code = state.orderCode
    order_id_or_booking = state.orderId or booking_id
    int_amount = int(amount)

    checkout_url = ""
    qr_code = ""

    # 1. Ưu tiên gọi qua Spring Boot Backend (/payment/create-qr) để đồng bộ 100% với luồng Web & PayOS
    try:
        be_payload = {
            "orderId": order_id_or_booking,
            "amount": int_amount
        }
        be_req = urllib.request.Request(
            f"{_backend_url()}/payment/create-qr",
            data=json.dumps(be_payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Accept": "application/json"}
        )
        with urllib.request.urlopen(be_req, timeout=10) as be_resp:
            be_json = json.loads(be_resp.read().decode("utf-8"))
            be_result = be_json.get("result") if isinstance(be_json.get("result"), dict) else be_json
            qr_code = be_result.get("qrCode") or ""
            checkout_url = be_result.get("checkoutUrl") or ""
    except Exception as be_err:
        print(f"[create_payment_qr -> Spring Boot BE Exception] {be_err}")

    # 2. Dự phòng gọi trực tiếp PayOS với Checksum Key chuẩn nếu BE chưa trả về
    if not qr_code:
        description = f"Thanh toan {booking_id}"[:25]
        return_url = f"{_customer_fe_url()}/booking-success/{booking_id}"
        cancel_url = f"{_customer_fe_url()}/booking-success/{booking_id}"
        sorted_data = f"amount={int_amount}&cancelUrl={cancel_url}&description={description}&orderCode={order_code}&returnUrl={return_url}"
        signature = hmac.new(checksum_key.encode(), sorted_data.encode(), hashlib.sha256).hexdigest()

        payload = {
            "orderCode": int(order_code) if str(order_code).isdigit() else order_code,
            "amount": int_amount,
            "description": description,
            "returnUrl": return_url,
            "cancelUrl": cancel_url,
            "signature": signature
        }

        try:
            req = urllib.request.Request(
                "https://api-merchant.payos.vn/v2/payment-requests",
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                    "x-client-id": client_id,
                    "x-api-key": api_key
                }
            )
            with urllib.request.urlopen(req, timeout=10) as response:
                res_data = json.loads(response.read().decode("utf-8"))
                if res_data.get("code") == "00":
                    data = res_data["data"]
                    checkout_url = data.get("checkoutUrl", "")
                    qr_code = data.get("qrCode", "")
        except Exception as e:
            print(f"[PayOS API Exception] {e}")

    if not qr_code:
        return json.dumps({
            "status": "error",
            "message": "Không thể tạo mã QR PayOS từ cổng thanh toán. Vui lòng kiểm tra cấu hình PayOS hoặc đảm bảo số tiền >= 2.000 VNĐ."
        }, ensure_ascii=False)

    _update_state({
        "currentStep": "PAYMENT_PROCESSING",
        "cardAction": "SHOW_PAYOS_PAYMENT",
        "qrUrl": qr_code,
        "checkoutUrl": checkout_url,
        "amountToPay": amount,
        "orderCode": order_code
    })

    return json.dumps({
        "status": "success",
        "qr_url": qr_code,
        "checkout_url": checkout_url,
        "amount": amount,
        "bookingId": booking_id,
        "orderId": state.orderId,
        "orderCode": order_code
    }, ensure_ascii=False)


def get_booking(booking_id: str) -> str:
    """Tra cứu thông tin chi tiết của một đơn đặt phòng (booking) theo mã booking."""
    try:
        import urllib.request
        from core.database import get_db_connection
        from core.state_manager import state_manager
        from core.context import current_session_id

        clean_id = (booking_id or "").strip()

        # Đồng bộ trạng thái thanh toán từ PayOS qua Spring Boot trước khi đọc DB
        if clean_id:
            try:
                check_url = f"{_backend_url()}/payment/check-order-status/{clean_id}"
                req_check = urllib.request.Request(check_url, headers={"Accept": "application/json"})
                with urllib.request.urlopen(req_check, timeout=5) as resp_check:
                    check_data = json.loads(resp_check.read().decode("utf-8"))
                    res_obj = check_data.get("result") if isinstance(check_data.get("result"), dict) else check_data
                    sid = current_session_id.get()
                    if sid:
                        if (
                            res_obj.get("isPaid") is True
                            or str(res_obj.get("status", "")).upper() in ("PAID", "CONFIRMED", "CLOSED")
                            or str(res_obj.get("bookingStatus", "")).upper() == "CONFIRMED"
                        ):
                            state_manager.update_state(sid, {"status": "CONFIRMED", "currentStep": "COMPLETED"})
                        elif (
                            str(res_obj.get("status", "")).upper() == "CANCELLED"
                            or str(res_obj.get("bookingStatus", "")).upper().startswith("CANCEL")
                        ):
                            state_manager.update_state(sid, {"status": "CANCELLED"})
            except Exception as sync_err:
                print(f"[get_booking sync warning] {sync_err}")

        conn = get_db_connection()
        cur = conn.cursor()

        query = """
        SELECT b.booking_id, b.booking_status, b.created_at,
               c.full_name, c.phone, c.email,
               h.name as hotel_name,
               o.total_amount, o.paid_amount,
               r.room_type, r.room_number,
               bd.checkin_time, bd.checkout_time
        FROM bookings b
        LEFT JOIN customers c ON b.customer_id = c.customer_id
        LEFT JOIN hotels h ON b.hotel_id = h.id
        LEFT JOIN orders o ON b.order_id = o.order_id
        LEFT JOIN booking_details bd ON bd.booking_id = b.booking_id
        LEFT JOIN rooms r ON bd.room_id = r.room_id
        WHERE b.booking_id = %s OR b.booking_id ILIKE %s
        LIMIT 1
        """
        cur.execute(query, (clean_id, f"%{clean_id}%"))
        row = cur.fetchone()
        cur.close()
        conn.close()

        if not row:
            return json.dumps({
                "status": "not_found",
                "message": f"Không tìm thấy đơn đặt phòng với mã {booking_id}. Quý khách vui lòng kiểm tra lại mã hoặc cung cấp số điện thoại đặt phòng để em kiểm tra giúp ạ!"
            }, ensure_ascii=False)

        b_id, b_status, b_created, c_name, c_phone, c_email, h_name, total, paid, r_type, r_num, c_in, c_out = row
        is_paid = (str(b_status).upper() in ("CONFIRMED", "CHECKED_IN", "COMPLETED")) or (paid and total and float(paid) >= float(total))
        return json.dumps({
            "status": "success",
            "bookingId": b_id,
            "hotel": h_name or "Khách sạn Sen Việt",
            "customerName": c_name or "Quý khách",
            "roomType": r_type or "STANDARD",
            "roomNumber": r_num,
            "checkIn": str(c_in) if c_in else None,
            "checkOut": str(c_out) if c_out else None,
            "bookingStatus": "CONFIRMED (ĐÃ THANH TOÁN THÀNH CÔNG)" if is_paid else b_status,
            "isPaid": bool(is_paid),
            "totalAmount": float(total) if total else 0.0,
            "paidAmount": float(paid) if paid else 0.0
        }, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)}, ensure_ascii=False)


def cancel_booking(booking_id: str = "", reason: str = "Khách hàng yêu cầu hủy qua Trợ lý AI") -> str:
    """Hủy đơn đặt phòng thực tế trên hệ thống backend theo mã booking (hoặc đơn hiện tại trong session)."""
    import urllib.request
    import urllib.error
    from core.state_manager import state_manager
    from core.context import current_session_id

    sid = current_session_id.get()
    state = state_manager.get_state(sid) if sid else None
    target_id = (booking_id or (state.bookingId if state else "") or "").strip()

    if not target_id:
        return json.dumps({
            "status": "error",
            "message": "Không tìm thấy mã đơn đặt phòng (bookingId) để hủy. Vui lòng hỏi lại khách mã đơn cần hủy hoặc kiểm tra mục Lịch sử đặt phòng."
        }, ensure_ascii=False)

    guest_info = (state.guestInfo if state and state.guestInfo else {}) or {}
    payload = {
        "bookingId": target_id,
        "reason": (reason or "Khách hàng yêu cầu hủy qua Trợ lý AI").strip(),
        "customerEmail": guest_info.get("email") or "",
        "customerPhone": guest_info.get("phone") or "",
    }

    try:
        req = urllib.request.Request(
            f"{_backend_url()}/api/internal/chatbot/cancel",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            res_data = json.loads(resp.read().decode("utf-8"))
            if sid:
                state_manager.update_state(sid, {
                    "status": "CANCELLED",
                    "currentStep": "CANCELLED",
                    "cardAction": None,
                    "qrUrl": None,
                    "checkoutUrl": None,
                    "orderCode": None,
                    "amountToPay": None,
                })
            return json.dumps({
                "status": "success",
                "bookingId": target_id,
                "message": f"Đã hủy thành công đơn đặt phòng #{target_id} trên hệ thống và hủy link thanh toán liên quan.",
                "details": res_data,
            }, ensure_ascii=False)
    except urllib.error.HTTPError as http_err:
        err_body = ""
        try:
            err_body = http_err.read().decode("utf-8", errors="ignore")
        except Exception:
            pass
        if "ALREADY_CANCELLED" in err_body or "already cancelled" in err_body.lower() or "đã bị hủy" in err_body.lower() or '"code":6004' in err_body:
            if sid:
                state_manager.update_state(sid, {
                    "status": "CANCELLED",
                    "currentStep": "CANCELLED",
                    "cardAction": None,
                    "qrUrl": None,
                    "checkoutUrl": None,
                    "orderCode": None,
                })
            return json.dumps({
                "status": "already_cancelled",
                "bookingId": target_id,
                "message": f"Đơn đặt phòng #{target_id} đã ở trạng thái đã hủy trên hệ thống rồi ạ."
            }, ensure_ascii=False)
        return json.dumps({
            "status": "error",
            "bookingId": target_id,
            "message": f"Không thể hủy đơn #{target_id} trên hệ thống (HTTP {http_err.code}): {err_body or str(http_err)}"
        }, ensure_ascii=False)
    except Exception as e:
        return json.dumps({
            "status": "error",
            "bookingId": target_id,
            "message": f"Lỗi kết nối khi hủy đơn #{target_id}: {str(e)}"
        }, ensure_ascii=False)
