#!/usr/bin/env python3

import os
import time
import subprocess

def run_cmd(cmd):
    """Run a command and return output"""
    print(f"Running: {cmd}")
    return os.system(cmd)

def main():
    print("=== Fixing Server Identification and Load Balancer ===")
    
    # Fix server1 identification
    print("Fixing server1...")
    html1 = """<!DOCTYPE html>
<html>
<head><title>Server 1</title></head>
<body>
<h1>DASH Streaming Server</h1>
<div class="server-id">Server 1</div>
<p>IP: 10.0.0.101</p>
</body>
</html>"""
    
    run_cmd('echo \'%s\' > /tmp/server1.html' % html1)
    run_cmd('cp /tmp/server1.html /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard/index.html')
    
    # Fix server2 identification
    print("Fixing server2...")
    html2 = """<!DOCTYPE html>
<html>
<head><title>Server 2</title></head>
<body>
<h1>DASH Streaming Server</h1>
<div class="server-id">Server 2</div>
<p>IP: 10.0.0.102</p>
</body>
</html>"""
    
    run_cmd('echo \'%s\' > /tmp/server2.html' % html2)
    run_cmd('cp /tmp/server2.html /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard/index.html')
    
    # Fix server3 identification
    print("Fixing server3...")
    html3 = """<!DOCTYPE html>
<html>
<head><title>Server 3</title></head>
<body>
<h1>DASH Streaming Server</h1>
<div class="server-id">Server 3</div>
<p>IP: 10.0.0.103</p>
</body>
</html>"""
    
    run_cmd('echo \'%s\' > /tmp/server3.html' % html3)
    run_cmd('cp /tmp/server3.html /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard/index.html')
    
    # Create a fixed load balancer
    print("Creating fixed load balancer...")
    lb_code = """#!/usr/bin/env python3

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
server = socketserver.ThreadingTCPServer(("", 8000), LoadBalancer)
server.serve_forever()
"""
    
    run_cmd('echo \'%s\' > /tmp/fixed_lb.py' % lb_code)
    
    # Stop existing services
    run_cmd('pkill -f "python3 -m http.server" || true')
    run_cmd('pkill -f "/tmp/load_balancer.py" || true')
    run_cmd('pkill -f "/tmp/fixed_lb.py" || true')
    
    # Start services directly (without using mininet exec)
    print("Starting server1...")
    run_cmd('cd /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard && python3 -m http.server 8000 &')
    time.sleep(1)
    
    print("Starting server2...")
    run_cmd('cd /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard && python3 -m http.server 8000 &')
    time.sleep(1)
    
    print("Starting server3...")
    run_cmd('cd /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard && python3 -m http.server 8000 &')
    time.sleep(1)
    
    print("Starting load balancer...")
    run_cmd('python3 /tmp/fixed_lb.py &')
    time.sleep(2)
    
    # Test the load balancer
    print("\n=== Testing Load Balancer ===")
    print("Making 3 requests to test round-robin distribution:")
    for i in range(3):
        print(f"Request {i+1}:")
        run_cmd(f'wget -q -O - http://10.0.0.100:8000/ | grep "server-id"')
    
    print("\nFix completed. Run test_lb.py to verify load balancing.")

if __name__ == "__main__":
    main()
