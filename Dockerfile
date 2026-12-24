FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=secret,id=ca,target=/tmp/ca if [ -f /tmp/ca ]; then export PIP_CERT=/tmp/ca; fi && pip install --no-cache-dir -r requirements.txt && mkdir /data && chown 10001 /data
COPY contracts contracts
COPY ui ui
COPY checks/exports.py checks/exports.py
COPY deploy/nginx.conf deploy/nginx.conf
COPY production production
COPY growth growth
COPY *.py storage.sql ./
RUN chmod -R a+rX /app
ENV DB=/data/state.db PYTHONDONTWRITEBYTECODE=1
USER 10001
RUN python -m unittest discover -v && python -m unittest growth.check_listings
CMD ["python","app.py","demo"]
