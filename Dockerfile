FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1

COPY pyproject.toml ./
COPY credassist credassist
COPY server server
RUN pip install --no-cache-dir -e .

# the search model is stored in the image, so a sleeping server wakes without downloading it
RUN python -c "from credassist.search import minilm; minilm()" && chmod -R a+rX .model-cache
ENV HF_HUB_OFFLINE=1

COPY content content
COPY scripts scripts

RUN useradd --system app
USER app
CMD ["sh", "-c", "uvicorn --factory server.app:from_environment --host 0.0.0.0 --port ${PORT:-8000}"]
