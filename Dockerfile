FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=secret,id=ca,target=/tmp/ca if [ -f /tmp/ca ]; then export PIP_CERT=/tmp/ca; fi && pip install --no-cache-dir -r requirements.txt && mkdir /data && chown 10001 /data
COPY contracts contracts
COPY ui ui
COPY adapters.py app.py core.py test_core.py test_contracts.py test_integration.py ./
RUN chmod -R a+rX /app
ENV DB=/data/state.db PYTHONDONTWRITEBYTECODE=1
USER 10001
RUN python -m unittest discover -v
CMD ["python","app.py","demo"]
