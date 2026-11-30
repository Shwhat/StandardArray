FROM debian:trixie-slim AS download
ARG SOLIDCRAFT_VERSION=0.52.0
ARG SOLIDCRAFT_SHA256=4908c2cb4408e8f2a626b5b2781a96e7726c42eb74ae292c63be3f5105d961da
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl unzip \
    && rm -rf /var/lib/apt/lists/*
RUN curl -fsSL --retry 3 "https://github.com/tangency-labs/solidcraft/releases/download/v${SOLIDCRAFT_VERSION}/solidcraft-web-${SOLIDCRAFT_VERSION}.zip" -o /tmp/solidcraft.zip \
    && echo "$SOLIDCRAFT_SHA256  /tmp/solidcraft.zip" | sha256sum -c - \
    && mkdir /web && unzip -q /tmp/solidcraft.zip -d /tmp/web \
    && entry="$(find /tmp/web -name index.html -print -quit)" \
    && test -n "$entry" && cp -a "$(dirname "$entry")/." /web/

FROM caddy:2-alpine
COPY --from=download /web/ /srv/solidcraft/
COPY containers/solidcraft.caddy /etc/caddy/Caddyfile
