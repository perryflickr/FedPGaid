"""Minimal runner to start only the FastAPI app without any extra side effects.
Usage:
    python run_api_only.py  (defaults host=127.0.0.1 port=8001)
    HOST=0.0.0.0 PORT=8001 python run_api_only.py
"""
import os
import uvicorn

def main():
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8001"))
    uvicorn.run("app.main:app", host=host, port=port, reload=False, log_level="info")

if __name__ == "__main__":
    main()
