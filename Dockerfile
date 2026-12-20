FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 NUTRITRACK_DB=/storage/nutritrack.db HF_HOME=/storage/huggingface
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 tracker && mkdir /storage && chown tracker /storage
COPY requirements*.txt ./
RUN python -m pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.8.0+cpu \
    && python -m pip install --no-cache-dir -r requirements-full.txt
COPY --chown=tracker:tracker . .
USER tracker
EXPOSE 8501
ENV NT_HOST=0.0.0.0 NT_NO_BROWSER=1
HEALTHCHECK --interval=30s --timeout=5s --start-period=45s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/', timeout=4)"
CMD ["python", "studio.py"]
