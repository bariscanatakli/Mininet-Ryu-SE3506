#!/bin/bash

echo "=== Directly Fixing Server Identification and Load Balancer ==="

# Fix server1
echo "Fixing Server 1..."
server1 bash -c 'cat > /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard/index.html << EOF
<!DOCTYPE html>
<html>
<head><title>Server 1</title></head>
<body>
<h1>DASH Streaming Server</h1>
<div class="server-id">Server 1</div>
<p>IP Address: 10.0.0.101</p>
<p><a href="/bbb_30fps/bbb_30fps.mpd">Access DASH Content</a></p>
</body>
</html>
EOF'

# Fix server2
echo "Fixing Server 2..."
server2 bash -c 'cat > /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard/index.html << EOF
<!DOCTYPE html>
<html>
<head><title>Server 2</title></head>
<body>
<h1>DASH Streaming Server</h1>
<div class="server-id">Server 2</div>
<p>IP Address: 10.0.0.102</p>
<p><a href="/bbb_30fps/bbb_30fps.mpd">Access DASH Content</a></p>
</body>
</html>
EOF'

# Fix server3
echo "Fixing Server 3..."
server3 bash -c 'cat > /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard/index.html << EOF
<!DOCTYPE html>
<html>
<head><title>Server 3</title></head>
<body>
<h1>DASH Streaming Server</h1>
<div class="server-id">Server 3</div>
<p>IP Address: 10.0.0.103</p>
<p><a href="/bbb_30fps/bbb_30fps.mpd">Access DASH Content</a></p>
</body>
</html>
EOF'

# Restart web servers
echo "Restarting web servers..."
server1 bash -c "pkill -f 'python3 -m http.server' || true; cd /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard && python3 -m http.server 8000 &"
server2 bash -c "pkill -f 'python3 -m http.server' || true; cd /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard && python3 -m http.server 8000 &"
server3 bash -c "pkill -f 'python3 -m http.server' || true; cd /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard && python3 -m http.server 8000 &"

sleep 1

# Create and restart load balancer
echo "Setting up load balancer..."
lb bash -c 'cat > /tmp/lb.py << EOF
#!/usr/bin/env python3
import http.server
import socketserver
import urllib.request
import threading
import time

# Server addresses
SERVERS = ["http://10.0.0.101:8000", "http://10.0.0.102:8000", "http://10.0.0.103:8000"]
current_server = 0
server_lock = threading.Lock()

class LoadBalancer(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        global current_server
        
        # Round-robin server selection
        with server_lock:
            # Get current server
            server_idx = current_server
            server = SERVERS[server_idx]
            
            # IMPORTANT: Move to next server for next request
            current_server = (current_server + 1) % len(SERVERS)
            print(f"Request {self.path} routed to server{server_idx+1}: {server}")
        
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
            self.wfile.write(response.read())
        except Exception as e:
            print(f"Error: {e}")
            self.send_response(500)
            self.send_header("Content-type", "text/plain")
            self.end_headers()
            self.wfile.write(f"Error: {str(e)}".encode())

# Create server with explicit bind
print("Starting load balancer on port 8000")
server = socketserver.ThreadingTCPServer(("", 8000), LoadBalancer)
server.serve_forever()
EOF'

lb bash -c 'chmod +x /tmp/lb.py'
lb bash -c 'pkill -f "python3 /tmp" || true'
lb bash -c 'python3 /tmp/lb.py > /tmp/lb.log 2>&1 &'
echo "Load balancer restarted"

# Wait a moment for services to start
sleep 2

# Test the fix
echo -e "\n=== Testing Server Identity ==="
echo "Server 1:"
h1 wget -q -O - http://10.0.0.101:8000/ | grep -A 1 "server-id"
echo "Server 2:"
h1 wget -q -O - http://10.0.0.102:8000/ | grep -A 1 "server-id"
echo "Server 3:"
h1 wget -q -O - http://10.0.0.103:8000/ | grep -A 1 "server-id"

echo -e "\n=== Testing Load Balancer Round-Robin ==="
echo "Request 1:"
h1 wget -q -O - http://10.0.0.100:8000/ | grep -A 1 "server-id"
echo "Request 2:"
h1 wget -q -O - http://10.0.0.100:8000/ | grep -A 1 "server-id"
echo "Request 3:"
h1 wget -q -O - http://10.0.0.100:8000/ | grep -A 1 "server-id"
echo "Request 4:"
h1 wget -q -O - http://10.0.0.100:8000/ | grep -A 1 "server-id"

echo -e "\n=== Fix completed ==="
echo "Run: h1 python3 ./test_lb.py to verify the load balancer distribution"
