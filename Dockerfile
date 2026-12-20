FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt && useradd --uid 10001 --create-home school && mkdir /state && chown school /state
COPY manage.py .
COPY mountain mountain
COPY school school
USER school
CMD ["gunicorn", "--bind=0.0.0.0:8000", "--workers=2", "--access-logfile=/dev/null", "mountain.wsgi:application"]
