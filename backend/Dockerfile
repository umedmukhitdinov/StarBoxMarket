FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
USER 10001
CMD ["sh","-ec","alembic upgrade head && python seed.py && exec uvicorn main:app --host 0.0.0.0"]
