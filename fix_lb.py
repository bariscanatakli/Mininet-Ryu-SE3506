#!/usr/bin/env python3

import os
import subprocess
import time

# Colors for output
GREEN = '\033[92m'
BLUE = '\033[94m'
YELLOW = '\033[93m'
RED = '\033[91m'
RESET = '\033[0m'

def run_cmd(cmd, capture=False):
    """Run a command and optionally capture output"""
    print(f"{YELLOW}Running: {cmd}{RESET}")
    if capture:
        return subprocess.check_output(cmd, shell=True, text=True, stderr=subprocess.STDOUT)
    else:
        return os.system(cmd)

def fix_servers():
    """Fix server identification and load balancer"""
    print(f"\n{BLUE}=== Fixing DASH Network Setup ==={RESET}")

    # Step 1: Stop any existing HTTP servers and load balancers
    print(f"{BLUE}Step 1: Stopping existing processes...{RESET}")
    run_cmd("pkill -f 'python3 -m http.server' || true")
    run_cmd("pkill -f '/tmp/load_balancer.py' || true")
    time.sleep(1)  # Give processes time to stop

    # Step 2: Create proper web content for each server
    print(f"{BLUE}Step 2: Creating unique server content...{RESET}")
    
    # Create server directories
    for i in range(1, 4):
        server_dir = f"/tmp/server{i}"
        run_cmd(f"mkdir -p {server_dir}")
        
        # Create HTML with proper server identification
        html_content = f"""<!DOCTYPE html>
<html>
<head>
    <title>Server {i}</title>
    <style>
        body {{ font-family: Arial, sans-serif; text-align: center; margin-top: 50px; }}
        h1 {{ color: #333; }}
        .server-id {{ font-size: 24px; color: #0066cc; margin: 20px 0; }}
    </style>
</head>
<body>
    <h1>DASH Streaming Server</h1>
    <div class="server-id">Server {i}</div>
    <p>IP Address: 10.0.0.10{i}</p>
    <p><a href="/bbb_30fps/bbb_30fps.mpd">Access DASH Content</a></p>
</body>
</html>"""
        
        with open(f"{server_dir}/index.html", "w") as f:
            f.write(html_content)
        
        # Link videos if they exist
        run_cmd(f"ln -sf /home/mininet/flowMeMaybe/bbb_30fps {server_dir}/bbb_30fps 2>/dev/null || true")
    
    # Step 3: Start HTTP servers on separate ports
    print(f"{BLUE}Step 3: Starting HTTP servers...{RESET}")
    for i in range(1, 4):
        run_cmd(f"cd /tmp/server{i} && python3 -m http.server 800{i} &")
    
    # Wait for servers to start
    time.sleep(1)
    
    # Step 4: Create and start the load balancer
    print(f"{BLUE}Step 4: Creating and starting load balancer...{RESET}")
    lb_code = """#!/usr/bin/env python3
import http.server
import socketserver
import urllib.request
import threading
import time
import sys

# Server addresses with different ports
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
        
        # Select server using round robin
        with server_lock:
            server_idx = current_server
            server = SERVERS[server_idx]
            
            # IMPORTANT: Advance to next server for next request
            current_server = (current_server + 1) % len(SERVERS)
            
            print(f"Request {self.path} → Forwarding to server{server_idx+1}: {server}")
        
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
            content = response.read()
            self.wfile.write(content)
            
            # Log content preview
            content_str = content[:100].decode('utf-8', errors='replace')
            print(f"Response from server{server_idx+1} preview: {content_str}...")
            
        except Exception as e:
            print(f"Error: {e}")
            self.send_response(500)
            self.send_header("Content-type", "text/plain")
            self.end_headers()
            self.wfile.write(f"Error: {str(e)}".encode())

# Configure server
print(f"Starting load balancer on port 8000")
print(f"Routing to: {', '.join(SERVERS)}")

try:
    # Create server with explicit bind to all interfaces
    server = socketserver.ThreadingTCPServer(("", 8000), LoadBalancer)
    server.serve_forever()
except Exception as e:
    print(f"Failed to start load balancer: {e}")
    sys.exit(1)
"""
    
    # Write load balancer code to file
    with open("/tmp/load_balancer.py", "w") as f:
        f.write(lb_code)
    
    # Make executable and run
    run_cmd("chmod +x /tmp/load_balancer.py")
    run_cmd("python3 /tmp/load_balancer.py > /tmp/lb.log 2>&1 &")
    
    # Wait for load balancer to start
    time.sleep(2)
    
    # Step 5: Test servers and load balancer
    print(f"{BLUE}Step 5: Testing servers...{RESET}")
    
    # Test direct server access
    for i in range(1, 4):
        print(f"{GREEN}Testing Server {i}:{RESET}")
        try:
            output = run_cmd(f"wget -q -O - http://10.0.0.10{i}:800{i}/", capture=True)
            if f"Server {i}" in output:
                print(f"{GREEN}✓ Server {i} correctly identifies itself{RESET}")
            else:
                print(f"{RED}✗ Server {i} didn't return correct identification{RESET}")
        except Exception as e:
            print(f"{RED}✗ Error connecting to Server {i}: {e}{RESET}")
    
    # Test load balancer
    print(f"\n{BLUE}Testing load balancer...{RESET}")
    for i in range(1, 6):
        try:
            output = run_cmd(f"wget -q -O - http://10.0.0.100:8000/?req={i}", capture=True)
            for j in range(1, 4):
                if f"Server {j}" in output:
                    print(f"{GREEN}Request {i}: Served by Server {j}{RESET}")
                    break
            else:
                print(f"{RED}Request {i}: Unknown server response{RESET}")
        except Exception as e:
            print(f"{RED}Request {i}: Error - {e}{RESET}")
    
    print(f"\n{BLUE}=== Fix completed! ==={RESET}")
    print(f"{YELLOW}You can run more tests with:{RESET}")
    print(f"{YELLOW}wget -q -O - http://10.0.0.100:8000/ | grep server-id{RESET}")

if __name__ == "__main__":
    fix_servers()
