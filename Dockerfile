FROM python:3.12-slim AS base

WORKDIR /app

# Install system dependencies
RUN apt-get update && \
    apt-get install -y --no-install-recommends curl && \
    rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source code
COPY src/ src/

# Create sandbox directory
RUN mkdir -p /tmp/agent-forge-sandbox

# Expose ports
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Run the API server
CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000"]

# --- Dashboard build stage ---
FROM node:20-slim AS dashboard-build

WORKDIR /dashboard
COPY dashboard/package.json dashboard/package-lock.json* ./
RUN npm install
COPY dashboard/ .
RUN npm run build

# --- Production stage ---
FROM base AS production

# Copy built dashboard for serving via FastAPI static files
COPY --from=dashboard-build /dashboard/dist /app/dashboard/dist

CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
