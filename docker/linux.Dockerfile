FROM debian:trixie-slim
ARG DEBIAN_FRONTEND=noninteractive
ARG WORKDIR=/home/copykitten
WORKDIR $WORKDIR

# Install the toolchain.

RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /usr/local/bin/
RUN uv python install 3.10 3.11 3.12 3.13 3.14 \
    && uv tool install maturin
ENV PATH=/root/.local/bin:$PATH

RUN curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs \
      | sh -s -- -y --profile minimal --default-toolchain stable
ENV PATH=/root/.cargo/bin:$PATH

# Pre-populate the cargo cache. Fetching a workspace requires every
# member manifest to be present, so copy them and stub their sources.

COPY Cargo.toml Cargo.lock $WORKDIR/
COPY src/copykitten/Cargo.toml $WORKDIR/src/copykitten/
COPY src/copykitten-watcher/Cargo.toml $WORKDIR/src/copykitten-watcher/
RUN mkdir -p src/copykitten/src src/copykitten-watcher/src \
    && touch src/copykitten/src/lib.rs src/copykitten-watcher/src/lib.rs \
    && cargo fetch \
    && rm -rf src

COPY requirements-dev.txt pyproject.toml README.md $WORKDIR/
RUN uv venv --python 3.10 .venv && uv pip install -r requirements-dev.txt --python .venv

# Install platform-specific dependencies.

ARG DEPENDENCIES
RUN apt-get update && apt-get install -y --no-install-recommends $DEPENDENCIES \
    && rm -rf /var/lib/apt/lists/*

# Copy sources, build the crate, execute the entrypoint.

COPY /python $WORKDIR/python/
COPY /src $WORKDIR/src/
COPY /tests $WORKDIR/tests/
RUN maturin build
RUN uv run -m maturin_import_hook site install

COPY --chmod=+x docker/entrypoint.sh /usr/local/bin/entrypoint.sh
COPY tox.ini $WORKDIR/
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
