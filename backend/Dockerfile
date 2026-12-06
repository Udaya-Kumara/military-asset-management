FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV PORT=8000
EXPOSE 8000
# Set JWT_SECRET_KEY (and DATABASE_URL for MySQL) when running the container.
CMD ["sh", "-c", "python seed.py && gunicorn -b 0.0.0.0:${PORT} 'app:create_app()'"]
