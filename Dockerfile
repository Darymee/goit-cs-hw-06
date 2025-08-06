FROM python:3.10-slim

WORKDIR /app

COPY . /app

RUN pip install --no-cache-dir pymongo

EXPOSE 3000 5000

CMD ["python", "main.py"]
