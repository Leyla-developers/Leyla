FROM ghcr.io/astral-sh/uv:python3.10-bookworm-slim

RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

# Сначала зависимости — слой кэшируется между сменами кода
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project --no-dev

COPY README.md LICENSE ./
COPY src ./src
COPY gradius ./gradius
COPY data ./data
COPY ship_img.png ./
RUN uv sync --frozen --no-dev

CMD ["uv", "run", "--no-dev", "leyla"]
