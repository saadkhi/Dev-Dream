FROM python:3.12.16-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml requirements.lock ./
COPY app ./app
COPY tests ./tests
COPY migrations ./migrations
COPY alembic.ini ./
RUN python -m pip install --no-cache-dir -r requirements.lock
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
