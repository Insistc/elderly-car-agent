ARG PYTHON_IMAGE=python:3.12-slim
FROM ${PYTHON_IMAGE}
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY backend/requirements-lock.txt ./requirements-lock.txt
ARG PIP_INDEX_URL=https://mirrors.tuna.tsinghua.edu.cn/pypi/web/simple
ARG PIP_TIMEOUT=120
ARG PIP_RETRIES=5
RUN python -m pip install --no-cache-dir --disable-pip-version-check --index-url "$PIP_INDEX_URL" --timeout "$PIP_TIMEOUT" --retries "$PIP_RETRIES" -r requirements-lock.txt \
    && groupadd --gid 10001 care \
    && useradd --uid 10001 --gid care --no-create-home care \
    && mkdir /data && chown care:care /data
COPY --chown=care:care backend/app ./app
USER care
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log"]
