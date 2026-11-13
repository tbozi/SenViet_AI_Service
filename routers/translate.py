import json
import re
from typing import Dict, List, Literal

import google.generativeai as genai
from fastapi import APIRouter
from pydantic import BaseModel, Field

from config.settings import settings

router = APIRouter(prefix="/api", tags=["Translation"])

if settings.GEMINI_API_KEY:
    genai.configure(api_key=settings.GEMINI_API_KEY)

_TRANSLATION_CACHE: Dict[str, str] = {}


class TranslateRequest(BaseModel):
    texts: List[str] = Field(..., description="Danh sách đoạn văn bản cần dịch")
    targetLang: Literal["vi", "en"] = Field(default="en", description="Ngôn ngữ đích")


def _extract_json_array(raw: str) -> List[str] | None:
    if not raw:
        return None
    cleaned = raw.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, list):
            return [str(item) for item in parsed]
    except Exception:
        pass
    match = re.search(r"\[.*\]", cleaned, flags=re.DOTALL)
    if match:
        try:
            parsed = json.loads(match.group(0))
            if isinstance(parsed, list):
                return [str(item) for item in parsed]
        except Exception:
            pass
    return None


@router.post("/translate", summary="Dịch động hàng loạt nội dung (VI <-> EN)")
async def translate_texts(request: TranslateRequest):
    target_lang = request.targetLang
    unique_texts: List[str] = []
    seen = set()
    for t in request.texts:
        if not isinstance(t, str):
            continue
        trimmed = t.strip()
        if not trimmed or trimmed in seen:
            continue
        seen.add(trimmed)
        unique_texts.append(t)

    result: Dict[str, str] = {}
    missing: List[str] = []

    for text in unique_texts:
        cache_key = f"{target_lang}::{text}"
        if cache_key in _TRANSLATION_CACHE:
            result[text] = _TRANSLATION_CACHE[cache_key]
        else:
            missing.append(text)

    if not missing or not settings.GEMINI_API_KEY:
        for text in missing:
            result[text] = text
        return {"translations": result, "cached": len(unique_texts) - len(missing)}

    target_label = "English" if target_lang == "en" else "Vietnamese"
    # Giới hạn mỗi batch tối đa 40 đoạn để prompt gọn và nhanh
    chunk_size = 40
    model = genai.GenerativeModel(model_name=settings.GEMINI_MODEL)

    for i in range(0, len(missing), chunk_size):
        chunk = missing[i : i + chunk_size]
        prompt = (
            f"Translate each string in the following JSON array into natural {target_label} "
            f"for a luxury hotel website (Sen Việt Hotels & Resorts).\n"
            f"Rules:\n"
            f"1. Return ONLY a valid JSON array of strings in the EXACT same order and length ({len(chunk)} items).\n"
            f"2. Keep brand names (Sen Việt), room codes, numbers, prices, emails, URLs unchanged.\n"
            f"3. Preserve leading/trailing whitespace if any.\n\n"
            f"Input JSON array:\n{json.dumps(chunk, ensure_ascii=False)}"
        )
        try:
            response = model.generate_content(prompt)
            translated_list = _extract_json_array(getattr(response, "text", "") or "")
            if translated_list and len(translated_list) == len(chunk):
                for src, dst in zip(chunk, translated_list):
                    _TRANSLATION_CACHE[f"{target_lang}::{src}"] = dst
                    result[src] = dst
                continue
        except Exception as e:
            print(f"[Translate API Error] {e}")

        for src in chunk:
            result[src] = src

    return {"translations": result, "cached": len(unique_texts) - len(missing)}
