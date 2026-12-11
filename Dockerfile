FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1
RUN useradd --create-home --uid 1000 appuser
WORKDIR /home/appuser/app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY --chown=appuser:appuser app ./app
COPY --chown=appuser:appuser web ./web
USER appuser
EXPOSE 7860
HEALTHCHECK --interval=30s --timeout=3s --start-period=30s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:7860/health', timeout=2)"
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860", "--ws-max-size", "16384", "--ws-max-queue", "16"]
