FROM python:3.12-slim

WORKDIR /workspace

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PIP_DISABLE_PIP_VERSION_CHECK=1

COPY apps/api/requirements.txt /workspace/apps/api/requirements.txt
RUN pip install --no-cache-dir -r /workspace/apps/api/requirements.txt

COPY libs/py-common/src /workspace/libs/py-common/src
COPY apps/api/src /workspace/apps/api/src

ENV PYTHONPATH=/workspace/apps/api/src:/workspace/libs/py-common/src

EXPOSE 8000
CMD ["uvicorn", "sp_crawler_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
