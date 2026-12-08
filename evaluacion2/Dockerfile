FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY tracing.py internal_security.py /app/
ENV PYTHONPATH=/app
COPY services /app/services
COPY gateway /app/gateway
COPY graphql /app/graphql
COPY analytics /app/analytics
COPY docs/schema.graphql /app/docs/schema.graphql
EXPOSE 8000
