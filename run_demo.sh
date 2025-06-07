#!/bin/bash
# filepath: /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/run_demo.sh

GREEN='\033[0;32m'
BLUE='\033[0;34m'
RED='\033[0;31m'
YELLOW='\033[0;33m'
NC='\033[0m' # No Color

echo -e "${BLUE}=== DASH Video Streaming Network Demo with Load Balancing ===${NC}"

# Parse command line arguments
USE_DEBUG=false
SERVERS=3
RYU_PARAMS=""

while [[ $# -gt 0 ]]; do
  case $1 in
    --debug)
      USE_DEBUG=true
      RYU_PARAMS="--verbose"
      shift
      ;;
    --servers)
      SERVERS="$2"
      shift 2
      ;;
    *)
      echo -e "${RED}Unknown option: $1${NC}"
      echo "Usage: ./run_demo.sh [--debug] [--servers COUNT]"
      echo "  --debug: Enable debug logging"
      echo "  --servers COUNT: Number of streaming servers (default: 3)"
      exit 1
      ;;
  esac
done

# Function to check if a command exists
command_exists() {
  command -v "$1" >/dev/null 2>&1
}

# Check for required dependencies
echo -e "${YELLOW}Checking for dependencies...${NC}"

missing_deps=0
for cmd in python3 ryu-manager mn; do
  if ! command_exists $cmd; then
    echo -e "${RED}$cmd is not installed${NC}"
    missing_deps=1
  else
    echo -e "${GREEN}$cmd is installed${NC}"
  fi
done

if [ $missing_deps -eq 1 ]; then
  echo -e "${RED}Please install missing dependencies and try again.${NC}"
  exit 1
fi

# Check if the Big Buck Bunny directory exists
if [ ! -d "/home/mininet/flowMeMaybe/bbb_30fps" ]; then
  echo -e "${RED}Big Buck Bunny video files not found in /home/mininet/flowMeMaybe/bbb_30fps${NC}"
  echo -e "${RED}Please make sure the directory exists and contains the video files.${NC}"
  exit 1
fi

# Create necessary directories
if [ ! -d "./dash.js" ]; then
  echo -e "${YELLOW}Creating js directory...${NC}"
  mkdir -p ./dash.js
fi

# Copy dash.all.debug.js if needed
if [ ! -f "./dash.all.debug.js" ]; then
  echo -e "${YELLOW}Copying DASH.js player library...${NC}"
  cp /home/mininet/flowMeMaybe/dash.all.debug.js ./dashboard/dash.all.debug.js 2>/dev/null
  if [ $? -ne 0 ]; then
    echo -e "${RED}Error: Could not copy dash.all.debug.js file${NC}"
    exit 1
  fi
fi

# Create or update test scripts
echo -e "${YELLOW}Creating/updating test scripts...${NC}"
cat > ./server_health.sh << 'EOF'
#!/bin/bash

GREEN='\033[0;32m'
BLUE='\033[0;34m'
RED='\033[0;31m'
YELLOW='\033[0;33m'
NC='\033[0m' # No Color

echo -e "${BLUE}=== DASH Video Streaming Network Health Check ===${NC}"

# Function to check if host is reachable
check_host() { # Placeholder
    echo "Checking host $1 (Placeholder)..."
}

# Function to check HTTP service
check_http() { # Placeholder
    echo "Checking HTTP on $1:$2 (Placeholder)..."
}

# Check basic connectivity to key hosts
echo -e "\n${BLUE}=== Basic Connectivity ===${NC}"
check_host 10.0.0.100  # Load Balancer
check_host 10.0.0.101  # Server 1
check_host 10.0.0.102  # Server 2
check_host 10.0.0.103  # Server 3

# Check HTTP services
echo -e "\n${BLUE}=== HTTP Services ===${NC}"
check_http 10.0.0.101 8000  # Server 1
check_http 10.0.0.102 8000  # Server 2
check_http 10.0.0.103 8000  # Server 3
check_http 10.0.0.100 8000  # Load Balancer

# Check load balancing
echo -e "\n${BLUE}=== Load Balancing Test ===${NC}"
echo -e "${YELLOW}Sending multiple requests to load balancer...${NC}"

for i in {1..10}; do
  echo -n "$i: "
  wget -q -O - http://10.0.0.100:8000/ | grep -o "Server [1-3]" || echo "No server response"
  sleep 0.5
done

echo -e "\n${GREEN}Health check completed${NC}"
EOF

cat > ./test_load_balancer.py << 'EOF'
#!/usr/bin/env python3

import subprocess
import time
import sys
import re

def run_cmd(cmd):
    """Run a command and return the output and return code"""
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=10)
        return result.stdout.strip(), result.returncode
    except subprocess.TimeoutExpired:
        return "Error: Command timed out", -1 # Using -1 for timeout
    except Exception as e:
        return f"Error: {str(e)}", -2 # Using -2 for other exceptions


def test_load_balancer():
    print("=== Testing Load Balancer Distribution ===")
    
    # Test direct connection to each server first
    print("\nTesting direct server connections:")
    servers_working = True
    
    for i in range(1, 4): # Assuming 3 servers for this test script
        # Check for the specific server ID string
        output, rc = run_cmd(f"wget -q -O - http://10.0.0.10{i}:8000/ | grep 'You are connected to Server {i}'")
        if rc == 0 and output: # Grep returns 0 if match found
            print(f"✓ Server {i} (10.0.0.10{i}) correctly identified.")
        else:
            full_output, _ = run_cmd(f"wget -q -O - http://10.0.0.10{i}:8000/")
            print(f"✗ Server {i} (10.0.0.10{i}) not correctly identified or unreachable. RC: {rc}. Grep Output: '{output}'. Full Output (first 100 chars): '{full_output[:100]}'")
            servers_working = False
    
    if not servers_working:
        print("\n✗ Some backend servers are not working correctly. Load balancer test might fail or be misleading.")
        # Optionally, exit here if strict testing is required:
        # print("Exiting due to backend server issues.")
        # return

    # Track server distribution
    server_counts = {1: 0, 2: 0, 3: 0, 'Unknown': 0}
    
    print("\nTesting load balancer (15 requests):")
    # Make requests to the load balancer
    for i in range(1, 16):
        # print(f"\nRequest {i}:") # Verbose, can be enabled for debugging
        output, rc = run_cmd(f"wget -q -O - http://10.0.0.100:8000/?req={i}")
        
        if rc != 0:
            print(f"Request {i}: Error connecting to load balancer (10.0.0.100:8000). RC: {rc}. Output: {output}")
            server_counts['Unknown'] += 1
            time.sleep(0.3)
            continue

        # Determine which server responded
        match_server1 = re.search(r'You are connected to Server 1', output)
        match_server2 = re.search(r'You are connected to Server 2', output)
        match_server3 = re.search(r'You are connected to Server 3', output)

        if match_server1:
            # print("Request {i}: Served by Server 1")
            server_counts[1] += 1
        elif match_server2:
            # print("Request {i}: Served by Server 2")
            server_counts[2] += 1
        elif match_server3:
            # print("Request {i}: Served by Server 3")
            server_counts[3] += 1
        else:
            print(f"Request {i}: Unknown server response. Output (first 100 chars): '{output[:100]}...'")
            server_counts['Unknown'] += 1
        
        # Small delay between requests
        time.sleep(0.3)
    
    # Print distribution summary
    print("\n=== Load Balancer Distribution Summary ===")
    total_requests = 15
    for server_id_key in [1, 2, 3, 'Unknown']:
        count = server_counts[server_id_key]
        percentage = (count / total_requests) * 100 if total_requests > 0 else 0
        print(f"Server {server_id_key}: {count} requests ({percentage:.1f}%)")
    
    # Check distribution quality
    active_servers = sum(1 for sid in [1, 2, 3] if server_counts[sid] > 0)
    
    # Define SERVERS for the evenness check, matching the typical setup
    SERVERS_CONFIG_FOR_TEST = ["http://10.0.0.101:8000", "http://10.0.0.102:8000", "http://10.0.0.103:8000"]

    if server_counts['Unknown'] == total_requests:
         print("\n⚠️ ERROR: All requests to LB resulted in Unknown responses or errors!")
    elif active_servers == 0 and server_counts['Unknown'] < total_requests :
        print("\n⚠️ ERROR: Load balancer is not working - no successful requests to known servers!")
    elif active_servers < 3 and active_servers > 0:
        print(f"\n⚠️ WARNING: Load balancer only distributed requests to {active_servers} server(s). Expected 3.")
    elif active_servers == 3:
        print("\n✓ SUCCESS: Load balancer distributed requests across all 3 servers!")
        
        min_reqs = min(server_counts[1], server_counts[2], server_counts[3])
        max_reqs = max(server_counts[1], server_counts[2], server_counts[3])
        # A simple check for evenness: difference should not be too large.
        # For 15 requests and 3 servers, ideal is 5 each. Max diff of 1 is perfect.
        # Max diff of total_requests / num_servers could be a threshold for "reasonably even".
        if max_reqs - min_reqs <= (total_requests // len(SERVERS_CONFIG_FOR_TEST)) + 1 : 
             print("✓ Distribution is reasonably even.")
        else:
            print(f"⚠️ Distribution might be uneven (min: {min_reqs}, max: {max_reqs})")
    else: # Should not happen if logic is correct
        print("\nLoad balancer status unclear. Review counts.")

if __name__ == "__main__":
    test_load_balancer()
EOF

# Ensure scripts are executable
echo -e "${YELLOW}Setting executable permissions for scripts...${NC}"
chmod +x ./server_health.sh
chmod +x ./test_load_balancer.py

# Clean up any existing instances
echo -e "${YELLOW}Cleaning up existing instances...${NC}"
sudo mn -c > /dev/null 2>&1
sudo pkill -f ryu-manager > /dev/null 2>&1
sudo pkill -f "python3 -m http.server 8000" > /dev/null 2>&1
sudo pkill -f haproxy > /dev/null 2>&1
sudo pkill -f "python3 /tmp/load_balancer.py" > /dev/null 2>&1

# Start the Ryu controller
echo -e "${YELLOW}Starting Ryu controller...${NC}"
ryu-manager $RYU_PARAMS ./ryu_controller.py > outputs/ryu_controller.log 2>&1 &
controller_pid=$!

# Wait for controller to initialize
echo -e "${YELLOW}Waiting for controller to initialize (5 seconds)...${NC}"
sleep 5

# Check if controller is running
if ps -p $controller_pid > /dev/null; then
    echo -e "${GREEN}Controller started successfully (PID: $controller_pid)${NC}"
else
    echo -e "${RED}Controller failed to start. Check ryu_controller.log for details.${NC}"
    exit 1
fi

# Prepare network topology parameters
TOPOLOGY_PARAMS=""
if [ "$USE_DEBUG" = true ]; then
    TOPOLOGY_PARAMS="--debug"
    echo -e "${YELLOW}Debug logging enabled${NC}"
fi

TOPOLOGY_PARAMS="$TOPOLOGY_PARAMS --servers $SERVERS"
echo -e "${YELLOW}Network will be configured with $SERVERS streaming servers and load balancer${NC}"

# Start the network topology
echo -e "${YELLOW}Starting network topology...${NC}"
sudo python3 ./network_topology.py $TOPOLOGY_PARAMS 2>&1 | tee outputs/network_output.log
exit_code=${PIPESTATUS[0]}

if [ $exit_code -ne 0 ]; then
    echo -e "${RED}Network topology script failed with exit code $exit_code. Check outputs/network_output.log for details.${NC}"
else
    echo -e "${GREEN}Network topology script completed successfully.${NC}"
fi

# After the user exits the Mininet CLI, clean up
echo -e "${YELLOW}Cleaning up...${NC}"
sudo kill $controller_pid > /dev/null 2>&1
sudo mn -c > /dev/null 2>&1

echo -e "${GREEN}Demo completed${NC}"