FROM python:3.13-slim
WORKDIR /srv/rcp
ENV PYTHONUNBUFFERED=1 RCP_DATA_DIR=/data
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
RUN useradd --system rcp && mkdir /data && chown rcp /data
USER rcp
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4)"]
CMD ["python", "-m", "app"]
