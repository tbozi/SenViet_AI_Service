import datetime
import html
import logging
import os
import smtplib
import threading
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any, Dict, List

from core.database import get_db_connection

logger = logging.getLogger(__name__)

_DAY_NAMES = {
    0: "Thứ 2",
    1: "Thứ 3",
    2: "Thứ 4",
    3: "Thứ 5",
    4: "Thứ 6",
    5: "Thứ 7",
    6: "Chủ nhật",
}


def _shift_badge_style(shift_type: str) -> str:
    lowered = (shift_type or "").lower()
    if "sáng" in lowered:
        return "background:#fef3c7;color:#92400e;border:1px solid #fde68a;"
    if "chiều" in lowered or "tối" in lowered:
        return "background:#dbeafe;color:#1e40af;border:1px solid #bfdbfe;"
    if "đêm" in lowered:
        return "background:#e0e7ff;color:#312e81;border:1px solid #c7d2fe;"
    return "background:#dcfce7;color:#166534;border:1px solid #bbf7d0;"


def _build_weekly_shift_email(
    employee_name: str,
    hotel_name: str,
    week_start: datetime.date,
    week_end: datetime.date,
    shifts: List[Dict[str, Any]],
) -> tuple[str, str, str]:
    week_label = f"{week_start.strftime('%d/%m')} - {week_end.strftime('%d/%m/%Y')}"
    safe_emp = html.escape((employee_name or "Nhân viên").strip())
    safe_branch = html.escape((hotel_name or "Sen Việt").strip())

    by_date: Dict[datetime.date, Dict[str, Any]] = {}
    for item in shifts:
        work_date = item.get("work_date")
        if work_date and work_date not in by_date:
            by_date[work_date] = item

    rows_html: List[str] = []
    plain_lines: List[str] = [
        f"Xin chào {employee_name or 'Nhân viên'},",
        f"Lịch ca làm việc tuần {week_label} tại {hotel_name or 'Sen Việt'} (Tổng {len(shifts)} ca):",
        "",
    ]

    day = week_start
    while day <= week_end:
        day_name = _DAY_NAMES.get(day.weekday(), "")
        date_text = day.strftime("%d/%m")
        entry = by_date.get(day)
        if entry:
            row_bg = "#ffffff"
            shift_type = (entry.get("shift_type") or "Ca làm").strip()
            shift_time = (entry.get("shift_time") or "").strip()
            role = (entry.get("role") or "").strip()
            note = (entry.get("note") or "").strip()
            badge_style = _shift_badge_style(shift_type)
            badge_text = html.escape(shift_type)

            detail_parts: List[str] = []
            if shift_time:
                detail_parts.append(
                    f'<div style="font-weight:700;color:#0f172a;font-size:13px">{html.escape(shift_time)}</div>'
                )
            if role:
                detail_parts.append(
                    f'<div style="margin-top:2px;color:#475569;font-size:12px">Vị trí: <strong>{html.escape(role)}</strong></div>'
                )
            if note:
                detail_parts.append(
                    f'<div style="margin-top:3px;color:#64748b;font-size:11px;font-style:italic">Ghi chú: {html.escape(note)}</div>'
                )
            detail_html = "".join(detail_parts) or '<span style="color:#64748b;font-size:12px">Đã phân công</span>'

            plain_lines.append(
                f"- {day_name} ({date_text}): {shift_type}"
                + (f" ({shift_time})" if shift_time else "")
                + (f" - {role}" if role else "")
            )
        else:
            row_bg = "#f8fafc"
            badge_style = "background:#f1f5f9;color:#64748b;border:1px solid #e2e8f0;"
            badge_text = "Nghỉ"
            detail_html = '<span style="color:#94a3b8;font-size:12px">Không có ca phân công</span>'
            plain_lines.append(f"- {day_name} ({date_text}): Nghỉ")

        rows_html.append(
            f'<tr style="background:{row_bg}">'
            '<td style="padding:11px 12px;border-bottom:1px solid #e2e8f0;vertical-align:middle;white-space:nowrap">'
            f'<div style="font-weight:700;color:#0f172a;font-size:13px">{html.escape(day_name)}</div>'
            f'<div style="color:#64748b;font-size:12px;margin-top:2px">{html.escape(date_text)}</div>'
            "</td>"
            '<td style="padding:11px 10px;border-bottom:1px solid #e2e8f0;vertical-align:middle;white-space:nowrap">'
            f'<span style="display:inline-block;padding:4px 10px;border-radius:999px;font-size:12px;font-weight:700;{badge_style}">{badge_text}</span>'
            "</td>"
            f'<td style="padding:11px 12px;border-bottom:1px solid #e2e8f0;vertical-align:middle">{detail_html}</td>'
            "</tr>"
        )
        day += datetime.timedelta(days=1)

    summary_card = (
        '<table role="presentation" width="100%" cellspacing="0" cellpadding="0" '
        'style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:12px;margin-bottom:20px">'
        '<tr><td style="padding:14px 18px;font-size:13px;color:#334155;line-height:1.7">'
        f'<div><strong>Nhân viên:</strong> {safe_emp}</div>'
        f'<div><strong>Chi nhánh:</strong> {safe_branch}</div>'
        f'<div><strong>Tuần làm việc:</strong> {html.escape(week_label)}</div>'
        f'<div><strong>Tổng số ca:</strong> {len(shifts)} ca</div>'
        "</td></tr></table>"
    )

    schedule_table = (
        '<table role="presentation" width="100%" cellspacing="0" cellpadding="0" '
        'style="border:1px solid #e2e8f0;border-radius:12px;overflow:hidden;border-collapse:separate">'
        '<thead><tr style="background:#1e3a8a;color:#ffffff">'
        '<th align="left" style="padding:10px 12px;font-size:11px;text-transform:uppercase;letter-spacing:0.6px">Ngày</th>'
        '<th align="left" style="padding:10px 10px;font-size:11px;text-transform:uppercase;letter-spacing:0.6px">Ca làm</th>'
        '<th align="left" style="padding:10px 12px;font-size:11px;text-transform:uppercase;letter-spacing:0.6px">Thời gian &amp; Vị trí</th>'
        "</tr></thead>"
        f"<tbody>{''.join(rows_html)}</tbody></table>"
    )

    html_body = (
        '<div style="font-family:Segoe UI,Arial,sans-serif;max-width:640px;margin:0 auto;padding:20px;background:#f1f5f9">'
        '<div style="background:#ffffff;border-radius:16px;overflow:hidden;border:1px solid #e2e8f0">'
        '<div style="background:#0f172a;color:#ffffff;padding:20px 24px">'
        '<div style="font-size:11px;letter-spacing:1px;text-transform:uppercase;color:#93c5fd;font-weight:700">LỊCH PHÂN CA LÀM VIỆC</div>'
        f'<div style="font-size:20px;font-weight:800;margin-top:4px">Lịch ca làm tuần {html.escape(week_label)}</div>'
        f'<div style="font-size:13px;color:#cbd5e1;margin-top:2px">{safe_branch}</div>'
        "</div>"
        '<div style="padding:24px">'
        f'<p style="margin:0 0 16px;color:#334155;font-size:14px;line-height:1.6">Xin chào {safe_emp}, Quản lý chi nhánh vừa cập nhật lịch phân ca làm việc của bạn. Vui lòng xem chi tiết bên dưới:</p>'
        f"{summary_card}{schedule_table}"
        '<div style="margin-top:18px;padding:12px 14px;border-radius:10px;background:#eff6ff;color:#1e40af;font-size:12px;line-height:1.6">'
        'Vui lòng có mặt trước giờ vào ca <strong>10–15 phút</strong> để bàn giao công việc. Nếu cần đổi ca, hãy liên hệ Quản lý chi nhánh.'
        "</div></div></div></div>"
    )

    subject = f"Lịch ca làm việc tuần {week_label} - {hotel_name or 'Sen Việt'}"
    return subject, "\n".join(plain_lines), html_body


def _send_weekly_shift_emails_worker(
    hotel_id: int,
    hotel_name: str,
    week_start: datetime.date,
    week_end: datetime.date,
) -> None:
    sender_email = (os.getenv("NAME_EMAIL") or "").strip()
    sender_password = (os.getenv("MAIL_PASSWORD") or "").strip()
    if not sender_email or not sender_password:
        logger.warning("Bỏ qua gửi email lịch ca làm vì thiếu NAME_EMAIL hoặc MAIL_PASSWORD.")
        return

    smtp_host = (os.getenv("MAIL_HOST") or "smtp.gmail.com").strip()
    smtp_port = int(os.getenv("MAIL_PORT") or "587")

    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            SELECT sa.employee_id, e.full_name, a.email,
                   sa.work_date, sa.shift_type, sa.shift_time, sa.role, sa.note
            FROM shift_assignments sa
            JOIN employees e ON sa.employee_id = e.employee_id
            LEFT JOIN account a ON e.account_id = a.account_id
            WHERE sa.hotel_id = %s
              AND sa.work_date BETWEEN %s AND %s
            ORDER BY sa.work_date ASC
            """,
            (hotel_id, week_start, week_end),
        )
        rows = cur.fetchall()
    finally:
        cur.close()
        conn.close()

    batches: Dict[str, Dict[str, Any]] = {}
    for emp_id, full_name, email, work_date, shift_type, shift_time, role, note in rows:
        if not email or not str(email).strip():
            continue
        batch = batches.setdefault(
            emp_id,
            {"email": str(email).strip(), "full_name": full_name, "shifts": []},
        )
        batch["shifts"].append(
            {
                "work_date": work_date,
                "shift_type": shift_type,
                "shift_time": shift_time,
                "role": role,
                "note": note,
            }
        )

    if not batches:
        return

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=20) as server:
            server.starttls()
            server.login(sender_email, sender_password)
            for batch in batches.values():
                subject, plain_text, html_body = _build_weekly_shift_email(
                    batch["full_name"],
                    hotel_name,
                    week_start,
                    week_end,
                    batch["shifts"],
                )
                msg = MIMEMultipart("alternative")
                msg["Subject"] = subject
                msg["From"] = f"Sen Việt Hotel <{sender_email}>"
                msg["To"] = batch["email"]
                msg.attach(MIMEText(plain_text, "plain", "utf-8"))
                msg.attach(MIMEText(html_body, "html", "utf-8"))
                try:
                    server.sendmail(sender_email, [batch["email"]], msg.as_string())
                except Exception as exc:
                    logger.error("Không thể gửi email lịch ca làm tới %s: %s", batch["email"], exc)
    except Exception as exc:
        logger.error("Lỗi kết nối SMTP khi gửi email lịch ca làm: %s", exc)


def send_weekly_shift_emails_async(
    hotel_id: int,
    hotel_name: str,
    week_start: datetime.date,
    week_end: datetime.date,
) -> None:
    threading.Thread(
        target=_send_weekly_shift_emails_worker,
        args=(hotel_id, hotel_name, week_start, week_end),
        daemon=True,
    ).start()
