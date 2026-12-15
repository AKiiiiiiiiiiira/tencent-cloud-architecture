from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

routes = {"/": ("index.html","text/html"), "/app.js": ("app.js","text/javascript"),
          "/style.css": ("style.css","text/css"), "/api/events": ("/data/events.json","application/json")}

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        route = routes.get(urlsplit(self.path).path)
        if not route:
            return self.send_error(404)
        try:
            body = Path(route[0]).read_bytes()
        except OSError:
            return self.send_error(503)
        self.send_response(200)
        self.send_header("Content-Type",route[1]+"; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Security-Policy","default-src 'self'; img-src data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        if self.command == "GET":
            self.wfile.write(body)
    do_HEAD = do_GET

if __name__ == "__main__":
    ThreadingHTTPServer(("",8080),Handler).serve_forever()
