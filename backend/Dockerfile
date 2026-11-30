FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
# uv installs the packages several times faster than pip; if it ever fails, plain pip takes over
RUN (pip install --no-cache-dir uv && uv pip install --system --no-cache -r requirements.txt) || pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
