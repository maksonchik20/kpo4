FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY contracts.py database.py messaging.py ./
ARG SERVICE
COPY ${SERVICE}.py main.py
CMD ["uvicorn", "main:app", "--host", "0.0.0.0"]
