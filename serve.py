"""Serve only the static replay bundle, on loopback."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
root = Path(__file__).resolve().parent / "public"
class Server(ThreadingHTTPServer):
    request_queue_size = 64  # browsers open many connections at once; the default of 5 refuses some
server = Server(("127.0.0.1", int(sys.argv[1]) if len(sys.argv)>1 else 8796),
                partial(SimpleHTTPRequestHandler, directory=str(root)))
print(f"Pakistan Smog Replay: http://127.0.0.1:{server.server_port}/",flush=True)
server.serve_forever()
