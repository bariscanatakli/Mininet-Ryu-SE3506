#!/usr/bin/env python3

from mininet.net import Mininet
from mininet.cli import CLI
import os
import sys
import time
import subprocess

def run_command(command):
    """Run a shell command and return the output"""
    process = subprocess.Popen(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    stdout, stderr = process.communicate()
    return stdout.decode('utf-8').strip()

def fix_server(server_num, server_name):
    """Fix a single server's identification"""
    print(f"Fixing {server_name} identification...")
    html_content = f"""<!DOCTYPE html>
<html>
<head>
    <title>Server {server_num}</title>
    <style>
        body {{ font-family: Arial, sans-serif; text-align: center; margin-top: 50px; }}
        h1 {{ color: #333; }}
        .server-id {{ font-size: 24px; color: #0066cc; margin: 20px 0; }}
    </style>
</head>
<body>
    <h1>DASH Streaming Server</h1>
    <div class="server-id">Server {server_num}</div>
    <p>IP Address: 10.0.0.10{server_num}</p>
    <p><a href="/bbb_30fps/bbb_30fps.mpd">Access DASH Content</a></p>
</body>
</html>"""

    # Create the HTML file directly
    command = f'{server_name} bash -c \'echo "{html_content}" > /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard/index.html\''
    run_command(command)
    
    # Restart the HTTP server
    run_command(f'{server_name} pkill -f "python3 -m http.server" || true')
    run_command(f'{server_name} cd /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard && python3 -m http.server 8000 &')

def fix_load_balancer():
    """Fix the load balancer"""
    print("Fixing load balancer...")
    lb_script = """#!/usr/bin/env python3
import http.server
import socketserver
import urllib.request
import threading
import time
import sys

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
            
            # Advance to next server for next request
            current_server = (current_server + 1) % len(SERVERS)
            print(f"Request {self.path} routed to server{server_idx+1}: {server}")
        
        try:
            # Forward the request
            response = urllib.request.urlopen(f"{server}{self.path}")
            
            # Return the same status code
            self.send_response(response.getcode())
            
            # Copy all headers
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

# Create log file
sys.stdout = open('/tmp/lb.log', 'w')
sys.stderr = open('/tmp/lb.err', 'w')

# Start server
print("Starting load balancer on port 8000")
server = socketserver.ThreadingTCPServer(("", 8000), LoadBalancer)
server.serve_forever()
"""

    # Create the load balancer script
    run_command(f'lb bash -c \'echo "{lb_script}" > /tmp/lb.py\'')
    run_command('lb chmod +x /tmp/lb.py')
    
    # Kill any existing load balancers and start the new one
    run_command('lb pkill -f "python3 /tmp" || true')
    run_command('lb python3 /tmp/lb.py &')
    
    # Give it time to start
    time.sleep(2)

def test_servers():
    """Test each server and the load balancer"""
    print("\n=== Testing Server Identification ===")
    
    for i in range(1, 4):
        print(f"Server {i} response:")
        response = run_command(f'wget -q -O - http://10.0.0.10{i}:8000/ | grep server-id')
        print(response)
    
    print("\n=== Testing Load Balancer ===")
    print("Making 3 requests to test round-robin distribution:")
    
    for i in range(3):
        response = run_command(f'wget -q -O - http://10.0.0.100:8000/?req={i} | grep server-id')
        print(f"Request {i+1}: {response}")

def main():
    print("=== Fixing Server Identification and Load Balancer ===")
    
    # Fix all three servers
    fix_server(1, "server1")
    fix_server(2, "server2")
    fix_server(3, "server3")
    
    # Fix load balancer
    fix_load_balancer()
    
    # Test the fix
    test_servers()
    
    print("\n=== Fix completed! ===")
    print("To verify the load balancer distribution, run:")
    print("h1 python3 ./test_lb.py")

if __name__ == "__main__":
    main()
