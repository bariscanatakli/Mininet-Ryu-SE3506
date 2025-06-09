#!/usr/bin/env python3

import http.server
import socketserver
import urllib.request
import urllib.parse
import threading
import time
import sys
import os

# >>> ŞU LİSTEYİ DIŞARIDAN OKUYABİLİRSİN (ör. argümanla veya bir dosyadan)
SERVERS = [
    "http://10.0.0.101:8000",
    "http://10.0.0.102:8000",
    "http://10.0.0.103:8000"
]
current_server = 0
server_lock = threading.Lock()

LB_STATIC_ROOT = "/tmp/lb_static_www"
STATIC_FILES_MAP = {
    "/dashboard": "index.html",
    "/dashboard/": "index.html",
    "/dashboard/index.html": "index.html",
    "/simple_player.html": "simple_player.html",
    "/enhanced_player.html": "enhanced_player.html",
    "/network_stats.html": "network_stats.html",
    "/dash.all.debug.js": "dash.all.debug.js"
}
CONTENT_TYPES = {
    ".html": "text/html",
    ".js": "application/javascript",
    ".css": "text/css",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".ico": "image/x-icon"
}

DEBUG_FILE_PATH = "/tmp/loadbalancer_debug.log"
try:
    DEBUG_FILE = open(DEBUG_FILE_PATH, "w")
except IOError:
    DEBUG_FILE = sys.stderr

print(f"Load balancer starting. Servers: {SERVERS}. Static root: {LB_STATIC_ROOT}", file=DEBUG_FILE, flush=True)

class LoadBalancer(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        print(f"Access: {self.client_address[0]} - {format % args}", file=DEBUG_FILE, flush=True)

    def do_GET(self):
        global current_server
        path = self.path

        parsed_url = urllib.parse.urlparse(path)
        base_path = parsed_url.path

        if base_path in STATIC_FILES_MAP:
            try:
                file_name = STATIC_FILES_MAP[base_path]
                file_path = os.path.join(LB_STATIC_ROOT, file_name)
                print(f"Serving dashboard file: {file_path} for request {path}", file=DEBUG_FILE, flush=True)

                if os.path.exists(file_path):
                    with open(file_path, 'rb') as file:
                        content = file.read()
                    file_ext = os.path.splitext(file_name)[1]
                    content_type = CONTENT_TYPES.get(file_ext, "text/plain")
                    self.send_response(200)
                    self.send_header('Content-type', content_type)
                    self.send_header('Content-length', str(len(content)))
                    self.end_headers()
                    self.wfile.write(content)
                    print(f"Successfully served dashboard file: {file_path}", file=DEBUG_FILE, flush=True)
                    return
                else:
                    print(f"Dashboard file not found: {file_path}", file=DEBUG_FILE, flush=True)
            except Exception as e:
                print(f"Error serving dashboard file {file_path}: {e}", file=DEBUG_FILE, flush=True)

        print(f"Proxying request {path} to backend server", file=DEBUG_FILE, flush=True)
        with server_lock:
            server_url = SERVERS[current_server]
            current_server = (current_server + 1) % len(SERVERS)
            print(f"Selected server {current_server} (was {(current_server-1) % len(SERVERS)}): {server_url}", file=DEBUG_FILE, flush=True)

        try:
            req_url = f"{server_url}{path}"
            print(f"Full request URL: {req_url}", file=DEBUG_FILE, flush=True)
            req = urllib.request.Request(req_url)
            for header_name in ["User-Agent", "Accept", "Accept-Language", "Accept-Encoding"]:
                if header_name in self.headers:
                    req.add_header(header_name, self.headers[header_name])

            response = urllib.request.urlopen(req, timeout=10)
            self.send_response(response.getcode())
            for header, value in response.getheaders():
                if header.lower() not in ['connection', 'transfer-encoding']:
                    self.send_header(header, value)
            self.end_headers()
            response_data = response.read()
            self.wfile.write(response_data)
            response_preview = response_data[:200].decode('utf-8', errors='replace')
            print(f"Successfully proxied request to {server_url} - Response preview: {response_preview[:100]}...", file=DEBUG_FILE, flush=True)
        except Exception as e:
            print(f"Error proxying to {server_url}: {e}", file=DEBUG_FILE, flush=True)
            self.send_response(500)
            self.send_header('Content-type', 'text/plain')
            self.end_headers()
            self.wfile.write(f"Load balancer error: {str(e)}".encode())

print("Load balancer script attempting to start on port 8000", file=DEBUG_FILE, flush=True)
try:
    server = socketserver.ThreadingTCPServer(("", 8000), LoadBalancer)
    print("Load balancer successfully bound. Serving forever...", file=DEBUG_FILE, flush=True)
    server.serve_forever()
except Exception as e:
    print(f"Failed to start load balancer server: {e}", file=DEBUG_FILE, flush=True)
    sys.exit(1)
