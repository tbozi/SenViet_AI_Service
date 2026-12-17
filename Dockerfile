FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN python - <<'EOF'
import os, time, httpx
from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

p = "/root/.cache/chroma/onnx_models/all-MiniLM-L6-v2/onnx.tar.gz"
os.makedirs(os.path.dirname(p), exist_ok=True)
url = "https://chroma-onnx-models.s3.amazonaws.com/all-MiniLM-L6-v2/onnx.tar.gz"

downloaded = False
for i in range(3):
    try:
        with httpx.stream("GET", url, timeout=60.0, follow_redirects=True) as r:
            r.raise_for_status()
            with open(p, "wb") as f:
                for chunk in r.iter_bytes(65536):
                    f.write(chunk)
        downloaded = True
        break
    except Exception as e:
        print(f"ONNX download retry {i+1}: {e}")
        if os.path.exists(p):
            os.remove(p)
        time.sleep(2)

if downloaded:
    try:
        ONNXMiniLM_L6_V2()(["warmup"])
    except Exception as e:
        print(f"ONNX warmup skipped (will retry at runtime): {e}")
else:
    print("ONNX pre-cache skipped (will download at runtime).")
EOF

COPY . .

ENV HOST=0.0.0.0 \
    PORT=8000 \
    CHROMA_PERSIST_DIR=/app/chroma_data \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 \
    MALLOC_ARENA_MAX=2

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
