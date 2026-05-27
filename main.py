"""Local dev server — runs on http://localhost:8002"""

from wsgiref.simple_server import make_server
from src.index import app

if __name__ == "__main__":
    with make_server("", 8002, app) as httpd:
        print("Partiful API dev server at http://localhost:8002")
        httpd.serve_forever()
