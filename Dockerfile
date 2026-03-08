FROM python:3.11-slim
WORKDIR /app

COPY pyproject.toml README.md /app/
RUN pip install --no-cache-dir -e .

COPY . /app

EXPOSE 8000
