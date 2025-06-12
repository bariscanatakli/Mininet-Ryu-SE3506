#!/bin/bash

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

echo -e "${BLUE}=== 8-Server Video Streaming Load Distribution Test ===${NC}"
echo -e "${YELLOW}Testing video segment distribution across 8 streaming servers...${NC}"

# Configuration
LOAD_BALANCER="10.0.0.100:8000"
NUM_REQUESTS=40  # Increased for 8 servers
VIDEO_PATH="/video/bbb_30fps.mpd"
SEGMENT_PATH="/video/bbb_30fps_640x360_1000k_1.m4s"

# Expected servers
EXPECTED_SERVERS=("10.0.0.101:8000" "10.0.0.102:8000" "10.0.0.103:8000" "10.0.0.104:8000" 
                  "10.0.0.105:8000" "10.0.0.106:8000" "10.0.0.107:8000" "10.0.0.108:8000")

# Track server distribution
declare -A server_counts
total_requests=0
successful_requests=0

# Function to make a request and track server
make_request() {
    local path=$1
    local req_id=$2
    
    echo -e "${CYAN}Request $req_id: $path${NC}"
    
    # Make request and capture headers
    response_headers=$(curl -s -I "http://$LOAD_BALANCER$path?_=$RANDOM" | tr -d '\r')
    
    # Extract status code
    status_code=$(echo "$response_headers" | grep "HTTP/" | awk '{print $2}')
    
    # Extract backend server
    backend_server=$(echo "$response_headers" | grep -i "X-Backend-Server" | awk '{print $2}')
    
    if [ -z "$backend_server" ]; then
        backend_server="unknown"
    fi
    
    # Track statistics
    total_requests=$((total_requests + 1))
    
    if [[ "$status_code" == "200" ]]; then
        successful_requests=$((successful_requests + 1))
        
        # Increment server count
        if [[ -n "$backend_server" ]]; then
            if [[ ${server_counts[$backend_server]} ]]; then
                server_counts[$backend_server]=$((server_counts[$backend_server] + 1))
            else
                server_counts[$backend_server]=1
            fi
        fi
        
        echo -e "${GREEN}✓ Success - Server: $backend_server${NC}"
    else
        echo -e "${RED}✗ Failed - Status: $status_code${NC}"
    fi
    
    # Small delay to avoid overloading
    sleep 0.3
}

# Test load balancer health
echo -e "${YELLOW}Testing load balancer health...${NC}"
health_response=$(curl -s "http://$LOAD_BALANCER/health")
if [[ $? -eq 0 ]]; then
    echo -e "${GREEN}✓ Load balancer is healthy${NC}"
    echo "$health_response" | python3 -m json.tool 2>/dev/null || echo "$health_response"
else
    echo -e "${RED}✗ Load balancer health check failed${NC}"
fi

# Test MPD manifest distribution
echo -e "\n${YELLOW}Testing MPD manifest distribution (8 requests)...${NC}"
for i in $(seq 1 8); do
    make_request "$VIDEO_PATH" "MPD-$i"
done

# Test video segment distribution
echo -e "\n${YELLOW}Testing video segment distribution ($NUM_REQUESTS requests)...${NC}"
for i in $(seq 1 $NUM_REQUESTS); do
    make_request "$SEGMENT_PATH" "Segment-$i"
done

# Display statistics
echo -e "\n${BLUE}=== Results ===${NC}"
echo -e "Total requests: $total_requests"
echo -e "Successful requests: $successful_requests ($(( successful_requests * 100 / total_requests ))%)"

echo -e "\n${YELLOW}Server Distribution:${NC}"
for server in "${!server_counts[@]}"; do
    count=${server_counts[$server]}
    percentage=$(( count * 100 / successful_requests ))
    echo -e "$server: $count requests ($percentage%)"
done

# Check distribution quality for 8 servers
echo -e "\n${BLUE}=== Distribution Analysis ===${NC}"
server_count=${#server_counts[@]}

if [[ $server_count -le 2 ]]; then
    echo -e "${RED}Poor distribution: Only $server_count servers used (Expected: 8)${NC}"
    echo -e "${YELLOW}Check if all 8 servers are running and healthy${NC}"
elif [[ $server_count -ge 6 ]]; then
    echo -e "${GREEN}Excellent distribution: $server_count out of 8 servers used${NC}"
    
    # Check if distribution follows expected weights
    echo -e "\n${YELLOW}Weight Distribution Analysis:${NC}"
    echo -e "Expected weights: S1=4, S2-S4=3, S5-S7=2, S8=1"
    
    # Analyze distribution patterns
    high_load_servers=0
    medium_load_servers=0
    low_load_servers=0
    
    for server in "${!server_counts[@]}"; do
        count=${server_counts[$server]}
        if [[ $count -ge 8 ]]; then
            high_load_servers=$((high_load_servers + 1))
        elif [[ $count -ge 4 ]]; then
            medium_load_servers=$((medium_load_servers + 1))
        else
            low_load_servers=$((low_load_servers + 1))
        fi
    done
    
    echo -e "High load servers (≥8 req): $high_load_servers"
    echo -e "Medium load servers (4-7 req): $medium_load_servers" 
    echo -e "Low load servers (<4 req): $low_load_servers"
    
elif [[ $server_count -ge 4 ]]; then
    echo -e "${YELLOW}Good distribution: $server_count out of 8 servers used${NC}"
    echo -e "${YELLOW}Consider checking if all servers are properly configured${NC}"
else
    echo -e "${YELLOW}Fair distribution: $server_count out of 8 servers used${NC}"
fi

# Test load balancer metrics
echo -e "\n${YELLOW}Fetching load balancer metrics...${NC}"
metrics_response=$(curl -s "http://$LOAD_BALANCER/metrics")
if [[ $? -eq 0 ]]; then
    echo -e "${GREEN}✓ Metrics retrieved successfully${NC}"
    echo "$metrics_response" | python3 -m json.tool 2>/dev/null || echo "$metrics_response"
else
    echo -e "${RED}✗ Failed to retrieve metrics${NC}"
fi

echo -e "\n${BLUE}=== 8-Server Test Complete ===${NC}"
echo -e "${GREEN}To view the video player: http://$LOAD_BALANCER/dashplayer.html${NC}"
echo -e "${GREEN}To view metrics: http://$LOAD_BALANCER/metrics${NC}"
echo -e "${GREEN}To check health: http://$LOAD_BALANCER/health${NC}"