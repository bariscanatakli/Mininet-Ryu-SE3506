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
