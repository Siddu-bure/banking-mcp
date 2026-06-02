FROM python:3.11-slim

WORKDIR /app

# Install deps first (cached layer)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the server
COPY server.py .

# MCP server listens on 8080 in SSE mode
EXPOSE 8080

# On start: seed the DB and run the server (SSE) — serves /sse
CMD ["python", "server.py"]
