#!/bin/bash

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}=== Setting up Open vSwitch ===${NC}"

# Kill any existing OVS processes
echo -e "${YELLOW}Stopping any running Open vSwitch processes...${NC}"
sudo killall ovsdb-server ovs-vswitchd 2>/dev/null
sudo rm -f /var/run/openvswitch/db.sock

# Wait for processes to terminate
sleep 1

# Start OVS database server
echo -e "${YELLOW}Starting OVS database server...${NC}"
sudo mkdir -p /var/run/openvswitch
sudo ovsdb-server --remote=punix:/var/run/openvswitch/db.sock \
                 --remote=db:Open_vSwitch,Open_vSwitch,manager_options \
                 --pidfile --detach

# Initialize the database
echo -e "${YELLOW}Initializing OVS database...${NC}"
sudo ovs-vsctl --no-wait init

# Start OVS switch daemon
echo -e "${YELLOW}Starting OVS switch daemon...${NC}"
sudo ovs-vswitchd --pidfile --detach

# Verify OVS is working
echo -e "${YELLOW}Verifying OVS setup...${NC}"
if sudo ovs-vsctl show &>/dev/null; then
    echo -e "${GREEN}OVS setup successful!${NC}"
else
    echo -e "${RED}OVS setup failed. Please check system logs.${NC}"
    exit 1
fi

# Set OpenFlow version to 1.3 for all bridges
echo -e "${YELLOW}Setting OpenFlow version to 1.3...${NC}"
# Fixed approach to set OpenFlow version - directly to bridges that exist
for bridge in $(sudo ovs-vsctl list-br); do
    sudo ovs-vsctl set bridge $bridge protocols=OpenFlow13
done
