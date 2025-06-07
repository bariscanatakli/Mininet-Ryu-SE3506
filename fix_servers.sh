#!/bin/bash

# Fix server 1
echo "Fixing Server 1 identification..."
server1 bash -c 'cat > /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard/index.html << EOF
<!DOCTYPE html>
<html>
<head>
    <title>Server 1</title>
    <style>
        body { font-family: Arial, sans-serif; text-align: center; margin-top: 50px; }
        h1 { color: #333; }
        .server-id { font-size: 24px; color: #0066cc; margin: 20px 0; }
    </style>
</head>
<body>
    <h1>DASH Streaming Server</h1>
    <div class="server-id">Server 1</div>
    <p>IP Address: 10.0.0.101</p>
    <p><a href="/bbb_30fps/bbb_30fps.mpd">Access DASH Content</a></p>
</body>
</html>
EOF'

# Fix server 2
echo "Fixing Server 2 identification..."
server2 bash -c 'cat > /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard/index.html << EOF
<!DOCTYPE html>
<html>
<head>
    <title>Server 2</title>
    <style>
        body { font-family: Arial, sans-serif; text-align: center; margin-top: 50px; }
        h1 { color: #333; }
        .server-id { font-size: 24px; color: #0066cc; margin: 20px 0; }
    </style>
</head>
<body>
    <h1>DASH Streaming Server</h1>
    <div class="server-id">Server 2</div>
    <p>IP Address: 10.0.0.102</p>
    <p><a href="/bbb_30fps/bbb_30fps.mpd">Access DASH Content</a></p>
</body>
</html>
EOF'

# Fix server 3
echo "Fixing Server 3 identification..."
server3 bash -c 'cat > /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard/index.html << EOF
<!DOCTYPE html>
<html>
<head>
    <title>Server 3</title>
    <style>
        body { font-family: Arial, sans-serif; text-align: center; margin-top: 50px; }
        h1 { color: #333; }
        .server-id { font-size: 24px; color: #0066cc; margin: 20px 0; }
    </style>
</head>
<body>
    <h1>DASH Streaming Server</h1>
    <div class="server-id">Server 3</div>
    <p>IP Address: 10.0.0.103</p>
    <p><a href="/bbb_30fps/bbb_30fps.mpd">Access DASH Content</a></p>
</body>
</html>
EOF'

# Restart load balancer
echo "Restarting load balancer..."
lb bash -c 'pkill -f "python3 /tmp/load_balancer.py" || true
cat > /tmp/load_balancer.py << EOF
#!/usr/bin/env python3
import http.server
import socketserver
import urllib.request
import random
import threading
import time
import sys

# Server addresses
SERVERS = ["http://10.0.0.101:8000", "http://10.0.0.102:8000", "http://10.0.0.103:8000"]
current_server = 0
server_lock = threading.Lock()

# Debug file for tracing
DEBUG_FILE = open("/tmp/loadbalancer_debug.log", "w")
print(f"Load balancer starting with servers: {SERVERS}", file=DEBUG_FILE, flush=True)

class LoadBalancer(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        global current_server
        
        # Round-robin server selection with explicit rotation
        with server_lock:
            server_idx = current_server
            server = SERVERS[server_idx]
            
            # Advance to next server for next request
            current_server = (current_server + 1) % len(SERVERS)
            
            # Log which server was selected
            print(f"Request {self.path} → Selected server {server_idx+1}: {server}", file=DEBUG_FILE, flush=True)
        
        try:
            # Forward the request
            response = urllib.request.urlopen(f"{server}{self.path}")
            
            # Return the same status code
            self.send_response(response.getcode())
            
            # Send headers
            for header in response.getheaders():
                self.send_header(header[0], header[1])
            self.end_headers()
            
            # Send body
            body = response.read()
            self.wfile.write(body)
            
        except Exception as e:
            # Log and send error
            print(f"Error: {str(e)}", file=DEBUG_FILE, flush=True)
            self.send_response(500)
            self.send_header("Content-type", "text/plain")
            self.end_headers()
            self.wfile.write(f"Error: {str(e)}".encode())

# Create server with explicit bind
server = socketserver.ThreadingTCPServer(("", 8000), LoadBalancer)

print("Load balancer started on port 8000", file=DEBUG_FILE, flush=True)
server.serve_forever()
EOF
chmod +x /tmp/load_balancer.py
python3 /tmp/load_balancer.py > /tmp/lb.log 2>&1 &
echo "Load balancer restarted with PID: $!"'

echo "Server identification fixed. Load balancer restarted."
