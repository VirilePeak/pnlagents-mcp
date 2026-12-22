FROM python:3.12-alpine
WORKDIR /app
COPY pnlagents_mcp.py /app/pnlagents_mcp.py
USER nobody
ENTRYPOINT ["python3", "-u", "/app/pnlagents_mcp.py"]
