import uuid
from typing import Any, Dict, List, Optional
from fastapi import APIRouter
from pydantic import BaseModel, Field

from core.bot_settings import (
    get_bot_settings,
    update_bot_settings,
    get_consultation_analytics,
    mark_booking_click,
)
from core.context import current_session_id
from core.rag_engine import rag_engine
from core.vector_store import vector_store

router = APIRouter(prefix="/api/admin", tags=["Admin AI CMS & Playground"])


class BotSettingsUpdateRequest(BaseModel):
    bot_name: Optional[str] = None
    brand_intro: Optional[str] = None
    persona_prompt: Optional[str] = None
    questioning_mode: Optional[str] = Field(None, pattern="^(step_by_step|express)$")
    questioning_strategy_prompt: Optional[str] = None
    recommendation_prompt: Optional[str] = None
    max_recommendations: Optional[int] = Field(None, ge=1, le=5)
    temperature: Optional[float] = Field(None, ge=0.0, le=1.0)


class PlaygroundChatMessage(BaseModel):
    role: str
    content: str


class PlaygroundChatRequest(BaseModel):
    message: str
    sessionId: Optional[str] = None
    history: Optional[List[PlaygroundChatMessage]] = Field(default=[])
    userLanguage: Optional[str] = "vi"


class TestSearchRequest(BaseModel):
    query: str
    top_k: int = Field(default=5, ge=1, le=15)


class AnalyticsClickRequest(BaseModel):
    sessionId: str


@router.get("/bot-settings", summary="Lấy cấu hình Trợ lý AI (CMS)")
async def api_get_bot_settings():
    return {"code": 1000, "message": "Success", "result": get_bot_settings(force_refresh=True)}


@router.put("/bot-settings", summary="Cập nhật cấu hình Trợ lý AI (áp dụng ngay)")
async def api_update_bot_settings(payload: BotSettingsUpdateRequest):
    updated = update_bot_settings(payload.model_dump(exclude_none=True))
    return {"code": 1000, "message": "Đã lưu cấu hình AI và áp dụng ngay", "result": updated}


@router.post("/playground", summary="Live Playground chat thử nghiệm cho Admin")
async def api_admin_playground(request: PlaygroundChatRequest):
    sid = request.sessionId if request.sessionId and request.sessionId.strip() else f"playground-{uuid.uuid4().hex[:10]}"
    if not sid.startswith("playground-"):
        sid = f"playground-{sid}"

    current_session_id.set(sid)
    history_dicts = [{"role": h.role, "content": h.content} for h in (request.history or [])]
    out = rag_engine.generate_response(
        message=request.message,
        history=history_dicts,
        user_language=request.userLanguage or "vi",
    )
    return {
        "code": 1000,
        "message": "Success",
        "result": {
            "sessionId": sid,
            "reply": out.get("reply", ""),
            "quickReplies": out.get("quickReplies", []),
            "state": out.get("state"),
            "ragMetrics": {
                "retrieved_count": out.get("retrieved_documents_count", 0),
                "top_similarity_score": out.get("top_match_score", 0.0),
                "sources": out.get("retrieved_sources", []),
            },
            "appliedSettings": get_bot_settings(),
        },
    }


@router.post("/knowledge/test-search", summary="Kiểm thử trích xuất RAG Vector Store")
async def api_test_knowledge_search(request: TestSearchRequest):
    results = vector_store.similarity_search(query=request.query, k=request.top_k)
    return {
        "code": 1000,
        "message": "Success",
        "result": [
            {
                "text": r.get("text", ""),
                "score": round(float(r.get("score", 0.0)), 4),
                "metadata": r.get("metadata", {}),
            }
            for r in results
        ],
    }


@router.get("/analytics", summary="Thống kê nhu cầu & hiệu quả tư vấn AI")
async def api_get_analytics():
    return {"code": 1000, "message": "Success", "result": get_consultation_analytics()}


@router.post("/analytics/click", summary="Ghi nhận lượt bấm đặt phòng từ thẻ AI")
async def api_track_booking_click(request: AnalyticsClickRequest):
    mark_booking_click(request.sessionId)
    return {"code": 1000, "message": "Tracked"}
