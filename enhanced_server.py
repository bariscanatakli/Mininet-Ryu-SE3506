#!/usr/bin/env python3

import os
import sys
import http.server
import socketserver
import time
from urllib.parse import unquote

class EnhancedServer(http.server.SimpleHTTPRequestHandler):
    """Enhanced HTTP server with DASH streaming support and directory listings"""
    
    def __init__(self, *args, **kwargs):
        self.server_id = kwargs.pop('server_id', 'unknown')
        self.server_root = kwargs.pop('server_root', f'/tmp/server_www/s{self.server_id}')
        super().__init__(*args, directory=self.server_root, **kwargs)
    
    def log_message(self, format, *args):
        """Enhanced logging with server ID"""
        sys.stderr.write(f"Server {self.server_id} - [{time.asctime()}] {format % args}\n")
    
    def do_GET(self):
        """Handle GET requests with proper MIME types for DASH"""
        # Set path to server's root directory
        path = unquote(self.path)
        file_path = self.server_root + path
        
        # Check if it's a directory request
        if os.path.isdir(file_path):
            # Check for index.html
            if os.path.exists(file_path + '/index.html'):
                self.path = path + '/index.html'
            else:
                # Generate directory listing
                self.send_response(200)
                self.send_header('Content-type', 'text/html')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                
                # Create simple directory listing
                dir_listing = f"""
                <!DOCTYPE html>
                <html>
                <head>
                    <title>Directory listing for {path}</title>
                    <style>
                        body {{ font-family: Arial, sans-serif; margin: 20px; }}
                        h1 {{ color: #333; }}
                        ul {{ list-style-type: none; padding: 0; }}
                        li {{ margin: 8px 0; }}
                        a {{ color: #0066cc; text-decoration: none; }}
                        a:hover {{ text-decoration: underline; }}
                    </style>
                </head>
                <body>
                    <h1>Directory listing for {path}</h1>
                    <ul>
                """
                
                try:
                    for item in os.listdir(file_path):
                        if os.path.isdir(os.path.join(file_path, item)):
                            dir_listing += f'<li>📁 <a href="{path}/{item}/">{item}/</a></li>\n'
                        else:
                            dir_listing += f'<li>📄 <a href="{path}/{item}">{item}</a></li>\n'
                    
                    dir_listing += """
                    </ul>
                    <hr>
                    <p>Enhanced Server</p>
                    </body>
                    </html>
                    """
                    
                    self.wfile.write(dir_listing.encode())
                except Exception as e:
                    self.wfile.write(f"Error listing directory: {str(e)}".encode())
                return
        
        # Special handling for DASH content types
        if path.endswith('.mpd'):
            self.send_response(200)
            self.send_header('Content-type', 'application/dash+xml')
            self.send_header('Access-Control-Allow-Origin', '*')
            with open(file_path, 'rb') as f:
                content = f.read()
            self.send_header('Content-Length', str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return
        elif path.endswith('.m4s'):
            self.send_response(200)
            self.send_header('Content-type', 'video/iso.segment')
            self.send_header('Access-Control-Allow-Origin', '*')
            with open(file_path, 'rb') as f:
                content = f.read()
            self.send_header('Content-Length', str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return
        elif path.endswith('.mp4'):
            self.send_response(200)
            self.send_header('Content-type', 'video/mp4')
            self.send_header('Access-Control-Allow-Origin', '*')
            with open(file_path, 'rb') as f:
                content = f.read()
            self.send_header('Content-Length', str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return
        
        # For other files, use the parent class
        super().do_GET()
        
        # Add CORS headers for all responses
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Origin, X-Requested-With, Content-Type, Accept, Range')
    
    def do_OPTIONS(self):
        """Support OPTIONS requests for CORS preflight"""
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Origin, X-Requested-With, Content-Type, Accept, Range')
        self.send_header('Access-Control-Max-Age', '86400')  # 24 hours
        self.end_headers()

def run_server(server_id=1, port=8000):
    """Run the enhanced server with DASH support"""
    server_root = f'/tmp/server_www/s{server_id}'
    
    # Create directory structure if it doesn't exist
    os.makedirs(server_root, exist_ok=True)
    os.makedirs(f"{server_root}/video", exist_ok=True)
    
    # Create a basic index.html if it doesn't exist
    if not os.path.exists(f"{server_root}/index.html"):
        with open(f"{server_root}/index.html", 'w') as f:
            f.write(f"""<!DOCTYPE html>
<html>
<head>
    <title>Server {server_id}</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 40px; }}
        h1 {{ color: #333; }}
        ul {{ list-style-type: none; padding: 0; }}
        li {{ margin: 10px 0; }}
        a {{ color: #0066cc; text-decoration: none; }}
        a:hover {{ text-decoration: underline; }}
    </style>
</head>
<body>
    <h1>Streaming Server {server_id}</h1>
    <p>This is server {server_id} running at port {port}.</p>
    <ul>
        <li><a href="/video/">DASH Video Files</a></li>
        <li><a href="/video/bbb_30fps.mpd">DASH Manifest</a></li>
    </ul>
</body>
</html>
""")
    
    # Set up and run the server
    handler = lambda *args, **kwargs: EnhancedServer(*args, server_id=server_id, server_root=server_root, **kwargs)
    httpd = socketserver.ThreadingTCPServer(("", port), handler)
    
    print(f"Server {server_id} running at http://0.0.0.0:{port}/")
    httpd.serve_forever()

if __name__ == "__main__":
    server_id = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    run_server(server_id)
