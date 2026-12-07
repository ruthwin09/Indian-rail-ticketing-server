"""Application launcher for the Indian Rail Ticketing COA Simulator Web UI & API."""

import argparse
import uvicorn


def main() -> None:
    parser = argparse.ArgumentParser(description="Launch Indian Rail COA Simulator Server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--reload", action="store_true")
    args = parser.parse_args()
    uvicorn.run("api.server:app", host=args.host, port=args.port, reload=args.reload)


if __name__ == "__main__":
    main()
