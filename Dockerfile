FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Esta línea COPIA TODO lo que haya en la carpeta actual al contenedor
COPY . .
CMD ["python", "app.py"]