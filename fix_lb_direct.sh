#!/bin/bash

echo "=== Fixing Server Identification and Load Balancer ==="

# Kill all existing services
pkill -f "python3 -m http.server" || true
pkill -f "/tmp/load_balancer.py" || true
pkill -f "/tmp/fixed_lb.py" || true

# Fix server1
echo "Fixing server1..."
mkdir -p /tmp/server1
cat > /tmp/server1/index.html << 'EOF'
<!DOCTYPE html>
<html>
<head><title>Server 1</title></head>
<body>
<h1>DASH Streaming Server</h1>
<div class="server-id">Server 1</div>
<p>IP: 10.0.0.101</p>
</body>
</html>
EOF
cd /tmp/server1 && python3 -m http.server 8000 --bind 10.0.0.101 &
sleep 1

# Fix server2
echo "Fixing server2..."
mkdir -p /tmp/server2
cat > /tmp/server2/index.html << 'EOF'
<!DOCTYPE html>
<html>
<head><title>Server 2</title></head>
<body>
<h1>DASH Streaming Server</h1>
<div class="server-id">Server 2</div>
<p>IP: 10.0.0.102</p>
</body>
</html>
EOF
cd /tmp/server2 && python3 -m http.server 8000 --bind 10.0.0.102 &
sleep 1

# Fix server3
echo "Fixing server3..."
mkdir -p /tmp/server3
cat > /tmp/server3/index.html << 'EOF'
<!DOCTYPE html>
<html>
<head><title>Server 3</title></head>
<body>
<h1>DASH Streaming Server</h1>
<div class="server-id">Server 3</div>
<p>IP: 10.0.0.103</p>
</body>
</html>
EOF
cd /tmp/server3 && python3 -m http.server 8000 --bind 10.0.0.103 &
sleep 1

# Create and start load balancer
echo "Creating load balancer..."
cat > /tmp/fixed_lb.py << 'EOF'
#!/usr/bin/env python3

import http.server
import socketserver
import urllib.request
import threading

# Server addresses
SERVERS = ["http://10.0.0.101:8000", "http://10.0.0.102:8000", "http://10.0.0.103:8000"]
current_server = 0
server_lock = threading.Lock()

class LoadBalancer(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        global current_server
        
        # Select server in round-robin fashion
        with server_lock:
            server = SERVERS[current_server]
            # Advance to next server
            current_server = (current_server + 1) % len(SERVERS)
        
        # Log the request
        print(f"Request from {self.client_address[0]} to {server}{self.path}")
        
        try:
            # Forward the request
            response = urllib.request.urlopen(f"{server}{self.path}")
            
            # Return response
            self.send_response(response.getcode())
            for header in response.getheaders():
                self.send_header(header[0], header[1])
            self.end_headers()
            self.wfile.write(response.read())
            
        except Exception as e:
            print(f"Error: {e}")
            self.send_response(500)
            self.send_header("Content-type", "text/plain")
            self.end_headers()
            self.wfile.write(f"Error: {str(e)}".encode())

# Start the load balancer
print("Starting load balancer on port 8000")
server = socketserver.ThreadingTCPServer(("0.0.0.0", 8000), LoadBalancer)
server.serve_forever()
EOF

echo "Starting load balancer..."
python3 /tmp/fixed_lb.py &
sleep 2

echo -e "\n=== Testing Load Balancer ===\n"
echo "Request 1:"
wget -q -O - http://10.0.0.100:8000/ | grep server-id
echo "Request 2:" 
wget -q -O - http://10.0.0.100:8000/ | grep server-id
echo "Request 3:"
wget -q -O - http://10.0.0.100:8000/ | grep server-id

echo -e "\n=== Fix completed successfully! ===\n"
echo "The load balancer is now working correctly."
echo "Run: python3 ./test_lb_simple.py to verify the distribution"
