FROM python:3.13-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN useradd --uid 10001 --user-group portal && install -d -o portal -g portal /data
COPY app ./app
USER portal
ENV PYTHONUNBUFFERED=1
HEALTHCHECK --interval=10s --timeout=5s --start-period=10s \
  CMD python -c "import urllib.request as u; u.urlopen('http://localhost:8080/healthz')"
CMD ["gunicorn", "--bind=0.0.0.0:8080", "--threads=8", "--access-logfile=-", "--no-control-socket", "app:create_app()"]
