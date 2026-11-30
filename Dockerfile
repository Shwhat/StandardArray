FROM debian:trixie-slim AS freecad
ARG FREECAD_VERSION=1.1.4
ARG FREECAD_SHA256=f6dc6ba676e5ac96a565ebc8d657232f94c6158e85b4352141bd1a46f6b43434
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl libgl1 libegl1 libgl1-mesa-dri libxkbcommon-x11-0 \
    libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 libxcb-render-util0 \
    libxcb-xinerama0 libxcb-xkb1 libdbus-1-3 libfontconfig1 libnss3 \
    libxcomposite1 libxdamage1 libxrandr2 libxss1 libasound2t64 libpulse0 \
    libopengl0 libsm6 libice6 libxext6 libxi6 libxt6 fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*
RUN --mount=type=bind,source=artifacts,target=/artifacts \
    if [ -f /artifacts/freecad.AppImage ]; then cp /artifacts/freecad.AppImage /tmp/freecad.AppImage; else \
    curl -fsSL --retry 3 --max-time 900 "https://github.com/FreeCAD/FreeCAD/releases/download/${FREECAD_VERSION}/FreeCAD_${FREECAD_VERSION}-Linux-x86_64-py311.AppImage" -o /tmp/freecad.AppImage; fi \
    && echo "$FREECAD_SHA256  /tmp/freecad.AppImage" | sha256sum -c - \
    && chmod +x /tmp/freecad.AppImage \
    && cd /opt && /tmp/freecad.AppImage --appimage-extract >/dev/null \
    && mv squashfs-root freecad && rm /tmp/freecad.AppImage
RUN useradd --uid 1000 --create-home cad && mkdir /work && chown cad:cad /work

FROM freecad AS desktop
RUN apt-get update && apt-get install -y --no-install-recommends \
    xvfb x11vnc novnc websockify openbox x11-utils python3-flask python3-waitress \
    && rm -rf /var/lib/apt/lists/*
COPY containers/start-desktop.sh containers/workspace.py containers/cad.js /opt/standardarray/
ENV DISPLAY=:99 WORKSPACE=/work
USER cad
WORKDIR /work
ENTRYPOINT ["sh", "/opt/standardarray/start-desktop.sh"]

FROM freecad AS plm
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3-flask python3-flask-sqlalchemy python3-flaskext.wtf python3-waitress \
    && rm -rf /var/lib/apt/lists/*
COPY --from=plm_source --chown=cad:cad nanoplm /app/nanoplm
COPY --from=plm_source db_initialize.py run_prod.py /app/
COPY containers/freecad-python.sh /opt/standardarray/
RUN chmod +x /opt/standardarray/freecad-python.sh && mkdir -p /app/instance \
    && chown cad:cad /app/instance
ENV NANOPLM_FREECAD_PYTHON=/opt/standardarray/freecad-python.sh
USER cad
WORKDIR /app
CMD ["sh", "-c", "python3 db_initialize.py && exec python3 run_prod.py"]
