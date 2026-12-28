FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir fastapi==0.115.14 uvicorn==0.34.3
COPY server.py speech.py cloud.py analysis_local.py evidence.py ./
USER 10001:10001
ENV SMYSL_MODE=relay SMYSL_DATA=/data SMYSL_BIND=0.0.0.0
CMD ["python","-B","server.py"]
