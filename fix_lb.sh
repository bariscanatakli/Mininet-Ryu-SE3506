#!/bin/bash

echo "=== Fixing Servers and Load Balancer ==="

# Fix Server 1
echo "Setting up Server 1..."
server1 bash -c "echo -e '<!DOCTYPE html>
<html><head><title>Server 1</title></head>
<body><h1>Server 1</h1>
<div class=\"server-id\">Server 1</div>
<p>IP: 10.0.0.101</p></body></html>' > /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard/index.html"

# Fix Server 2
echo "Setting up Server 2..."
server2 bash -c "echo -e '<!DOCTYPE html>
<html><head><title>Server 2</title></head>
<body><h1>Server 2</h1>
<div class=\"server-id\">Server 2</div>
<p>IP: 10.0.0.102</p></body></html>' > /home/mininet/flowMeMaybe/dash_network_projectMininet-Ryu-SE3506/dashboard//index.html"

# Fix Server 3
echo "Setting up Server 3..."
server3 bash -c "echo -e '<!DOCTYPE html>
<html><head><title>Server 3</title></head>
<body><h1>Server 3</h1>
<div class=\"server-id\">Server 3</div>
<p>IP: 10.0.0.103</p></body></html>' > /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard/index.html"

# Restart web servers
echo "Restarting web servers..."
server1 bash -c "pkill -f 'python3 -m http.server' || true; cd /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard && python3 -m http.server 8000 &"
server2 bash -c "pkill -f 'python3 -m http.server' || true; cd /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard && python3 -m http.server 8000 &"
server3 bash -c "pkill -f 'python3 -m http.server' || true; cd /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard && python3 -m http.server 8000 &"

# Create and start load balancer
echo "Setting up load balancer..."
lb bash -c "cat > /tmp/lb.py << 'EOF'
#!/usr/bin/env python3
import http.server
import socketserver
import urllib.request
import threading

# Server addresses
SERVERS = ['http://10.0.0.101:8000', 'http://10.0.0.102:8000', 'http://10.0.0.103:8000']
current_server = 0
server_lock = threading.Lock()

class LoadBalancer(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        global current_server
        
        with server_lock:
            server = SERVERS[current_server]
            print(f'Forwarding to {server}{self.path}')
            current_server = (current_server + 1) % len(SERVERS)
        
        try:
            # Forward the request
            response = urllib.request.urlopen(f'{server}{self.path}')
            
            # Return the same status code
            self.send_response(response.getcode())
            
            # Send headers
            for header in response.getheaders():
                self.send_header(header[0], header[1])
            self.end_headers()
            
            # Send body
            self.wfile.write(response.read())
        except Exception as e:
            print(f'Error: {str(e)}')
            self.send_response(500)
            self.send_header('Content-type', 'text/plain')
            self.end_headers()
            self.wfile.write(f'Error: {str(e)}'.encode())

print('Starting load balancer on port 8000')
server = socketserver.ThreadingTCPServer(('', 8000), LoadBalancer)
server.serve_forever()
EOF"

lb bash -c "chmod +x /tmp/lb.py"
lb bash -c "pkill -f '/tmp/lb.py' || true; python3 /tmp/lb.py > /tmp/lb.log 2>&1 &"
echo "Load balancer started"

echo "=== Fix completed. Testing... ==="
echo "Testing Server 1:"
h1 wget -q -O - http://10.0.0.101:8000/ | grep "Server"
echo "Testing Server 2:"
h1 wget -q -O - http://10.0.0.102:8000/ | grep "Server"
echo "Testing Server 3:"
h1 wget -q -O - http://10.0.0.103:8000/ | grep "Server"
echo "Testing Load Balancer (3 requests):"
h1 wget -q -O - http://10.0.0.100:8000/ | grep "Server"
h1 wget -q -O - http://10.0.0.100:8000/ | grep "Server"
h1 wget -q -O - http://10.0.0.100:8000/ | grep "Server"

echo "=== Fix complete ==="
