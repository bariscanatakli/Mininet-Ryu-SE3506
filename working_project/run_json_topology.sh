#!/bin/bash

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}=== JSON-Based Network Topology Builder ===${NC}"

# First, set up OVS
echo -e "${YELLOW}Setting up Open vSwitch...${NC}"
./setup_ovs.sh

# Check for controller
echo -e "${YELLOW}Checking if controller is running on 127.0.0.1:6653...${NC}"
if ! nc -z -w1 127.0.0.1 6653 &>/dev/null; then
    echo -e "${YELLOW}Warning: Controller not detected on 127.0.0.1:6653${NC}"
    echo -e "${YELLOW}Please start the controller in another terminal with:${NC}"
    echo -e "${YELLOW}ryu-manager --observe-links streaming_controller.py${NC}"
    
    read -p "Continue anyway? (y/n) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
else
    echo -e "${GREEN}Controller detected!${NC}"
fi

# Run the network with JSON topology
echo -e "${YELLOW}Starting network with JSON topology...${NC}"
sudo python3 enhanced_network.py --topology network_topology.json

echo -e "${GREEN}Done!${NC}"
