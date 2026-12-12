FROM node:24-alpine AS frontend
WORKDIR /build/web/frontend
COPY web/frontend/package.json web/frontend/package-lock.json ./
RUN npm ci
COPY web/frontend/ ./
RUN npm run build

FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY final/deployment/requirements-runtime.txt /tmp/requirements-runtime.txt
RUN pip install --no-cache-dir -r /tmp/requirements-runtime.txt
COPY src/ ./src/
COPY web/backend/ ./web/backend/
COPY tools/capture_taichung.py tools/monitor_taichung.py ./tools/
COPY config/ ./config/
COPY final/deployment/model/ ./models/taichung/
COPY final/deployment/demo_data/ ./final/deployment/demo_data/
COPY final/deployment/initialize_demo.py final/deployment/start_demo.py final/deployment/start_render.py ./final/deployment/
COPY --from=frontend /build/web/frontend/dist/ ./web/frontend/dist/
RUN useradd --create-home --uid 10001 demo && chown -R demo:demo /app
USER demo
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.getenv('PORT', '8000') + '/api/health', timeout=4)"
CMD ["python", "final/deployment/start_demo.py", "--host", "0.0.0.0", "--port", "8000"]
