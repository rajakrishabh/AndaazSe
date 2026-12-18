"""Run from the project root with port 8000 free. Only contact loopback."""

import http.client
import subprocess
import sys
import time


def main():
    server = subprocess.Popen([sys.executable, "-m", "app.main"])
    connection = http.client.HTTPConnection("127.0.0.1", 8000, timeout=2)
    try:
        for _ in range(8):
            if server.poll() is not None:
                raise RuntimeError("Server exited during startup")
            try:
                connection.connect()
                break
            except (ConnectionRefusedError, TimeoutError):
                time.sleep(0.1)
        else:
            raise RuntimeError("Server startup timed out")

        for url in (
            "/",
            "/api/health",
            "/docs",
            "/openapi.json",
            "/css/styles.css",
            "/js/app.js",
            "/assets/handi.svg",
            "/js/docs.js",
        ):
            connection.request("GET", url)
            response = connection.getresponse()
            data = response.read()
            print(url, response.status)
            if server.poll() is not None or response.status != 200 or not data:
                raise RuntimeError(f"Unexpected response from {url}")
            if url == "/api/health" and data != b'{"status":"ok"}':
                raise RuntimeError("Unexpected health payload")
    finally:
        connection.close()
        server.terminate()
        server.wait(timeout=5)


if __name__ == "__main__":
    main()
