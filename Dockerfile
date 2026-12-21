FROM node:24-alpine AS frontend
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install --no-cache-dir . && useradd --create-home appuser && mkdir /data && chown appuser:appuser /data
COPY --from=frontend /web/dist ./frontend/dist
ENV TRACEQUERY_DATA_DIR=/data
USER appuser
EXPOSE 8000
CMD ["tracequery", "serve", "--host", "0.0.0.0"]
