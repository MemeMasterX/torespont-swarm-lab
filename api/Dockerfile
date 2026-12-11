FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY shared/wire.py api/server.py ./
USER 65534:65534
EXPOSE 8000
HEALTHCHECK --interval=5s --timeout=3s --start-period=8s --retries=3 CMD ["python","-c","import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=2).close()"]
CMD ["python","server.py"]
