"""
Stage 0 Reproduction Test — Customer Chatbot Multi-Room Booking Bug.

Calls the real customer chat endpoint POST /api/chat via httpx.AsyncClient
(ASGITransport) with mocked PostgreSQL data matching the observed bug scenario:
- Branch: An Giang (hotelId=1)
- STANDARD: 3 rooms available, base_price=240000, standard_capacity=1, max_extra_guests=1, room_area=45
- FAMILY:   4 rooms available, base_price=840000, standard_capacity=4, max_extra_guests=4, room_area=100
- Frozen date: 2026-12-21
- Logged-in user: Hiếu
- Message: "tôi muốn đặt 5 phòng tiêu chuẩn ở an Giang"
"""

import json
import os
import re
import sys
import unittest
import uuid
from unittest.mock import patch

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

os.environ["AI_FROZEN_DATE"] = "2026-12-21"

from httpx import ASGITransport, AsyncClient
from main import app


class FakeCursor:
    def __init__(self, dict_mode=False):
        self.dict_mode = dict_mode
        self._results = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, sql, params=None):
        q = " ".join(str(sql).split()).lower()
        if "from hotels where id" in q or "from hotels where lower(name)" in q:
            if "address" in q and "phone" in q:
                row = {"id": 1, "name": "An Giang", "address": "TP. Long Xuyên, An Giang", "phone": "02963888999"}
                self._results = [row if self.dict_mode else (1, "An Giang", "TP. Long Xuyên, An Giang", "02963888999")]
            elif "address" in q:
                self._results = [(1, "An Giang", "TP. Long Xuyên, An Giang")]
            else:
                self._results = [("An Giang",)]
        elif "select id, name, address from hotels" in q:
            self._results = [(1, "An Giang", "TP. Long Xuyên, An Giang")]
        elif "with avail_rooms as" in q:
            self._results = [
                ("STANDARD", 3, 0),
                ("FAMILY", 4, 0),
            ]
        elif "with all_rooms as" in q:
            self._results = [
                ("STANDARD", 0),
                ("FAMILY", 0),
            ]
        elif "from room_seasonal_rates" in q:
            self._results = []
        elif "from branch_room_policies" in q:
            if "max_extra_guests" in q:
                self._results = [
                    ("STANDARD", 240000.0, 1, 1, 45.0),
                    ("FAMILY", 840000.0, 4, 4, 100.0),
                ]
            else:
                # ORDER BY standard_capacity DESC (as in tools.py:221)
                self._results = [
                    ("FAMILY", 840000.0, 4),
                    ("STANDARD", 240000.0, 1),
                ]
        elif "from ai_bot_settings" in q:
            self._results = []
        elif "from chat_sessions" in q:
            self._results = []
        else:
            self._results = []

    def fetchone(self):
        return self._results[0] if self._results else None

    def fetchall(self):
        return list(self._results)

    def close(self):
        pass


class FakeConnection:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def cursor(self, cursor_factory=None):
        return FakeCursor(dict_mode=cursor_factory is not None)

    def commit(self):
        pass

    def close(self):
        pass


class TestReproMultiRoomBug(unittest.IsolatedAsyncioTestCase):
    async def test_repro_5_standard_rooms_an_giang(self):
        session_id = f"repro_stage0_{uuid.uuid4().hex[:8]}"
        payload = {
            "message": "tôi muốn đặt 5 phòng tiêu chuẩn ở an Giang",
            "sessionId": session_id,
            "history": [],
            "userInfo": {
                "name": "Hiếu",
                "email": "hieu@example.com",
                "phone": "0901234567",
            },
            "hotelId": 1,
            "branchName": "An Giang",
            "userLanguage": "vi",
        }

        with (
            patch("core.database.get_db_connection", side_effect=lambda: FakeConnection()),
            patch("core.tools.get_db_connection", side_effect=lambda: FakeConnection()),
            patch("core.bot_settings.get_db_connection", side_effect=lambda: FakeConnection()),
            patch("core.bot_settings.log_consultation_event", return_value=None),
            patch("core.vector_store.vector_store.similarity_search", return_value=[]),
            patch("routers.chat.save_chat_turn", return_value=None),
        ):
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                resp = await client.post("/api/chat", json=payload, timeout=60.0)

        self.assertEqual(resp.status_code, 200, f"HTTP {resp.status_code}: {resp.text}")
        body = resp.json()
        result = body["result"]
        reply = result.get("reply", "")
        state = result.get("state") or {}
        quick_replies = result.get("quickReplies") or []

        print("\n" + "=" * 72)
        print("[STAGE 0 ACTUAL BOT OUTPUT]")
        print(f"REPLY:\n{reply}")
        print(f"\nQUICK REPLIES: {json.dumps(quick_replies, ensure_ascii=False)}")
        print(f"\nSTATE: {json.dumps(state, ensure_ascii=False, indent=2)}")
        print("=" * 72 + "\n")

        failures = []

        # Symptom 1: Must NOT treat "5 phòng" as 5 guests; roomQty must be 5 and guests unknown (0)
        adults = (state.get("guests") or {}).get("adults", 0)
        if adults == 5 or "5 khách" in reply.lower() or "5 người" in reply.lower():
            failures.append(f"[S1] Nhầm 5 phòng thành 5 khách (state.guests={state.get('guests')})")

        # Symptom 2: Must NOT auto-fill checkIn/checkOut when user gave no dates
        if state.get("checkIn") or state.get("checkOut") or "21/12/2026" in reply or "22/12/2026" in reply:
            failures.append(
                f"[S2] Tự điền ngày mặc định (checkIn={state.get('checkIn')}, checkOut={state.get('checkOut')})"
            )

        # Symptom 3: Must NOT silently substitute FAMILY or emit quick-reply to book FAMILY
        if any("family" in q.lower() for q in quick_replies) or any(
            r.get("roomType") == "FAMILY" for r in (state.get("availableRooms") or [])
        ):
            failures.append(f"[S3] Tự gợi ý/tạo nút nhanh hạng FAMILY (quickReplies={quick_replies})")

        # Symptom 4: Must NOT show STANDARD card with book button when requested 5 > available 3
        for r in state.get("availableRooms") or []:
            if r.get("roomType") == "STANDARD" and r.get("availableQty", 0) < 5:
                failures.append(
                    f"[S4] Hiện thẻ đặt phòng STANDARD dù chỉ còn {r.get('availableQty')} < 5 phòng: {r}"
                )

        # Symptom 5: Must NOT render float numbers like "5.0" or "2.0"
        all_card_text = json.dumps(state.get("availableRooms") or [], ensure_ascii=False)
        if re.search(r"\b\d+\.0\b", reply) or re.search(r"\b\d+\.0\s*(phòng|người|khách)", all_card_text):
            failures.append(f"[S5] Hiển thị số thực (.0) trong reply hoặc thẻ: {all_card_text}")

        # Symptom 6: Must NOT confuse price/night with total price
        if "tổng giá:" in reply.lower() and "/đêm" in reply.lower():
            failures.append("[S6] Nhầm 'Tổng giá' với đơn giá '/đêm'")

        # Symptom 7: Must NOT hallucinate descriptions like "1 phòng đơn (hạng FAMILY)"
        if "1 phòng đơn (hạng family)" in reply.lower() or "hạng phòng tiêu chuẩn cho nhóm lớn" in reply.lower():
            failures.append("[S7] Tự bịa mô tả hạng phòng")

        # Symptom 8: Capacity must not contradict detail page without explanation
        if "1 người/phòng" in reply.lower():
            failures.append("[S8] Sức chứa bot nói ('1 người/phòng') lệch với trang chi tiết ('1 Người lớn · 1 Trẻ em')")

        # Symptom 9: Reply should be concise when asking for missing info (not verbose wall of text)
        if len(reply) > 450:
            failures.append(f"[S9] Câu trả lời quá dài ({len(reply)} ký tự) khi đáng lẽ chỉ cần hỏi ngày & số khách")

        self.assertEqual(
            failures,
            [],
            "Reproduced bug symptoms:\n- " + "\n- ".join(failures),
        )

    def test_check_availability_insufficient_rooms_no_book_button_and_no_floats(self):
        """When dates & guests are given and requested 5 STANDARD > 3 available:
        - No float .0 anywhere
        - STANDARD has hasEnoughRooms=False and is NOT in state.availableRooms (no Book Now button)
        - No hallucinated '1 phòng đơn (hạng FAMILY)'
        - Capacity follows DB: 'Chuẩn 1 khách · Tối đa 2 khách'
        """
        from core.context import current_session_id, current_user_message, current_chat_history
        from core.state_manager import state_manager
        from core.tools import check_availability

        sid = f"unit_insuff_{uuid.uuid4().hex[:8]}"
        current_session_id.set(sid)
        current_user_message.set("ngày 25/12 đến 27/12 cho 5 người, đặt 5 phòng tiêu chuẩn")
        current_chat_history.set([])
        state_manager.reset_state(sid)

        with patch("core.tools.get_db_connection", side_effect=lambda: FakeConnection()):
            raw = check_availability(
                branch_id=1.0,
                check_in="2026-12-25",
                check_out="2026-12-27",
                adults=5.0,
                children=0.0,
                room_qty=5.0,
                requested_room_type="STANDARD",
            )

        data = json.loads(raw)
        st = state_manager.get_state(sid).model_dump()
        self.assertEqual(data["status"], "success")
        self.assertEqual(data["requested_rooms"], 5)
        self.assertEqual(data["nights"], 2)
        self.assertNotIn("1 phòng đơn (hạng FAMILY)", raw)
        self.assertNotRegex(raw, r"\b\d+\.0\s*(phòng|người|khách)")
        self.assertEqual(st["availableRooms"], [])
        self.assertIsNone(st["cardAction"])
        self.assertEqual(st["guests"]["adults"], 5)
        self.assertEqual(st["roomQty"], 5)
        std = next(r for r in data["available_room_types"] if r["roomType"] == "STANDARD")
        self.assertFalse(std["hasEnoughRooms"])
        self.assertEqual(std["availableQty"], 3)
        self.assertEqual(std["capacityText"], "Chuẩn 1 khách · Tối đa 2 khách")

    def test_check_availability_respects_requested_type_when_available(self):
        """When requested 2 STANDARD <= 3 available:
        - Only STANDARD is placed in state.availableRooms (no silent FAMILY substitution)
        - Total for 2 rooms x 2 nights = 960.000 VND
        """
        from core.context import current_session_id, current_user_message, current_chat_history
        from core.state_manager import state_manager
        from core.tools import check_availability

        sid = f"unit_avail_{uuid.uuid4().hex[:8]}"
        current_session_id.set(sid)
        current_user_message.set("đặt 2 phòng tiêu chuẩn ngày 25/12 đến 27/12 cho 2 người")
        current_chat_history.set([])
        state_manager.reset_state(sid)

        with patch("core.tools.get_db_connection", side_effect=lambda: FakeConnection()):
            raw = check_availability(
                branch_id=1.0,
                check_in="2026-12-25",
                check_out="2026-12-27",
                adults=2.0,
                children=0.0,
                room_qty=2.0,
                requested_room_type="STANDARD",
            )

        data = json.loads(raw)
        st = state_manager.get_state(sid).model_dump()
        self.assertEqual(data["status"], "success")
        self.assertEqual(st["cardAction"], "SHOW_ROOM_OPTIONS")
        self.assertEqual([r["roomType"] for r in st["availableRooms"]], ["STANDARD"])
        std = st["availableRooms"][0]
        self.assertEqual(std["suggestedRooms"], 2)
        self.assertEqual(std["totalForStay"], 960000.0)
        self.assertEqual(std["totalForStayFormatted"], "960.000 VND (2 phòng × 2 đêm)")
        self.assertEqual(std["area"], 45)
        self.assertIsInstance(std["area"], int)

    def test_blocks_booking_when_dates_present_but_guests_missing(self):
        """When dates are provided but guests count is missing (adults=0):
        - check_availability returns missing_info and does not emit SHOW_ROOM_OPTIONS
        - select_room_and_services blocks with MISSING_INFO
        """
        from core.context import current_session_id, current_user_message, current_chat_history
        from core.state_manager import state_manager
        from core.tools import check_availability, select_room_and_services

        sid = f"unit_noguest_{uuid.uuid4().hex[:8]}"
        current_session_id.set(sid)
        current_user_message.set("đặt 2 phòng tiêu chuẩn ngày 25/12 đến 27/12")
        current_chat_history.set([])
        state_manager.reset_state(sid)
        state_manager.update_state(sid, {"isAuthenticated": True})

        with patch("core.tools.get_db_connection", side_effect=lambda: FakeConnection()):
            raw = check_availability(
                branch_id=1.0,
                check_in="2026-12-25",
                check_out="2026-12-27",
                adults=2.0,
                children=0.0,
                room_qty=2.0,
                requested_room_type="STANDARD",
            )

        data = json.loads(raw)
        st = state_manager.get_state(sid).model_dump()
        self.assertEqual(data["status"], "missing_info")
        self.assertIn("tổng số khách", data["missing"])
        self.assertEqual(st["checkIn"], "2026-12-25")
        self.assertEqual(st["checkOut"], "2026-12-27")
        self.assertEqual(st["guests"]["adults"], 0)
        self.assertIsNone(st["cardAction"])
        self.assertEqual(st["availableRooms"], [])

        sel = json.loads(select_room_and_services("STANDARD", 2, []))
        self.assertEqual(sel["status"], "error")
        self.assertEqual(sel["code"], "MISSING_INFO")

    def test_inquiry_only_returns_room_count_without_booking_state(self):
        """When customer only asks 'phòng tiêu chuẩn con bao nhiêu phòng' (no booking intent):
        - Returns current availableQty (3) without asking for guest count or recording a booking
        - Leaves checkIn/checkOut/cardAction empty
        """
        from core.context import current_session_id, current_user_message, current_chat_history
        from core.state_manager import state_manager
        from core.tools import check_availability

        sid = f"unit_inq_{uuid.uuid4().hex[:8]}"
        current_session_id.set(sid)
        current_user_message.set("phòng tiêu chuẩn con bao nhiêu phòng")
        current_chat_history.set([])
        state_manager.reset_state(sid)
        state_manager.update_state(sid, {"isAuthenticated": True})

        with patch("core.tools.get_db_connection", side_effect=lambda: FakeConnection()):
            raw = check_availability(
                branch_id=1.0,
                check_in="2026-12-23",
                check_out="2026-12-24",
                adults=0,
                children=0,
                room_qty=4.0,
                requested_room_type="STANDARD",
            )

        data = json.loads(raw)
        st = state_manager.get_state(sid).model_dump()
        self.assertEqual(data["status"], "success")
        self.assertTrue(data.get("is_inquiry_only"))
        std = next(r for r in data["rooms"] if r["roomType"] == "STANDARD")
        self.assertEqual(std["availableQty"], 3)
        self.assertIsNone(st["checkIn"])
        self.assertIsNone(st["checkOut"])
        self.assertIsNone(st["cardAction"])
        self.assertEqual(st["roomQty"], 1)

    def test_followup_inquiry_after_asking_room_count_does_not_hallucinate_qty(self):
        """Follow-up 'chi nhánh tây ninh, loại tiêu chuẩn' after 'phòng tiêu chuẩn con bao nhiêu phòng':
        - Still treated as inquiry_only, room_qty=1 (ignores LLM hallucinated room_qty=4)
        """
        from core.context import current_session_id, current_user_message, current_chat_history
        from core.state_manager import state_manager
        from core.tools import check_availability

        sid = f"unit_inq_fu_{uuid.uuid4().hex[:8]}"
        current_session_id.set(sid)
        current_user_message.set("chi nhánh tây ninh, loại tiêu chuẩn")
        current_chat_history.set([
            {"role": "user", "content": "phòng tiêu chuẩn con bao nhiêu phòng"},
            {"role": "model", "content": "Anh muốn hỏi chi nhánh nào?"},
        ])
        state_manager.reset_state(sid)

        with patch("core.tools.get_db_connection", side_effect=lambda: FakeConnection()):
            raw = check_availability(
                branch_id=1.0,
                check_in="2026-12-23",
                check_out="2026-12-24",
                adults=0,
                children=0,
                room_qty=4.0,
                requested_room_type="STANDARD",
            )

        data = json.loads(raw)
        self.assertEqual(data["status"], "success")
        self.assertTrue(data.get("is_inquiry_only"))
        self.assertEqual(state_manager.get_state(sid).roomQty, 1)


if __name__ == "__main__":
    unittest.main()
