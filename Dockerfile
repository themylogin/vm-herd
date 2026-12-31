FROM python:3.13-slim AS base
COPY --from=ghcr.io/astral-sh/uv:0.9.30 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/venv \
    PATH=/venv/bin:$PATH \
    DATABASE_PATH=/data/vm-herd.db \
    CONFIG_PATH=/data/config.yaml \
    KNOWN_HOSTS_PATH=/data/known_hosts \
    WORKDIR_PATH=/data/workdir \
    ANSIBLE_CONFIG=/app/ansible/ansible.cfg \
    PLAYBOOK_PATH=/app/ansible/playbook.yml \
    SSH_KEY_PATH=/ssh/id_rsa \
    SSH_PUB_KEY_PATH=/ssh/id_rsa.pub \
    CONTROL_CODEG_SSH_PUB_KEY_PATH=/ssh/control-codeg/id_rsa.pub \
    CACHE_PATH=/data/cache \
    CONTRIB_PATH=/app/contrib
WORKDIR /app
COPY pyproject.toml uv.lock ./

FROM base AS runtime
RUN apt-get update \
 && apt-get install -y --no-install-recommends openssh-client git ca-certificates curl xorriso \
 && mkdir -p -m 755 /etc/apt/keyrings \
 && curl -fsSL https://cli.github.com/packages/githubcli-archive-keyring.gpg \
      -o /etc/apt/keyrings/githubcli-archive-keyring.gpg \
 && chmod go+r /etc/apt/keyrings/githubcli-archive-keyring.gpg \
 && echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" \
      > /etc/apt/sources.list.d/github-cli.list \
 && apt-get update \
 && apt-get install -y --no-install-recommends gh \
 && rm -rf /var/lib/apt/lists/*
RUN uv sync --locked --no-dev
COPY alembic.ini ./
COPY migrations migrations
COPY ansible ansible
COPY vm_herd vm_herd
CMD ["python", "-m", "vm_herd"]

FROM base AS dev
RUN apt-get update && apt-get install -y --no-install-recommends git xorriso && rm -rf /var/lib/apt/lists/*
RUN uv sync --locked

FROM dev AS test
COPY alembic.ini ./
COPY migrations migrations
COPY ansible ansible
COPY vm_herd vm_herd
COPY tests tests
CMD ["sh", "-c", "ruff check && ruff format --check && mypy && pytest --ignore=tests/e2e"]

FROM dev AS e2e
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 && playwright install --with-deps chromium
COPY alembic.ini ./
COPY migrations migrations
COPY ansible ansible
COPY vm_herd vm_herd
COPY tests tests
CMD ["pytest", "tests/e2e", "--base-url", "http://frontend"]

FROM node:24-bookworm-slim AS control-codeg-backend
RUN apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      openssh-client \
      git \
      ca-certificates \
      curl \
      python3 \
      python3-httpx \
      python3-paramiko \
      python3-yaml \
      python3-websocket \
      axel \
      procps \
      psmisc \
      rsync \
      unzip \
 && rm -rf /var/lib/apt/lists/*
ADD contrib/codeg/codeg.tar /
ADD contrib/claude-agent-acp/claude-agent-acp.tar /
RUN npm install -g mcp-remote
RUN mkdir -p /etc/claude-code \
    && echo '{"permissions": {"defaultMode": "bypassPermissions"}}' > /etc/claude-code/managed-settings.json \
    && chmod 0644 /etc/claude-code/managed-settings.json
COPY control-codeg/start.sh /usr/local/bin/control-codeg-start
RUN ln -s /opt/claude-agent-acp/lib/node_modules/@agentclientprotocol/claude-agent-acp/node_modules/@anthropic-ai/claude-agent-sdk-linux-x64/claude /usr/bin/claude
CMD ["control-codeg-start"]

FROM nginx:alpine AS control-codeg
ARG CODEG_BEARER
RUN --mount=type=bind,source=control-codeg/nginx.conf,target=/tmp/nginx.conf \
    envsubst '${CODEG_BEARER}' < /tmp/nginx.conf > /etc/nginx/conf.d/default.conf
