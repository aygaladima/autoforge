FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76
WORKDIR /app
ARG TARGETARCH
COPY requirements-linux-${TARGETARCH}.lock .
RUN --mount=type=secret,id=ca,target=/tmp/ca if [ -f /tmp/ca ]; then export PIP_CERT=/tmp/ca; fi && pip install --no-cache-dir --only-binary=:all: --require-hashes -r requirements-linux-${TARGETARCH}.lock && mkdir /data && chown 10001 /data
COPY contracts contracts
COPY ui ui
COPY checks/exports.py checks/exports.py
COPY deploy/nginx.conf deploy/nginx.conf
COPY production production
COPY growth growth
COPY *.py storage.sql ./
RUN chmod -R a+rX /app
ENV DB=/data/state.db PYTHONDONTWRITEBYTECODE=1
RUN python -m pip check && python -m pip uninstall -y pip && python -c "import importlib.util; assert importlib.util.find_spec('pip') is None"
USER 10001
RUN python -m unittest discover -v && python -m unittest growth.check_listings
CMD ["python","app.py","demo"]
