FROM python:3.12-slim

# uv, copied from its official image
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

# Install the exact package versions from uv.lock
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
RUN uv sync --frozen --no-dev

# The guest table lives outside the image, in a volume, so it survives a new deploy
ENV GUESTS_DB=/data/guests.db
VOLUME /data

EXPOSE 8000
# 0.0.0.0 so the server is reachable from outside the container
CMD ["uv", "run", "--no-sync", "uvicorn", "wedding_sheet.api:app", "--host", "0.0.0.0", "--port", "8000"]
