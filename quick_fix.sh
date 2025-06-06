#!/bin/bash

echo "=== Quick Fix for Server IDs and Load Balancer ==="

# Stop all existing servers and load balancers
echo "Stopping existing processes..."
pkill -f "python3 -m http.server" || true
pkill -f "/tmp/load_balancer" || true
pkill -f "python3 /tmp" || true
sleep 2

# Create server directories with unique index.html files
echo "Creating server files..."
mkdir -p /home/mininet/server1
mkdir -p /home/mininet/server2
mkdir -p /home/mininet/server3

# Create unique index.html files
cat > /home/mininet/server1/index.html << EOL
<!DOCTYPE html>
<html>
<head><title>Server 1</title></head>
<body>
<h1>DASH Server</h1>
<div class="server-id">Server 1</div>
<p>IP: 10.0.0.101</p>
</body>
</html>
EOL

cat > /home/mininet/server2/index.html << EOL
<!DOCTYPE html>
<html>
<head><title>Server 2</title></head>
<body>
<h1>DASH Server</h1>
<div class="server-id">Server 2</div>
<p>IP: 10.0.0.102</p>
</body>
</html>
EOL

cat > /home/mininet/server3/index.html << EOL
<!DOCTYPE html>
<html>
<head><title>Server 3</title></head>
<body>
<h1>DASH Server</h1>
<div class="server-id">Server 3</div>
<p>IP: 10.0.0.103</p>
</body>
</html>
EOL

# Start web servers with different ports
echo "Starting web servers..."
cd /home/mininet/server1 && python3 -m http.server 8001 &
cd /home/mininet/server2 && python3 -m http.server 8002 &
cd /home/mininet/server3 && python3 -m http.server 8003 &

# Create load balancer script
echo "Creating load balancer script..."
cat > /tmp/lb_script.py << EOL
#!/usr/bin/env python3
import http.server
import socketserver
import urllib.request
import threading

# Server addresses
SERVERS = ["http://10.0.0.101:8001", "http://10.0.0.102:8002", "http://10.0.0.103:8003"]
current_server = 0
server_lock = threading.Lock()

class LoadBalancer(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        global current_server
        
        # Get current server and advance to next one
        with server_lock:
            server = SERVERS[current_server]
            print(f"Request {self.path} -> {server}")
            current_server = (current_server + 1) % len(SERVERS)
        
        try:
            # Forward request
            response = urllib.request.urlopen(f"{server}{self.path}")
            
            # Forward response code
            self.send_response(response.getcode())
            
            # Forward headers
            for header in response.getheaders():
                self.send_header(header[0], header[1])
            self.end_headers()
            
            # Forward body
            self.wfile.write(response.read())
            
        except Exception as e:
            print(f"Error: {e}")
            self.send_response(500)
            self.send_header("Content-type", "text/plain")
            self.end_headers()
            self.wfile.write(f"Error: {str(e)}".encode())

print("Starting load balancer on port 8000")
httpd = socketserver.ThreadingTCPServer(("", 8000), LoadBalancer)
httpd.serve_forever()
EOL

# Start load balancer
echo "Starting load balancer..."
chmod +x /tmp/lb_script.py
python3 /tmp/lb_script.py > /tmp/lb.log 2>&1 &

# Wait for startup
sleep 2

# Test servers
echo -e "\n=== Testing Servers ==="
echo "Server 1:"
wget -q -O - http://10.0.0.101:8001/ | grep -A 1 "server-id"

echo "Server 2:"
wget -q -O - http://10.0.0.102:8002/ | grep -A 1 "server-id"

echo "Server 3:"
wget -q -O - http://10.0.0.103:8003/ | grep -A 1 "server-id"

# Test load balancer
echo -e "\n=== Testing Load Balancer ==="
echo "Request 1:"
wget -q -O - http://10.0.0.100:8000/ | grep -A 1 "server-id"

echo "Request 2:"
wget -q -O - http://10.0.0.100:8000/ | grep -A 1 "server-id"

echo "Request 3:"
wget -q -O - http://10.0.0.100:8000/ | grep -A 1 "server-id"

echo -e "\n=== Fix Completed ==="
echo "Run multiple wget requests to test load balancing:"
echo "wget -q -O - http://10.0.0.100:8000/ | grep server-id"
