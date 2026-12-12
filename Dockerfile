FROM node:22-alpine AS dashboard
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/src ./src
COPY frontend/index.html .
RUN npm run build

FROM python:3.13-slim
WORKDIR /app
COPY backend/requirements-dev.txt ./backend/
RUN pip install --no-cache-dir -r backend/requirements-dev.txt && \
    useradd --system --create-home opspilot && mkdir /data && chown opspilot /data
COPY backend/*.py ./backend/
COPY fixtures ./fixtures
COPY --from=dashboard /build/dist ./frontend/dist
USER opspilot
ENV OPSPILOT_DB=/data/runs.sqlite3
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "backend.api:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
