FROM python:3.15-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY api.py pager.py loadgen.py ./

# One image, three roles: docker-compose.yml picks which script each container runs.
RUN useradd --create-home --uid 10001 app
USER app

CMD ["python", "api.py"]
