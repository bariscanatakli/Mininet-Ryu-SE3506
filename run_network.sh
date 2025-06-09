#!/bin/bash

PROJECT_DIR="/home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506"
SERVER_COUNT=5
CONTROLLER_PORT=6653

# Colors for terminal output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}=== Enhanced DASH Streaming Network Setup ===${NC}"

# Function to clean up resources
cleanup() {
    echo -e "${YELLOW}Cleaning up resources...${NC}"
    sudo mn -c > /dev/null 2>&1
    
    # Kill any running controllers
    sudo pkill -f "ryu-manager" > /dev/null 2>&1
    
    # Kill any running servers
    pkill -f "python3 /tmp/enhanced_server" > /dev/null 2>&1
    pkill -f "python3 /tmp/enhanced_load_balancer.py" > /dev/null 2>&1
    
    # Delete any lingering interfaces
    for intf in $(ip link show | grep -o '[s,h][0-9]-eth[0-9]\+' 2>/dev/null); do
        sudo ip link delete $intf 2>/dev/null
    done
    
    echo -e "${GREEN}Cleanup complete${NC}"
}

# Function to check if a port is in use
check_port() {
    local port=$1
    if netstat -tuln | grep -q ":$port "; then
        return 0  # Port is in use
    else
        return 1  # Port is free
    fi
}

# Function to wait for a service to start on a port
wait_for_service() {
    local port=$1
    local service=$2
    local max_attempts=$3
    local attempt=1
    
    echo -ne "${YELLOW}Waiting for $service to start on port $port...${NC}"
    
    while ! check_port $port; do
        echo -n "."
        sleep 1
        attempt=$((attempt+1))
        if [ $attempt -gt $max_attempts ]; then
            echo -e "\n${RED}$service did not start after $max_attempts seconds.${NC}"
            return 1
        fi
    done
    
    echo -e "\n${GREEN}$service is running on port $port.${NC}"
    return 0
}

# Cleanup first
cleanup

# Setup Open vSwitch
echo -e "${YELLOW}Setting up Open vSwitch...${NC}"
chmod +x $PROJECT_DIR/setup_ovs.sh
$PROJECT_DIR/setup_ovs.sh
if [ $? -ne 0 ]; then
    echo -e "${RED}Failed to setup Open vSwitch. Exiting.${NC}"
    exit 1
fi

# Launch the Ryu controller in background
echo -e "${GREEN}Starting Ryu controller...${NC}"
cd $PROJECT_DIR
tmux new-session -d -s ryu_controller "ryu-manager --observe-links streaming_controller.py"
sleep 2

# Wait for controller to start
wait_for_service $CONTROLLER_PORT "Ryu controller" 10
if [ $? -ne 0 ]; then
    echo -e "${RED}Failed to start Ryu controller. Check for errors.${NC}"
    tmux capture-pane -t ryu_controller -p
    exit 1
fi

echo -e "${GREEN}Ryu controller started successfully (tmux session: ryu_controller)${NC}"

# Launch the network
echo -e "${GREEN}Starting network with $SERVER_COUNT servers...${NC}"
sudo python3 $PROJECT_DIR/enhanced_network.py --servers $SERVER_COUNT
network_exit=$?

if [ $network_exit -ne 0 ]; then
    echo -e "${RED}Network failed to start properly (exit code: $network_exit).${NC}"
    
    # Show last few lines of controller log
    echo -e "${YELLOW}Controller logs:${NC}"
    tmux capture-pane -t ryu_controller -p | tail -n 15
    
    # Check OVS status
    echo -e "${YELLOW}OVS status:${NC}"
    sudo ovs-vsctl show
fi

# Instructions for user
echo -e "${YELLOW}To view the Ryu controller logs:${NC}"
echo -e "  ${GREEN}tmux attach -t ryu_controller${NC}"
echo -e "${YELLOW}To detach from tmux:${NC}"
echo -e "  ${GREEN}Press Ctrl+B then D${NC}"

echo -e "${BLUE}Done!${NC}"
