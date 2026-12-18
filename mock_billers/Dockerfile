FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /workspace
COPY mock_billers/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY mock_billers ./mock_billers
EXPOSE 8101 8102 8103
CMD ["uvicorn", "mock_billers.main:app", "--host", "0.0.0.0", "--port", "8101"]
