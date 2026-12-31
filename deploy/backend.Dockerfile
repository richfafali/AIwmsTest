FROM python:3.11.14-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY backend/requirements.lock /app/requirements.lock
RUN python -m pip install --no-cache-dir --require-hashes -r /app/requirements.lock \
    && groupadd --gid 10001 aiwms \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin aiwms
COPY backend/app /app/app
USER 10001:10001
EXPOSE 8181
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8181", "--no-proxy-headers", "--no-access-log"]
