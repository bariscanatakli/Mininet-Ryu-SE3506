#!/usr/bin/env python3

import http.server
import socketserver
import urllib.request
import urllib.parse
import threading
import time
import os
import sys

# Load balancer configuration
LB_PORT = 8000
LB_IP = "10.0.0.100"

# Backend server configuration - detect available servers
SERVERS = []
for i in range(1, 6):  # Check servers 1 through 5
    SERVERS.append(f"http://10.0.0.10{i}:8000")
print(f"Load balancer will distribute to these servers: {SERVERS}")

# Static files configuration
LB_STATIC_ROOT = "/tmp/lb_static_www"
STATIC_FILES_MAP = {
    "/": "index.html",
    "/index.html": "index.html",
    "/simple_player.html": "simple_player.html",
    "/enhanced_player.html": "enhanced_player.html",
    "/network_stats.html": "network_stats.html",
    "/dash.all.debug.js": "dash.all.debug.js"
}

# MIME type mapping for proper Content-Type headers
CONTENT_TYPES = {
    ".html": "text/html",
    ".js": "application/javascript",
    ".css": "text/css",
    ".mpd": "application/dash+xml",
    ".m4s": "video/iso.segment",
    ".m4v": "video/mp4",
    ".mp4": "video/mp4"
}

# Log file configuration
LOG_FILE_PATH = "/tmp/loadbalancer.log"
LOG_FILE = open(LOG_FILE_PATH, "w")

# Server round-robin state
current_server = 0
server_lock = threading.Lock()

# Function to get file extension from path
def get_file_extension(path):
    """Get the file extension from a path"""
    for ext in list(CONTENT_TYPES.keys()):
        if path.lower().endswith(ext):
            return ext
    return None

class EnhancedLoadBalancer(http.server.BaseHTTPRequestHandler):
    """Load balancer with CORS support, proper Content-Type headers and HEAD request handling"""
    
    def log_request(self, code='-', size='-'):
        """Override to reduce log clutter"""
        path = self.path.split('?')[0]  # Strip query params for logging
        self.log_message('"%s" %s %s', self.requestline, str(code), str(size))
    
    def log_message(self, format, *args):
        """Log to our file"""
        message = f"{self.address_string()} - - [{self.log_date_time_string()}] {format % args}\n"
        LOG_FILE.write(message)
        LOG_FILE.flush()
    
    def end_headers(self):
        """Add CORS headers to all responses"""
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS, HEAD')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization, Range, X-Requested-With')
        self.send_header('Access-Control-Expose-Headers', 'Content-Range, Accept-Ranges, Content-Length')
        super().end_headers()
    
    def do_OPTIONS(self):
        """Handle CORS preflight requests"""
        self.send_response(200)
        self.end_headers()
    
    def do_HEAD(self):
        """Handle HEAD requests - same logic as GET but without body"""
        self._handle_request(include_body=False)
    
    def do_GET(self):
        """Handle GET requests"""
        self._handle_request(include_body=True)
    
    def _handle_request(self, include_body=True):
        """Common handler for both GET and HEAD requests"""
        path = self.path
        parsed_url = urllib.parse.urlparse(path)
        base_path = parsed_url.path
        
        # Serve dashboard files locally
        if base_path in STATIC_FILES_MAP:
            self._serve_static_file(base_path, include_body)
            return
        
        # Round-robin load balancing
        global current_server
        with server_lock:
            server_url = SERVERS[current_server]
            server_index = current_server
            current_server = (current_server + 1) % len(SERVERS)
        
        try:
            # Construct full URL for the backend server
            req_url = f"{server_url}{path}"
            self.log_message(f"Proxying request to server {server_index + 1}: {req_url}")
            
            # Create request to backend server
            req = urllib.request.Request(req_url)
            
            # Copy important headers from client request to backend request
            for header in ['User-Agent', 'Accept', 'Accept-Language', 'Accept-Encoding', 'Range']:
                if header in self.headers:
                    req.add_header(header, self.headers[header])
            
            # Make the request to the backend server
            response = urllib.request.urlopen(req, timeout=10)
            
            # Send HTTP response code to client
            self.send_response(response.getcode())
            
            # Determine correct content type based on file extension
            file_ext = get_file_extension(base_path)
            correct_content_type = None
            if file_ext:
                correct_content_type = CONTENT_TYPES.get(file_ext)
            
            # Copy response headers from backend to client (with some filtering and fixing)
            content_type_sent = False
            for header, value in response.getheaders():
                header_lower = header.lower()
                
                # Filter out headers we'll add ourselves
                if header_lower in ['connection', 'transfer-encoding', 
                                  'access-control-allow-origin', 'access-control-allow-methods', 
                                  'access-control-allow-headers', 'access-control-expose-headers']:
                    continue
                    
                # Fix content-type header if needed
                if header_lower == 'content-type' and correct_content_type:
                    self.send_header('Content-Type', correct_content_type)
                    content_type_sent = True
                    self.log_message(f"Fixed Content-Type from '{value}' to '{correct_content_type}'")
                else:
                    self.send_header(header, value)
            
            # Add content-type if not present but we know what it should be
            if not content_type_sent and correct_content_type:
                self.send_header('Content-Type', correct_content_type)
                self.log_message(f"Added Content-Type: {correct_content_type}")
            
            # End headers (CORS headers will be added by our overridden end_headers())
            self.end_headers()
            
            # For GET requests, send the actual content
            if include_body:
                content = response.read()
                self.wfile.write(content)
                self.log_message(f"Sent {len(content)} bytes to client")
            else:
                self.log_message("HEAD request - headers only (no content)")
                
        except Exception as e:
            self.log_message(f"Error proxying request: {str(e)}")
            self._serve_error_page(f"Error proxying to backend: {str(e)}", include_body)
    
    def _serve_static_file(self, base_path, include_body=True):
        """Serve a static file from the local filesystem"""
        try:
            file_name = STATIC_FILES_MAP[base_path]
            file_path = os.path.join(LB_STATIC_ROOT, file_name)
            
            if os.path.exists(file_path):
                file_ext = os.path.splitext(file_name)[1]
                content_type = CONTENT_TYPES.get(file_ext, "text/plain")
                
                self.send_response(200)
                self.send_header('Content-Type', content_type)
                
                if include_body:
                    with open(file_path, 'rb') as file:
                        content = file.read()
                    self.send_header('Content-Length', str(len(content)))
                    self.end_headers()
                    self.wfile.write(content)
                    self.log_message(f"Served static file: {file_name} ({len(content)} bytes)")
                else:
                    file_size = os.path.getsize(file_path)
                    self.send_header('Content-Length', str(file_size))
                    self.end_headers()
                    self.log_message(f"Served HEAD for static file: {file_name}")
            else:
                self.log_message(f"Static file not found: {file_path}")
                self._serve_error_page(f"File not found: {file_name}", include_body)
                
        except Exception as e:
            self.log_message(f"Error serving static file: {str(e)}")
            self._serve_error_page(str(e), include_body)
    
    def _serve_error_page(self, error_msg, include_body=True):
        """Serve an error page"""
        self.send_response(500)
        self.send_header('Content-Type', 'text/html')
        
        error_html = f"""
        <html><body>
        <h1>Load Balancer Error</h1>
        <p>{error_msg}</p>
        <p><a href="/">Return to Dashboard</a></p>
        </body></html>
        """.encode('utf-8')
        
        self.send_header('Content-Length', str(len(error_html)))
        self.end_headers()
        
        if include_body:
            self.wfile.write(error_html)

def main():
    """Start the load balancer server"""
    try:
        # Make sure static files directory exists
        os.makedirs(LB_STATIC_ROOT, exist_ok=True)
        
        # Create and start the server
        server = socketserver.ThreadingTCPServer(("", LB_PORT), EnhancedLoadBalancer)
        print(f"Enhanced load balancer started at {LB_IP}:{LB_PORT}")
        print(f"Balancing load across {len(SERVERS)} servers")
        print(f"Logging to {LOG_FILE_PATH}")
        print(f"Static files served from {LB_STATIC_ROOT}")
        
        # Write startup info to log file
        LOG_FILE.write(f"=== Enhanced Load Balancer Started at {time.ctime()} ===\n")
        LOG_FILE.write(f"Servers: {', '.join(SERVERS)}\n")
        LOG_FILE.flush()
        
        server.serve_forever()
        
    except KeyboardInterrupt:
        print("\nLoad balancer stopped by user")
        LOG_FILE.write(f"\n=== Load Balancer Stopped at {time.ctime()} ===\n")
        LOG_FILE.close()
    except Exception as e:
        print(f"Load balancer error: {str(e)}")
        LOG_FILE.write(f"Fatal error: {str(e)}\n")
        import traceback
        traceback.print_exc(file=LOG_FILE)
        LOG_FILE.close()
        sys.exit(1)

if __name__ == "__main__":
    main()