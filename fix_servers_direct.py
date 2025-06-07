#!/usr/bin/env python3

import os
import subprocess
import time

def main():
    print("=== Fixing Server Identification and Load Balancer ===")
    
    # Fix server1 identification
    print("Fixing server1 identification...")
    os.system('mininet-cmd server1 "cat > /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard/index.html << \'EOF\'\n<!DOCTYPE html>\n<html>\n<head><title>Server 1</title></head>\n<body>\n<h1>DASH Streaming Server</h1>\n<div class=\"server-id\">Server 1</div>\n<p>IP: 10.0.0.101</p></body></html>\nEOF"')
    os.system('mininet-cmd server1 "pkill -f \'python3 -m http.server\' || true; cd /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard && python3 -m http.server 8000 &"')
    
    # Fix server2 identification
    print("Fixing server2 identification...")
    os.system('mininet-cmd server2 "cat > /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard/index.html << \'EOF\'\n<!DOCTYPE html>\n<html>\n<head><title>Server 2</title></head>\n<body>\n<h1>DASH Streaming Server</h1>\n<div class=\"server-id\">Server 2</div>\n<p>IP: 10.0.0.102</p></body></html>\nEOF"')
    os.system('mininet-cmd server2 "pkill -f \'python3 -m http.server\' || true; cd /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard && python3 -m http.server 8000 &"')
    
    # Fix server3 identification
    print("Fixing server3 identification...")
    os.system('mininet-cmd server3 "cat > /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard/index.html << \'EOF\'\n<!DOCTYPE html>\n<html>\n<head><title>Server 3</title></head>\n<body>\n<h1>DASH Streaming Server</h1>\n<div class=\"server-id\">Server 3</div>\n<p>IP: 10.0.0.103</p></body></html>\nEOF"')
    os.system('mininet-cmd server3 "pkill -f \'python3 -m http.server\' || true; cd /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard && python3 -m http.server 8000 &"')
    
    # Create the mininet-cmd helper if it doesn't exist
    os.system('cat > /usr/local/bin/mininet-cmd << \'EOF\'\n#!/bin/bash\nif [ "$#" -lt 2 ]; then\n  echo "Usage: $0 <host> <command>"\n  exit 1\nfi\nHOST=$1\nshift\nCOMMAND="$*"\nmn -c "$HOST $COMMAND"\nEOF')
    os.system('chmod +x /usr/local/bin/mininet-cmd')
    
    print("Waiting for servers to restart...")
    time.sleep(2)
    
    # Fix load balancer
    print("Fixing load balancer...")
    simple_lb = """#!/usr/bin/env python3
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
        
        # Select server using round robin
        with server_lock:
            server = SERVERS[current_server]
            print(f'Request from {self.client_address[0]} - Routing to {server}{self.path}')
            # Important: Advance to next server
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
            print(f'Error: {e}')
            self.send_response(500)
            self.send_header('Content-type', 'text/plain')
            self.end_headers()
            self.wfile.write(f'Error: {str(e)}'.encode())

# Create server
server = socketserver.ThreadingTCPServer(('', 8000), LoadBalancer)
print('Load balancer starting on port 8000')
server.serve_forever()
"""
    
    with open('/tmp/simple_lb.py', 'w') as f:
        f.write(simple_lb)
    
    os.system('mininet-cmd lb "pkill -f \'python3 /tmp\' || true; chmod +x /tmp/simple_lb.py; python3 /tmp/simple_lb.py > /tmp/lb.log 2>&1 &"')
    
    print("\n=== Testing Server Identity ===")
    print("Server 1:")
    os.system('wget -q -O - http://10.0.0.101:8000/ | grep "server-id" -A 1')
    print("Server 2:")
    os.system('wget -q -O - http://10.0.0.102:8000/ | grep "server-id" -A 1')
    print("Server 3:")
    os.system('wget -q -O - http://10.0.0.103:8000/ | grep "server-id" -A 1')
    
    print("\n=== Testing Load Balancer ===")
    print("Request 1:")
    os.system('wget -q -O - http://10.0.0.100:8000/ | grep "server-id" -A 1')
    print("Request 2:")
    os.system('wget -q -O - http://10.0.0.100:8000/ | grep "server-id" -A 1')
    print("Request 3:")
    os.system('wget -q -O - http://10.0.0.100:8000/ | grep "server-id" -A 1')

if __name__ == "__main__":
    main()
