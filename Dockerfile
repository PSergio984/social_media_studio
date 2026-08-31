FROM python:3.13-slim

WORKDIR /app

# Install deps first (layer cache)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy app
COPY app/ ./app/
COPY seed/ ./seed/
COPY .env.example .env.example

ENV PYTHONUNBUFFERED=1
ENV DATABASE_URL=sqlite:///./app.db

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
