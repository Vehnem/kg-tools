FROM python:3.11.2@sha256:5329e75033c4446dc92d702cf8ebbeb63e549d9b83076a776f6753e10817fc3c

WORKDIR /app

COPY requirements.lock .
RUN pip3 install --no-cache-dir --timeout 120 -r requirements.lock && pip3 check

COPY wrapper/valentine_example.py .
COPY wrapper/valentine.sh .
COPY wrapper/valentine_example_v2.py .
COPY wrapper/valentine_v2.sh .
