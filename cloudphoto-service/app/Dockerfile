FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=65534:65534 storage.py app.py download.py ./
ENV PORT=8080
EXPOSE 8080
USER 65534
CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:$PORT --timeout 60 --threads 4 app:app"]
