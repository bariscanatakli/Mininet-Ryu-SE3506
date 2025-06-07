#!/bin/bash

echo "=== Fixing Servers and Load Balancer ==="

# Fix Server 1
echo "Setting up Server 1..."
server1 bash -c "cat > /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard/index.html << 'EOF'
<!DOCTYPE html>
<html>
<head><title>Server 1</title>
<style>body{font-family:Arial;text-align:center;margin-top:50px;}
.server-id{font-size:24px;color:#0066cc;margin:20px 0;}
</style></head>
<body>
<h1>DASH Streaming Server</h1>
<div class=\"server-id\">Server 1</div>
<p>IP Address: 10.0.0.101</p>
<p><a href=\"/bbb_30fps/bbb_30fps.mpd\">Access DASH Content</a></p>
</body>
</html>
EOF"

# Fix Server 2
echo "Setting up Server 2..."
server2 bash -c "cat > /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard/index.html << 'EOF'
<!DOCTYPE html>
<html>
<head><title>Server 2</title>
<style>body{font-family:Arial;text-align:center;margin-top:50px;}
.server-id{font-size:24px;color:#0066cc;margin:20px 0;}
</style></head>
<body>
<h1>DASH Streaming Server</h1>
<div class=\"server-id\">Server 2</div>
<p>IP Address: 10.0.0.102</p>
<p><a href=\"/bbb_30fps/bbb_30fps.mpd\">Access DASH Content</a></p>
</body>
</html>
EOF"

# Fix Server 3
echo "Setting up Server 3..."
server3 bash -c "cat > /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard/index.html << 'EOF'
<!DOCTYPE html>
<html>
<head><title>Server 3</title>
<style>body{font-family:Arial;text-align:center;margin-top:50px;}
.server-id{font-size:24px;color:#0066cc;margin:20px 0;}
</style></head>
<body>
<h1>DASH Streaming Server</h1>
<div class=\"server-id\">Server 3</div>
<p>IP Address: 10.0.0.103</p>
<p><a href=\"/bbb_30fps/bbb_30fps.mpd\">Access DASH Content</a></p>
</body>
</html>
EOF"

# Restart web servers
echo "Restarting web servers..."
server1 bash -c "pkill -f 'python3 -m http.server 8000' || true; cd /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard && python3 -m http.server 8000 &"
server2 bash -c "pkill -f 'python3 -m http.server 8000' || true; cd /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard && python3 -m http.server 8000 &"
server3 bash -c "pkill -f 'python3 -m http.server 8000' || true; cd /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard && python3 -m http.server 8000 &"

# Fix load balancer
echo "Fixing load balancer..."
lb bash -c "cat > /tmp/lb.py << 'EOF'
#!/usr/bin/env python3
import http.server
import socketserver
import urllib.request
import threading
import time

# Server addresses
SERVERS = ['http://10.0.0.101:8000', 'http://10.0.0.102:8000', 'http://10.0.0.103:8000']
current_server = 0
server_lock = threading.Lock()

class LoadBalancer(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        global current_server
        
        # Select server and rotate
        with server_lock:
            server = SERVERS[current_server]
            print(f'Request from {self.client_address[0]} to {server}{self.path}')
            current_server = (current_server + 1) % len(SERVERS)
        
        try:
            # Forward the request
            request = urllib.request.Request(f'{server}{self.path}')
            response = urllib.request.urlopen(request)
            
            # Return response
            self.send_response(response.getcode())
            for header in response.getheaders():
                self.send_header(header[0], header[1])
            self.end_headers()
            self.wfile.write(response.read())
        except Exception as e:
            print(f'Error: {e}')
            self.send_response(500)
            self.send_header('Content-type', 'text/plain')
            self.end_headers()
            self.wfile.write(f'Error: {str(e)}'.encode())

# Create and start server
print('Starting load balancer on port 8000')
server = socketserver.ThreadingTCPServer(('', 8000), LoadBalancer)
server.serve_forever()
