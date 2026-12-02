FROM python:3.12-slim
WORKDIR /app
COPY server/requirements.txt server/requirements.txt
RUN pip install --no-cache-dir -r server/requirements.txt
COPY server server
COPY LineDogPetv2.8.3/smartpet/remote/__init__.py LineDogPetv2.8.3/smartpet/remote/__init__.py
COPY LineDogPetv2.8.3/smartpet/remote/protocol.py LineDogPetv2.8.3/smartpet/remote/protocol.py
COPY LineDogPetv2.8.3/smartpet/__init__.py LineDogPetv2.8.3/smartpet/__init__.py
RUN useradd --system --uid 10001 pet && mkdir -p /data && chown pet /data
USER pet
ENV LINEDOG_SERVER_DB=/data/remote.db
CMD ["uvicorn","server.main:create_app","--factory","--host","0.0.0.0","--port","8765","--workers","1","--ws-max-size","16384","--no-access-log"]
