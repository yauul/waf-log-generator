FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY waf_log_gen/ ./waf_log_gen/
COPY main.py .

ENTRYPOINT ["python", "main.py"]
