FROM mcr.microsoft.com/playwright/python:v1.60.0-jammy

WORKDIR /app

# Base image has no C compiler - uv's pydantic-core source-build fallback needs one.
RUN apt-get update && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# .python-version pins uv's interpreter - without it, uv's newest-match drifted
# 3.14 -> 3.15 between builds and broke Playwright's driver (segfault).
COPY pyproject.toml uv.lock .python-version ./

# Install dependencies (no dev, no editable, sync from lockfile)
RUN uv sync --frozen --no-dev --no-install-project

# Copy source
COPY src/ ./src/
COPY config.yaml status.json README.md ./

# Install the project itself
RUN uv sync --frozen --no-dev

# Import only - sync_playwright().start() segfaults in Docker's build sandbox
# (both native amd64 and arm64); the real pod runtime launches chromium fine.
RUN uv run python -c "import playwright.sync_api; print('playwright import ok')"

ENV PATH="/app/.venv/bin:$PATH"

ENTRYPOINT ["python", "-m", "better_bot.bot"]
CMD []
