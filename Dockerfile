# The data files are not in here: mount their folder at /data (see README.md).
FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m app
COPY *.py ./
ENV CONVERTER_DATA=/data
USER app
EXPOSE 8090
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8090/healthz',timeout=4)"
CMD ["python","server.py"]
