FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install dependencies
COPY requirements-platform.txt .
RUN pip install --no-cache-dir -r requirements-platform.txt

# Copy source code and models
COPY app/ app/
COPY models/ models/
COPY src/ src/
COPY playbooks/ playbooks/

# Expose API port
EXPOSE 8000

# Run FastAPI via Uvicorn
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
