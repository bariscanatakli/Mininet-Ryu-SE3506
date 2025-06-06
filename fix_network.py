#!/usr/bin/env python3

import os
import subprocess
import time

def run_command(cmd):
    print(f"Running: {cmd}")
    return subprocess.run(cmd, shell=True, capture_output=True, text=True)

def main():
    print("=== Fixing Server Identification and Load Balancing ===")
    
    # Stop all existing processes to free up ports
    print("Stopping existing processes...")
    run_command("pkill -f 'python3 -m http.server' || true")
    run_command("pkill -f '/tmp/load_balancer' || true")
    run_command("pkill -f '/tmp/lb' || true")
    run_command("pkill -f 'python3 /tmp/fixed_lb.py' || true")
    time.sleep(2)
    
    # Fix server files in Mininet hosts by creating files mininet can directly access
    print("Creating server directories and files...")
    
    # Create directories for each server
    server_dirs = [
        "/home/mininet/server1",
        "/home/mininet/server2",
        "/home/mininet/server3"
    ]
    
    # Create directories if they don't exist
    for directory in server_dirs:
        run_command(f"mkdir -p {directory}")
    
    # Create HTML files with proper server identifications
    html_files = [
        (server_dirs[0], 'Server 1', '10.0.0.101'),
        (server_dirs[1], 'Server 2', '10.0.0.102'),
        (server_dirs[2], 'Server 3', '10.0.0.103')
    ]
    
    for directory, server_name, server_ip in html_files:
        html_content = f"""<!DOCTYPE html>
<html>
<head>
    <title>{server_name}</title>
    <style>
        body {{ font-family: Arial, sans-serif; text-align: center; margin-top: 50px; }}
        h1 {{ color: #333; }}
        .server-id {{ font-size: 24px; color: #0066cc; margin: 20px 0; }}
    </style>
</head>
<body>
    <h1>DASH Streaming Server</h1>
    <div class="server-id">{server_name}</div>
    <p>IP Address: {server_ip}</p>
    <p><a href="/bbb_30fps/bbb_30fps.mpd">Access DASH Content</a></p>
</body>
</html>"""
        
        # Write HTML file
        with open(f"{directory}/index.html", 'w') as f:
            f.write(html_content)
        
        # Create symlink to video content if needed
        run_command(f"ln -sf /home/mininet/flowMeMaybe/bbb_30fps {directory}/bbb_30fps")

    # Create a load balancer script
    lb_script = """#!/usr/bin/env python3

import http.server
import socketserver
import urllib.request
import threading
import sys
import time

# Configure load balancer to use specific IPs/ports for servers
SERVERS = [
    "http://10.0.0.101:8001",
    "http://10.0.0.102:8002", 
    "http://10.0.0.103:8003"
]

current_server = 0
server_lock = threading.Lock()

class LoadBalancer(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        global current_server
        
        # Select server using round robin algorithm
        with server_lock:
            server_idx = current_server
            server = SERVERS[server_idx]
            
            # IMPORTANT: Update the server index for the next request
            current_server = (current_server + 1) % len(SERVERS)
            
            print(f"Request {self.path} -> Routing to {server}")
        
        try:
            # Forward the request
            req = urllib.request.Request(f"{server}{self.path}")
            
            # Copy request headers
            for header in self.headers:
                req.add_header(header, self.headers[header])
                
            response = urllib.request.urlopen(req)
            
            # Send response status code
            self.send_response(response.getcode())
            
            # Send headers
            for header in response.getheaders():
                self.send_header(header[0], header[1])
            self.end_headers()
            
            # Send content
            self.wfile.write(response.read())
            
        except Exception as e:
            print(f"Error forwarding request: {e}")
            self.send_response(500)
            self.send_header("Content-type", "text/plain")
            self.end_headers()
            self.wfile.write(f"Load balancer error: {str(e)}".encode())

def start_server():
    try:
        httpd = socketserver.ThreadingTCPServer(("", 8000), LoadBalancer)
        print("Load balancer starting on port 8000...")
        httpd.serve_forever()
    except Exception as e:
        print(f"Failed to start load balancer: {e}")
        sys.exit(1)

if __name__ == "__main__":
    start_server()
"""
    
    # Write the load balancer script
    with open("/tmp/load_balancer.py", 'w') as f:
        f.write(lb_script)
    run_command("chmod +x /tmp/load_balancer.py")
    
    # Start web servers with different ports
    print("Starting HTTP servers on different ports...")
    os.system(f"cd {server_dirs[0]} && python3 -m http.server 8001 &")
    os.system(f"cd {server_dirs[1]} && python3 -m http.server 8002 &")
    os.system(f"cd {server_dirs[2]} && python3 -m http.server 8003 &")
    time.sleep(1)
    
    # Start load balancer
    print("Starting load balancer...")
    os.system("python3 /tmp/load_balancer.py > /tmp/lb.log 2>&1 &")
    time.sleep(2)
    
    # Test servers
    print("\n=== Testing Server Connections ===")
    for i, port in enumerate([8001, 8002, 8003], 1):
        result = run_command(f"wget -q -O - http://10.0.0.10{i}:{port}/ | grep 'server-id'")
        print(f"Server {i} (port {port}): {result.stdout.strip()}")
    
    # Test load balancer
    print("\n=== Testing Load Balancer Round-Robin ===")
    for i in range(1, 6):
        result = run_command(f"wget -q -O - http://10.0.0.100:8000/?req={i} | grep 'server-id'")
        print(f"Request {i}: {result.stdout.strip()}")
    
    print("\n=== Fix completed successfully! ===")
    print("Run: 'wget -q -O - http://10.0.0.100:8000/' a few times to test load balancer")

if __name__ == "__main__":
    main()
