# Hiking Advisor: FastAPI app + FAISS search + OpenAI agent.
# Build for the GCP VM (x86) from an Apple Silicon Mac:
#   docker build --platform linux/amd64 -t hiking-advisor:vX.Y.Z .
# Tag every build with a new semantic version (v0.1.0, v0.2.0, ...), never "lab".
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/opt/hf-cache \
    PORT=8000

WORKDIR /app

# 1) CPU-only PyTorch. The default wheel bundles CUDA (GPU) libraries worth
#    several GB that this CPU-only app never uses.
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu

# 2) Remaining dependencies, read straight from pyproject.toml so the list
#    lives in one place. Copying only pyproject.toml first means code edits
#    don't invalidate this slow layer.
COPY pyproject.toml .
RUN python -c "import tomllib; print('\n'.join(tomllib.load(open('pyproject.toml','rb'))['project']['dependencies']))" > /tmp/requirements.txt \
    && pip install -r /tmp/requirements.txt

# 3) Bake the embedding model into the image so containers don't download
#    it from Hugging Face on every start.
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"

# 4) App code, frontend, and data (config.py expects these at /app).
COPY backend ./backend
COPY frontend ./frontend
COPY hiking_trails_cleaned.csv hiking_trails.index ./

# Run as an unprivileged user, and never reach out to Hugging Face at runtime.
RUN useradd --create-home appuser && chown -R appuser /app /opt/hf-cache
USER appuser
ENV HF_HUB_OFFLINE=1

EXPOSE 8000

# OPENAI_API_KEY is supplied at runtime (docker run -e / Secret Manager),
# never baked into the image.
CMD ["sh", "-c", "uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port ${PORT}"]
