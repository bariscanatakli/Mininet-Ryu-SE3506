#!/bin/bash
# filepath: /home/mininet/flowMeMaybe/dash_network_project/run_demo.sh
# DASH Network Demo runner script

GREEN='\033[0;32m'
BLUE='\033[0;34m'
RED='\033[0;31m'
YELLOW='\033[0;33m'
NC='\033[0m' # No Color

echo -e "${BLUE}=== DASH Video Streaming Network Demo ===${NC}"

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

# Create project directory if it doesn't exist
if [ ! -d "/home/mininet/flowMeMaybe/dash_network_project" ]; then
  echo -e "${YELLOW}Creating project directory...${NC}"
  mkdir -p /home/mininet/flowMeMaybe/dash_network_project
fi

# Copy dash.all.debug.js to project directory if needed
if [ ! -f "/home/mininet/flowMeMaybe/dash_network_project/dash.all.debug.js" ]; then
  echo -e "${YELLOW}Copying DASH.js player library...${NC}"
  cp /home/mininet/flowMeMaybe/dash.all.debug.js /home/mininet/flowMeMaybe/dash_network_project/ 2>/dev/null
  if [ $? -ne 0 ]; then
    echo -e "${RED}Error: Could not copy dash.all.debug.js file${NC}"
    exit 1
  fi
fi

# Clean up any existing instances
echo -e "${YELLOW}Cleaning up existing instances...${NC}"
sudo mn -c > /dev/null 2>&1
sudo pkill -f ryu-manager > /dev/null 2>&1
sudo pkill -f "python3 -m http.server 8000" > /dev/null 2>&1

# Start the Ryu controller
echo -e "${YELLOW}Starting Ryu controller...${NC}"
cd /home/mininet/flowMeMaybe/dash_network_project
ryu-manager --verbose ryu_controller.py > ryu_controller.log 2>&1 &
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

# Start the network topology with more verbose output
echo -e "${YELLOW}Starting network topology...${NC}"
sudo python3 network_topology.py 2>&1 | tee network_output.log
exit_code=${PIPESTATUS[0]}

if [ $exit_code -ne 0 ]; then
    echo -e "${RED}Network topology script failed with exit code $exit_code. Check network_output.log for details.${NC}"
else
    echo -e "${GREEN}Network topology script completed successfully.${NC}"
fi

# After the user exits the Mininet CLI, clean up
echo -e "${YELLOW}Cleaning up...${NC}"
sudo kill $controller_pid > /dev/null 2>&1
sudo mn -c > /dev/null 2>&1

echo -e "${GREEN}Demo completed${NC}"