FROM python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HANOIBUS_CACHE_DIR=/var/cache/hanoibus
WORKDIR /app
RUN groupadd --gid 10001 hanoibus && useradd --uid 10001 --gid 10001 --no-create-home hanoibus \
    && install -d -o 10001 -g 10001 /var/cache/hanoibus
COPY demo/ demo/
COPY database/*.sqlite3 database/
COPY data/demo/test_scenarios.json data/demo/hust_uet.json data/demo/
COPY data/metadata/real/thong_tin_bo_du_lieu.json data/metadata/real/
COPY data/geojson/ranh_gioi_vanh_dai_3.geojson data/geojson/
USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "demo.may_chu", "--host", "0.0.0.0", "--port", "8000"]

FROM runtime AS test
USER root
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=10001:10001 . .
USER 10001:10001
CMD ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]
