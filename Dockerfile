FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV RESEARCH_DATA_DIR=/app/data REQUIRE_AUTH=1 PYTHONUNBUFFERED=1 RESEARCH_DB_BACKEND=sqlite RESEARCH_STORAGE_BACKEND=local
RUN mkdir -p /app/data && useradd -m appuser && chown -R appuser:appuser /app
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.getenv('PORT', '8000') + '/health')"
CMD ["sh", "-c", "python setup_project.py && exec python -m uvicorn api:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
