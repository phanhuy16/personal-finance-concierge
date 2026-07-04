FROM python:3.11-slim

WORKDIR /app

# Install dependencies directly
RUN pip install --no-cache-dir fastapi uvicorn google-adk[gcp] google-cloud-aiplatform google-cloud-firestore google-cloud-pubsub python-dotenv google-cloud-logging opentelemetry-instrumentation-google-genai

# Copy code
# Build context must be the workspace root (parent of submission_frontend/)
# so that app/ package is accessible alongside the frontend files.
COPY submission_frontend/main.py .
COPY submission_frontend/index.html .
COPY app/ app/

# Expose port 8080
EXPOSE 8080

# Command to run
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
