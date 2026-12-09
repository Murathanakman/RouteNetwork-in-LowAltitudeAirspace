FROM node:24-bookworm-slim AS web-build

WORKDIR /build/web
COPY apps/web/package.json apps/web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY apps/web/index.html apps/web/tsconfig.json apps/web/vite.config.ts ./
COPY apps/web/src/ ./src/
RUN npm run build

FROM python:3.13-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    AIRSPACE_GRAPH_MANIFEST=data/demo/graph_manifest.json \
    AIRSPACE_MAP_OUTLINE=data/demo/singapore-outline.geojson \
    PORT=8080

COPY apps/api/requirements.lock /tmp/airspace-requirements.lock
RUN python -m pip install --no-cache-dir --no-compile -r /tmp/airspace-requirements.lock \
    && groupadd --gid 10001 airspace \
    && useradd --uid 10001 --gid airspace --no-create-home --shell /usr/sbin/nologin airspace

WORKDIR /app/apps/api
COPY apps/api/airspace_api/ ./airspace_api/
COPY --from=web-build /build/web/dist/ /app/apps/web/dist/
COPY data/demo/graph_manifest.json data/demo/edges.txt data/demo/points.txt data/demo/singapore-outline.geojson /app/data/demo/

USER 10001:10001
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ['PORT'] + '/healthz', timeout=2).close()"]
CMD ["sh", "-c", "exec python -m uvicorn airspace_api.main:app --host 0.0.0.0 --port \"$PORT\""]
