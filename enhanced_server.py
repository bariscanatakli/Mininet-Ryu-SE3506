#!/usr/bin/env python3

import http.server
import socketserver
import os
import sys

# Get server number from command line argument
if len(sys.argv) > 1:
    SERVER_NUM = int(sys.argv[1])
    print(f"Starting server {SERVER_NUM}")
else:
    SERVER_NUM = 1
    print("No server number provided, defaulting to 1")

# Server configuration
SERVER_IP = f"10.0.0.10{SERVER_NUM}"
SERVER_PORT = 8000
SERVER_ROOT = f"/tmp/server_www/s{SERVER_NUM}"

# MIME types for different file extensions
CONTENT_TYPES = {
    ".mpd": "application/dash+xml",
    ".m4s": "video/iso.segment",
    ".m4v": "video/mp4",
    ".mp4": "video/mp4",
    ".html": "text/html",
    ".js": "application/javascript",
    ".css": "text/css"
}

class EnhancedHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    """Custom request handler with HEAD support and proper MIME types"""
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=SERVER_ROOT, **kwargs)
    
    def log_message(self, format, *args):
        """Log to stdout with server number"""
        sys.stdout.write(f"[Server {SERVER_NUM}] %s - - [%s] %s\n" %
                         (self.address_string(),
                          self.log_date_time_string(),
                          format % args))
        sys.stdout.flush()
    
    def guess_type(self, path):
        """Override to provide correct MIME types for streaming files"""
        base, ext = os.path.splitext(path)
        if ext.lower() in CONTENT_TYPES:
            return CONTENT_TYPES[ext.lower()]
        return super().guess_type(path)
    
    def do_GET(self):
        """Handle GET requests with proper type detection"""
        # Log the request
        self.log_message("GET %s", self.path)
        
        # Let SimpleHTTPRequestHandler do its thing with our overrides
        super().do_GET()
    
    def do_HEAD(self):
        """Handle HEAD requests explicitly"""
        # Log the HEAD request
        self.log_message("HEAD %s", self.path)
        
        # Let SimpleHTTPRequestHandler handle it
        super().do_HEAD()

def run_server():
    """Start the HTTP server"""
    try:
        # Create server root directory if it doesn't exist
        os.makedirs(SERVER_ROOT, exist_ok=True)
        
        # Change to the server directory
        os.chdir(SERVER_ROOT)
        
        # Create server
        handler = EnhancedHTTPRequestHandler
        httpd = socketserver.TCPServer(("", SERVER_PORT), handler)
        
        print(f"Server {SERVER_NUM} serving at {SERVER_IP}:{SERVER_PORT}")
        print(f"Server root: {SERVER_ROOT}")
        print(f"Supported MIME types:")
        for ext, mime in CONTENT_TYPES.items():
            print(f"  {ext}: {mime}")
        
        # Serve forever
        httpd.serve_forever()
        
    except KeyboardInterrupt:
        print(f"\nServer {SERVER_NUM} stopped by user")
        httpd.shutdown()
    except Exception as e:
        print(f"Server {SERVER_NUM} error: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    run_server()