FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
# nobody has no home dir; gunicorn 27 writes its control socket under $HOME
ENV HOME=/tmp
USER nobody
EXPOSE 8000
# one worker: prometheus_client counters are per-process; scale with pod replicas instead
CMD ["gunicorn", "-b", "0.0.0.0:8000", "-w", "1", "--threads", "4", "app:app"]
