FROM python:3.13-slim AS base
COPY --from=ghcr.io/astral-sh/uv:0.9.30 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/venv \
    PATH=/venv/bin:$PATH \
    DATABASE_PATH=/data/vm-herd.db \
    CONFIG_PATH=/data/config.yaml \
    WORKDIR_PATH=/data/workdir \
    ANSIBLE_CONFIG=/app/ansible/ansible.cfg \
    PLAYBOOK_PATH=/app/ansible/playbook.yml \
    SSH_KEY_PATH=/ssh/id_rsa \
    SSH_PUB_KEY_PATH=/ssh/id_rsa.pub
WORKDIR /app
COPY pyproject.toml uv.lock ./

FROM base AS runtime
ARG UID
ARG GID
RUN apt-get update && apt-get install -y --no-install-recommends openssh-client \
    && groupadd -g $GID vm-herd && useradd -m -u $UID -g $GID vm-herd \
    && mkdir /data && chown vm-herd:vm-herd /data
RUN uv sync --locked --no-dev
COPY alembic.ini ./
COPY migrations migrations
COPY ansible ansible
COPY vm_herd vm_herd
USER vm-herd
CMD ["python", "-m", "vm_herd"]

FROM base AS dev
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
