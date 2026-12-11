FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
COPY static ./static
RUN useradd --create-home appuser && mkdir /app/data && chown appuser /app/data
USER appuser
EXPOSE 8000
CMD ["python", "app.py", "--host", "0.0.0.0"]
