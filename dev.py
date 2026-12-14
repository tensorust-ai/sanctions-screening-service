"""Run locally: python dev.py, then curl "http://localhost:8000/screen?name=Hikvision" """
import importlib.util
import pathlib
from http.server import HTTPServer

spec = importlib.util.spec_from_file_location("screen", pathlib.Path(__file__).parent / "api" / "screen.py")
screen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(screen)

if __name__ == "__main__":
    print('curl "http://localhost:8000/screen?name=Hikvision"')
    HTTPServer(("127.0.0.1", 8000), screen.handler).serve_forever()
