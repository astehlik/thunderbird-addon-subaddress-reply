FROM debian:trixie-slim

RUN apt-get update \
    && apt-get install --yes --no-install-recommends \
        bzip2 ca-certificates curl libasound2t64 libdbus-glib-1-2 libgtk-3-0t64 \
        libx11-xcb1 libxt6t64 libxtst6 python3 xz-utils \
    && rm -rf /var/lib/apt/lists/*

ARG THUNDERBIRD_VERSION
# Releases before 135 are packed with bzip2, later ones with xz.
RUN set -eu; \
    base="https://archive.mozilla.org/pub/thunderbird/releases/$THUNDERBIRD_VERSION"; \
    cd /tmp; \
    curl -fsSL "$base/SHA256SUMS" -o SHA256SUMS; \
    path="$(grep -oE "linux-x86_64/en-US/thunderbird-[^/]+\.tar\.(xz|bz2)$" SHA256SUMS | head -n 1)"; \
    curl -fsSL --create-dirs "$base/$path" -o "$path"; \
    grep " $path$" SHA256SUMS | sha256sum --check; \
    tar -xf "$path" -C /opt; \
    rm -rf SHA256SUMS linux-x86_64

RUN useradd --create-home tester
USER tester
ENV THUNDERBIRD_VERSION=$THUNDERBIRD_VERSION MOZ_HEADLESS=1 MOZ_REMOTE_ALLOW_SYSTEM_ACCESS=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /tests
CMD ["python3", "-m", "unittest", "--verbose"]
