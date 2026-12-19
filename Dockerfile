# Paper2Defense — single-service deployment (API + frontend in one process).
FROM python:3.12-slim

# Backend package lives at /app/backend; repo-root siblings (frontend/, data/)
# are resolved by backend/app/config.py relative to /app.
WORKDIR /app/backend

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./
COPY frontend/ /app/frontend/
COPY data/ /app/data/

# Non-secret runtime configuration comes from environment variables:
#   SCHOLARXIV_BASE_URL, SCHOLARXIV_API_KEY
#   P2D_LLM_BASE_URL, P2D_LLM_API_KEY, P2D_LLM_MODEL (optional)
# Never bake backend/.env into images.
ENV PYTHONUNBUFFERED=1

CMD ["sh", "-c", "python -m uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
