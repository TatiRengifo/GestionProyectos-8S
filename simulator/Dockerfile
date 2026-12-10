FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    SIMULATOR_HOST=0.0.0.0 \
    SIMULATOR_PORT=8002 \
    BACKEND_URL=http://backend:8000 \
    MQTT_HOST=mosquitto \
    MQTT_PORT=1883 \
    MOTOR_ID=motor-01 \
    PUBLISH_INTERVAL_SEC=1.0 \
    SIMULATOR_AUTO_PUBLISH=false

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY . /app/simulator
RUN mkdir -p /app/simulator/buffer

EXPOSE 8002

CMD ["uvicorn", "simulator.app:app", "--host", "0.0.0.0", "--port", "8002"]
