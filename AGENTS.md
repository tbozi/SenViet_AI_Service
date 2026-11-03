# SEN VIỆT HOTEL - AI MICROSERVICE GUIDELINES
<!-- Quy chuẩn lập trình Tối giản & Kỷ luật cao (Karpathy + Ponytail Standard) -->

This file defines the strict behavioral rules and coding guidelines for AI agents working on the Sen Việt AI Microservice repository.

---

## 1. COMMUNICATION & LANGUAGE (GIAO TIẾP VỚI LẬP TRÌNH VIÊN)
- **Developer Communication**: Always reply to the developer in Vietnamese (Tiếng Việt) clearly, honestly, and concisely.
- **End of Response**: End every reply with 1-2 lines summarizing: (1) exact files/lines modified, (2) what was skipped or untouched, (3) any edge-case risks.

---

## 2. CHATBOT MULTILINGUAL & ADAPTIVE INTELLIGENCE (QUY TẮC ĐA NGÔN NGỮ CHO KHÁCH SẠN)
- **Adaptive Guest Language**: The customer chatbot (`core/rag_engine.py`) serves international and domestic hotel guests:
  - **Default**: Professional and polite Vietnamese.
  - **Dynamic Language Detection**: If a customer queries in English, Chinese, Japanese, Korean, French, or any other language, the AI chatbot MUST dynamically respond 100% in that matching language with international luxury hotel standards.
  - **Mid-Conversation Switching**: If the guest switches language mid-conversation, the chatbot immediately adapts to the guest's newest language.
  - **Data Integrity**: Preserve currency format (e.g. `2,000,000 VND`), exact room type codes (`STANDARD`, `DELUXE`, `FAMILY`), service IDs, and booking IDs regardless of language.

---

## 3. ANDREJ KARPATHY 4 GOLDEN RULES (4 NGUYÊN TẮC VÀNG KARPATHY)

### Rule 1: Think Before Coding (Suy nghĩ trước khi gõ phím)
- Understand RAG pipeline, state management, and tool-calling dependencies before touching code.
- Prevent prompt injection and hallucinations: AI must never invent prices, room availability, or fake promotions.
- If a simpler prompt or tool structure solves the issue, propose it first.

### Rule 2: Simplicity First (Tối giản là trên hết)
- Minimum code that solves the problem. Nothing speculative.
- Do NOT build extra vector collections, redundant RAG embeddings, or unnecessary wrappers if existing ChromaDB / PostgreSQL stores already handle the retrieval.
- Do NOT install new pip packages unless strictly necessary.

### Rule 3: Surgical Changes (Can thiệp chuẩn xác như phẫu thuật)
- Touch ONLY what is necessary in prompts, routers, or tool implementations.
- Preserve existing RAG context injection, session state lifecycle, and PayOS integration.
- Match existing Python type hints (Pydantic models) and FastAPI structure.

### Rule 4: Goal-Driven Execution (Làm việc theo mục tiêu kiểm chứng được)
- Always verify changes with real HTTP requests against the FastAPI server (`http://127.0.0.1:8000/api/chat`).
- Test with both Vietnamese and English/foreign inputs to ensure zero regressions.

---

## 4. PONYTAIL SENIOR DEV PRINCIPLES (TƯ DUY SENIOR LƯỜI)
- *"The best code is the code never written."* (Dòng code tốt nhất là dòng code không bao giờ phải viết).
- Deletion beats addition.
- Always check:
  1. Does this AI tool or rule need to exist? Skip unrequested options.
  2. Already implemented in `core/tools.py` or `core/state_manager.py`? Reuse it directly.
  3. Standard Python library (`json`, `urllib`, `re`) or installed package (`chromadb`, `pydantic`)? Use existing.

---

## 5. PROJECT ARCHITECTURE & RUNTIME
- **Tech Stack**: Python 3.12, FastAPI, Uvicorn, Google Gemini API, ChromaDB, PostgreSQL (vector knowledge & chat history).
- **Virtual Environment**: `.\venv\Scripts\python.exe`
- **Server Port**: `http://127.0.0.1:8000` (`uvicorn main:app --port 8000`)
- **Key Modules**:
  - `core/rag_engine.py`: Prompt builder, RAG retriever, Gemini client with tool calling.
  - `core/tools.py`: Deterministic tools (check availability, calculate price, apply promo, create booking, create PayOS QR).
  - `routers/chat.py`: Customer chat endpoint (`/api/chat`).
  - `routers/staff_ai.py` & `routers/admin_ai.py`: Staff scheduling & Hotel management AI endpoints.
