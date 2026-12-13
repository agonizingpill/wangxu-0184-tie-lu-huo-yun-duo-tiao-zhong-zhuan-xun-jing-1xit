FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 SERVICE_DB=/state/service.db
WORKDIR /srv
COPY . .
EXPOSE 8000
CMD ["python3", "-m", "app", "serve", "--host", "0.0.0.0"]
