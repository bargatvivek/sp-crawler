FROM python:3.12-slim

WORKDIR /workspace

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PIP_DISABLE_PIP_VERSION_CHECK=1

COPY apps/worker/requirements.txt /workspace/apps/worker/requirements.txt
RUN pip install --no-cache-dir -r /workspace/apps/worker/requirements.txt

COPY libs/py-common/src /workspace/libs/py-common/src
COPY apps/worker/src /workspace/apps/worker/src

ENV PYTHONPATH=/workspace/apps/worker/src:/workspace/libs/py-common/src

CMD ["python", "-m", "sp_crawler_worker.main"]
