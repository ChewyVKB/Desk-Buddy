FROM python:3.13-slim-trixie
RUN useradd --create-home --uid 1000 buddy && mkdir -p /config /data /models && chown buddy /config /data /models
WORKDIR /app
COPY deploy/hub.lock .
RUN pip install --no-cache-dir --require-hashes --only-binary :all: -r hub.lock
COPY pyproject.toml README.md ./
COPY deskbuddy ./deskbuddy
RUN pip install --no-cache-dir --no-deps --no-build-isolation .
USER buddy
ENV DESKBUDDY_CONFIG=/config DESKBUDDY_DATA=/data DESKBUDDY_MODELS=/models PYTHONUNBUFFERED=1
ENTRYPOINT ["deskbuddy"]
CMD ["hub"]
