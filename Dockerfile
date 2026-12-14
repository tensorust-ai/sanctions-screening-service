FROM python:3.12-slim
WORKDIR /app
COPY api api
COPY dev.py .
EXPOSE 8000
CMD ["python", "-c", "import dev, http.server; http.server.HTTPServer(('0.0.0.0', 8000), dev.screen.handler).serve_forever()"]
