#!/bin/bash

# Set colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
RED='\033[0;31m'
YELLOW='\033[0;33m'
NC='\033[0m' # No Color

echo -e "${BLUE}=== DASH Network Complete Testing Suite ===${NC}"

# Clean any existing instances
echo -e "${YELLOW}Cleaning up existing Mininet instances and processes...${NC}"
sudo mn -c > /dev/null 2>&1
sudo pkill -f ryu-manager > /dev/null 2>&1
sudo pkill -f "python3 -m http.server 8000" > /dev/null 2>&1
sudo pkill -f "python3 /tmp" > /dev/null 2>&1

# Create test scripts
echo -e "${YELLOW}Creating test scripts...${NC}"

# Create test load balancer script
cat > ./test_lb.py << 'EOF'
#!/usr/bin/env python3

import subprocess
import time
import re

def test_load_balancer():
    print("=== Testing Load Balancer Distribution ===")
    
    # Track server counts
    server_counts = {'Server 1': 0, 'Server 2': 0, 'Server 3': 0, 'Unknown': 0}
    
    # Send 15 requests to the load balancer
    for i in range(15):
        try:
            # Send request using wget
            result = subprocess.run(
                ['wget', '-q', '-O', '-', f'http://10.0.0.100:8000/?req={i}'],
                capture_output=True, 
                text=True, 
                timeout=5
            )
            
            if result.returncode == 0:
                content = result.stdout
                # Use regex to find server ID
                match = re.search(r'<div class="server-id">([^<]+)</div>', content)
                if match:
                    server_name = match.group(1)
                    if server_name in server_counts:
                        server_counts[server_name] += 1
                        print(f"Request {i+1}: {server_name}")
                    else:
                        server_counts['Unknown'] += 1
                        print(f"Request {i+1}: Unknown server: {server_name}")
                else:
                    server_counts['Unknown'] += 1
                    print(f"Request {i+1}: No server ID found in response")
            else:
                server_counts['Unknown'] += 1
                print(f"Request {i+1}: Error - {result.stderr}")
                
        except Exception as e:
            server_counts['Unknown'] += 1
            print(f"Request {i+1}: Exception - {str(e)}")
        
        # Small delay between requests
        time.sleep(0.5)
    
    # Print distribution summary
    print("\n=== Load Balancer Distribution Summary ===")
    total_requests = 15
    for server, count in sorted(server_counts.items()):
        percentage = (count / total_requests) * 100
        print(f"{server}: {count} requests ({percentage:.1f}%)")
    
    # Check if properly distributed
    active_servers = sum(1 for count in [
        server_counts['Server 1'],
        server_counts['Server 2'],
        server_counts['Server 3']
    ] if count > 0)
    
    if active_servers == 0:
        print("\n⚠️ ERROR: Load balancer is not working - no successful requests")
    elif active_servers == 1:
        print("\n⚠️ WARNING: All requests went to one server - load balancing is not working properly")
    elif active_servers > 1:
        print(f"\n✅ SUCCESS: Load balancer distributed requests across {active_servers} servers!")
        
        if active_servers == 3:
            max_count = max(server_counts['Server 1'], server_counts['Server 2'], server_counts['Server 3'])
            min_count = min(server_counts['Server 1'], server_counts['Server 2'], server_counts['Server 3'])
            if max_count - min_count <= 1:
                print("✅ PERFECT: Load distribution is even across all servers")
            else:
                print("⚠️ Distribution is uneven. Check load balancer algorithm.")

if __name__ == "__main__":
    test_load_balancer()
EOF

# Create fix script
cat > ./fix_servers.py << 'EOF'
#!/usr/bin/env python3

import os
import subprocess
import time

def main():
    print("=== Fixing Servers and Load Balancer ===")
    
    # Fix server1
    print("Setting up Server 1...")
    server1_html = """<!DOCTYPE html>
<html>
<head><title>Server 1</title></head>
<body>
<h1>DASH Streaming Server</h1>
<div class="server-id">Server 1</div>
<p>IP Address: 10.0.0.101</p>
<p><a href="/bbb_30fps/bbb_30fps.mpd">Access DASH Content</a></p>
</body>
</html>"""
    
    # Fix server2
    print("Setting up Server 2...")
    server2_html = """<!DOCTYPE html>
<html>
<head><title>Server 2</title></head>
<body>
<h1>DASH Streaming Server</h1>
<div class="server-id">Server 2</div>
<p>IP Address: 10.0.0.102</p>
<p><a href="/bbb_30fps/bbb_30fps.mpd">Access DASH Content</a></p>
</body>
</html>"""
    
    # Fix server3
    print("Setting up Server 3...")
    server3_html = """<!DOCTYPE html>
<html>
<head><title>Server 3</title></head>
<body>
<h1>DASH Streaming Server</h1>
<div class="server-id">Server 3</div>
<p>IP Address: 10.0.0.103</p>
<p><a href="/bbb_30fps/bbb_30fps.mpd">Access DASH Content</a></p>
</body>
</html>"""
    
    # Create load balancer script
    print("Creating load balancer script...")
    lb_script = """#!/usr/bin/env python3
import http.server
import socketserver
import urllib.request
import threading
import time
import sys

# Server addresses
SERVERS = ['http://10.0.0.101:8000', 'http://10.0.0.102:8000', 'http://10.0.0.103:8000']
current_server = 0
server_lock = threading.Lock()

class LoadBalancer(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        global current_server
        
        # Select server using round robin
        with server_lock:
            selected = current_server
            server = SERVERS[selected]
            # Advance to next server for next request
            current_server = (current_server + 1) % len(SERVERS)
            print(f"Request from {self.client_address[0]} - Routing to server{selected+1}")
        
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
            body = response.read()
            self.wfile.write(body)
            
        except Exception as e:
            print(f"Error: {e}")
            self.send_response(500)
            self.send_header('Content-type', 'text/plain')
            self.end_headers()
            self.wfile.write(f"Error: {str(e)}".encode())

# Write log to file
sys.stdout = open('/tmp/lb.log', 'w')
print("Load balancer starting on port 8000")

# Create server
server = socketserver.ThreadingTCPServer(('', 8000), LoadBalancer)
print("Load balancer is running")

# Start server
server.serve_forever()
"""
    
    # Use subprocess to run commands on the servers
    # Fix Server 1
    subprocess.run(['ssh', 'server1', f'echo \'{server1_html}\' > /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard/index.html'])
    subprocess.run(['ssh', 'server1', 'pkill -f "python3 -m http.server" || true'])
    subprocess.run(['ssh', 'server1', 'cd /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard && python3 -m http.server 8000 &'])
    
    # Fix Server 2
    subprocess.run(['ssh', 'server2', f'echo \'{server2_html}\' > /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard/index.html'])
    subprocess.run(['ssh', 'server2', 'pkill -f "python3 -m http.server" || true'])
    subprocess.run(['ssh', 'server2', 'cd /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard && python3 -m http.server 8000 &'])
    
    # Fix Server 3
    subprocess.run(['ssh', 'server3', f'echo \'{server3_html}\' > /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard/index.html'])
    subprocess.run(['ssh', 'server3', 'pkill -f "python3 -m http.server" || true'])
    subprocess.run(['ssh', 'server3', 'cd /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard && python3 -m http.server 8000 &'])
    
    # Fix load balancer
    subprocess.run(['ssh', 'lb', f'echo \'{lb_script}\' > /tmp/lb.py'])
    subprocess.run(['ssh', 'lb', 'chmod +x /tmp/lb.py'])
    subprocess.run(['ssh', 'lb', 'pkill -f "python3 /tmp" || true'])
    subprocess.run(['ssh', 'lb', 'python3 /tmp/lb.py &'])
    
    print("Waiting for services to start...")
    time.sleep(2)
    
    print("\n=== Testing Server Connections ===")
    # Test connections to make sure everything is working
    print("Testing Server 1:")
    res = subprocess.run(['wget', '-q', '-O', '-', 'http://10.0.0.101:8000/'], capture_output=True, text=True)
    print("Server 1 ID: " + res.stdout.split('<div class="server-id">')[1].split('</div>')[0] if '<div class="server-id">' in res.stdout else "ID not found")
    
    print("Testing Server 2:")
    res = subprocess.run(['wget', '-q', '-O', '-', 'http://10.0.0.102:8000/'], capture_output=True, text=True)
    print("Server 2 ID: " + res.stdout.split('<div class="server-id">')[1].split('</div>')[0] if '<div class="server-id">' in res.stdout else "ID not found")
    
    print("Testing Server 3:")
    res = subprocess.run(['wget', '-q', '-O', '-', 'http://10.0.0.103:8000/'], capture_output=True, text=True)
    print("Server 3 ID: " + res.stdout.split('<div class="server-id">')[1].split('</div>')[0] if '<div class="server-id">' in res.stdout else "ID not found")
    
    print("\n=== Testing Load Balancer ===")
    for i in range(5):
        res = subprocess.run(['wget', '-q', '-O', '-', f'http://10.0.0.100:8000/?req={i}'], capture_output=True, text=True)
        if '<div class="server-id">' in res.stdout:
            server_id = res.stdout.split('<div class="server-id">')[1].split('</div>')[0]
            print(f"Request {i+1}: {server_id}")
        else:
            print(f"Request {i+1}: ID not found")
    
    print("\n=== Fix completed successfully! ===")
    print("You can now run: python3 ./test_lb.py")

if __name__ == "__main__":
    main()
EOF

# Create health check script
cat > ./check_servers.sh << 'EOF'
#!/bin/bash

GREEN='\033[0;32m'
BLUE='\033[0;34m'
RED='\033[0;31m'
YELLOW='\033[0;33m'
NC='\033[0m' # No Color

echo -e "${BLUE}=== Server Health Check ===${NC}"

# Check basic connectivity
echo -e "\n${YELLOW}Checking connectivity:${NC}"
for host in 100 101 102 103; do
    ping -c 1 -W 1 10.0.0.$host > /dev/null
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}10.0.0.$host is reachable${NC}"
    else
        echo -e "${RED}10.0.0.$host is NOT reachable${NC}"
    fi
done

# Check HTTP services
echo -e "\n${YELLOW}Checking HTTP services:${NC}"
for host in 101 102 103 100; do
    wget -q --spider http://10.0.0.$host:8000/ 
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}HTTP service on 10.0.0.$host:8000 is working${NC}"
        
        # Get server identity
        server_id=$(wget -q -O - http://10.0.0.$host:8000/ | grep -o '<div class="server-id">[^<]*</div>' | sed 's/<div class="server-id">\([^<]*\)<\/div>/\1/')
        if [ ! -z "$server_id" ]; then
            echo -e "  ${YELLOW}Identity: ${GREEN}$server_id${NC}"
        else
            echo -e "  ${RED}Could not determine server identity${NC}"
        fi
    else
        echo -e "${RED}HTTP service on 10.0.0.$host:8000 is NOT working${NC}"
    fi
done

# Check load balancing
echo -e "\n${YELLOW}Testing load balancing (3 requests):${NC}"
for i in {1..3}; do
    id=$(wget -q -O - "http://10.0.0.100:8000/?req=$i" | grep -o '<div class="server-id">[^<]*</div>' | sed 's/<div class="server-id">\([^<]*\)<\/div>/\1/')
    echo -e "Request $i: ${GREEN}$id${NC}"
done

echo -e "\n${BLUE}Health check completed${NC}"
EOF

# Make scripts executable
chmod +x ./test_lb.py
chmod +x ./fix_servers.py
chmod +x ./check_servers.sh

# Start the Ryu controller
echo -e "${YELLOW}Starting Ryu controller...${NC}"
ryu-manager ./ryu_controller.py > outputs/ryu_controller.log 2>&1 &
controller_pid=$!

# Wait for controller to initialize
echo -e "${YELLOW}Waiting for controller to initialize (5 seconds)...${NC}"
sleep 5

if ! ps -p $controller_pid > /dev/null; then
    echo -e "${RED}Controller failed to start. Check outputs/ryu_controller.log for details.${NC}"
    exit 1
fi
echo -e "${GREEN}Controller started successfully (PID: $controller_pid)${NC}"

# Start the network topology
echo -e "${YELLOW}Starting network topology...${NC}"
echo -e "${BLUE}=== IMPORTANT COMMANDS ===${NC}"
echo -e "Once Mininet CLI starts, run these commands:"
echo -e "${GREEN}h1 python3 ./fix_servers.py${NC} - Fix all servers and load balancer"
echo -e "${GREEN}h1 ./check_servers.sh${NC} - Verify server connectivity"
echo -e "${GREEN}h1 python3 ./test_lb.py${NC} - Test load balancer distribution"

# Start the network
sudo python3 ./network_topology.py --servers 3

# Clean up
echo -e "${YELLOW}Cleaning up...${NC}"
sudo kill $controller_pid > /dev/null 2>&1
sudo mn -c > /dev/null 2>&1
echo -e "${GREEN}Test completed${NC}"
