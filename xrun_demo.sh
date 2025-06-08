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
SERVERS=5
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
if [ ! -d "/home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/bbb_30fps" ]; then
  echo -e "${RED}Big Buck Bunny video files not found in /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/bbb_30fps${NC}"
  echo -e "${RED}Please make sure the directory exists and contains the video files.${NC}"
  exit 1
fi

# Create necessary directories
mkdir -p outputs

# Clean up any existing instances
echo -e "${YELLOW}Cleaning up existing instances...${NC}"
sudo mn -c > /dev/null 2>&1
sudo pkill -f ryu-manager > /dev/null 2>&1
sudo pkill -f "python3 -m http.server 8000" > /dev/null 2>&1
sudo pkill -f "python3 /tmp/load_balancer.py" > /dev/null 2>&1

# Start the Ryu controller
echo -e "${YELLOW}Starting Ryu controller...${NC}"
# todo: düzelt
#! ÇALIŞAN: ryu-manager $RYU_PARAMS ./ryu_controller.py > outputs/ryu_controller.log 2>&1 &
ryu-manager $RYU_PARAMS ./controller_scripts/weighted_round_robin.py > outputs/ryu_controller.log 2>&1 &
controller_pid=$!

# Wait for controller to initialize
echo -e "${YELLOW}Waiting for controller to initialize (5 seconds)...${NC}"
sleep 5

# Check if controller is running
if ps -p $controller_pid > /dev/null; then
    echo -e "${GREEN}Controller started successfully (PID: $controller_pid)${NC}"
else
    echo -e "${RED}Controller failed to start. Check outputs/ryu_controller.log for details.${NC}"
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
sudo python3 ./xnetwork_topology.py $TOPOLOGY_PARAMS 2>&1 | tee outputs/network_output.log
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