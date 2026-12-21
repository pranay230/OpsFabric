FROM python:3.12-slim
WORKDIR /app
COPY server.py ./server.py
COPY ai.py ./ai.py
COPY web ./web
EXPOSE 8000
ENV PORT=8000
CMD ["python", "server.py"]
