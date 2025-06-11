#!/bin/bash

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
PURPLE='\033[0;35m'
NC='\033[0m' # No Color

echo -e "${PURPLE}================================================${NC}"
echo -e "${PURPLE}🚀 High-Performance Load Balancer Test Suite${NC}"
echo -e "${PURPLE}================================================${NC}"
echo ""

# Check if we're in the right directory
if [ ! -f "enhanced_load_balancer.py" ]; then
    echo -e "${RED}❌ Error: Please run this script from the working_project directory${NC}"
    echo -e "${YELLOW}Expected files: enhanced_load_balancer.py, streaming_controller.py${NC}"
    exit 1
fi

# Check if Python dependencies are available
echo -e "${BLUE}🔍 Checking dependencies...${NC}"
python3 -c "import requests, concurrent.futures, statistics" 2>/dev/null
if [ $? -ne 0 ]; then
    echo -e "${YELLOW}⚠️  Installing required Python packages...${NC}"
    pip3 install requests
fi

# Function to check if a service is running
check_service() {
    local service_name=$1
    local port=$2
    local check_command=$3
    
    echo -e "${BLUE}🔍 Checking ${service_name}...${NC}"
    
    if eval $check_command; then
        echo -e "${GREEN}✅ ${service_name} is running${NC}"
        return 0
    else
        echo -e "${RED}❌ ${service_name} is not running${NC}"
        return 1
    fi
}

# Check Ryu controller
echo -e "${BLUE}📡 Checking Ryu controller...${NC}"
if netstat -tln | grep -q ":6653"; then
    echo -e "${GREEN}✅ Ryu controller is running on port 6653${NC}"
else
    echo -e "${RED}❌ Ryu controller is not running${NC}"
    echo -e "${YELLOW}Please start it with: ryu-manager --observe-links streaming_controller.py${NC}"
    exit 1
fi

# Check Mininet network
echo -e "${BLUE}🌐 Checking Mininet network...${NC}"
if sudo ovs-vsctl show | grep -q "Bridge"; then
    echo -e "${GREEN}✅ Mininet network appears to be running${NC}"
else
    echo -e "${RED}❌ Mininet network is not running${NC}"
    echo -e "${YELLOW}Please start it with: sudo python3 enhanced_network.py --servers 5${NC}"
    exit 1
fi

# Check load balancer
echo -e "${BLUE}⚖️  Checking load balancer...${NC}"
if curl -s -f http://10.0.0.100:8000/ >/dev/null 2>&1; then
    echo -e "${GREEN}✅ Load balancer is responding${NC}"
else
    echo -e "${RED}❌ Load balancer is not responding${NC}"
    echo -e "${YELLOW}The load balancer should start automatically with the network${NC}"
    exit 1
fi

# Check backend servers
echo -e "${BLUE}🖥️  Checking backend servers...${NC}"
server_count=0
for i in {1..5}; do
    if curl -s -f http://10.0.0.10${i}:8000/ >/dev/null 2>&1; then
        server_count=$((server_count + 1))
    fi
done

if [ $server_count -ge 3 ]; then
    echo -e "${GREEN}✅ ${server_count}/5 backend servers are responding${NC}"
else
    echo -e "${YELLOW}⚠️  Only ${server_count}/5 backend servers are responding${NC}"
    echo -e "${YELLOW}This may affect test results but continuing...${NC}"
fi

echo ""
echo -e "${PURPLE}🧪 Starting Performance Test Suite...${NC}"
echo -e "${BLUE}Target: 100+ RPS with Weighted Round-Robin${NC}"
echo -e "${BLUE}Expected duration: 5-10 minutes${NC}"
echo ""

# Wait a moment for user to read
sleep 2

# Run the comprehensive test suite
echo -e "${GREEN}🚀 Launching high-performance tests...${NC}"
python3 run_performance_test.py

# Capture exit code
test_exit_code=$?

echo ""
echo -e "${PURPLE}================================================${NC}"

if [ $test_exit_code -eq 0 ]; then
    echo -e "${GREEN}🎉 HIGH-PERFORMANCE TEST SUITE COMPLETED SUCCESSFULLY!${NC}"
    echo -e "${GREEN}✅ Load balancer is ready for production use${NC}"
    echo ""
    echo -e "${BLUE}📊 Access the dashboard at: http://10.0.0.100:8000/${NC}"
    echo -e "${BLUE}📈 View metrics at: http://10.0.0.100:8000/metrics${NC}"
    echo -e "${BLUE}🧪 Run manual tests: python3 dashboard/test_load_balancer.py${NC}"
else
    echo -e "${RED}❌ Some performance tests failed${NC}"
    echo -e "${YELLOW}Check the detailed results above for optimization recommendations${NC}"
fi

echo -e "${PURPLE}================================================${NC}"

# Optionally show system resource usage
echo ""
echo -e "${BLUE}📊 Current system resources:${NC}"
echo -e "${YELLOW}CPU usage:${NC}"
top -bn1 | grep "Cpu(s)" | awk '{print $2}' | cut -d'%' -f1

echo -e "${YELLOW}Memory usage:${NC}"
free -h | grep "Mem:" | awk '{print "Used: "$3" / Total: "$2" ("$3/$2*100"%)"}'

echo -e "${YELLOW}Network connections:${NC}"
netstat -tln | grep ":8000" | wc -l | awk '{print $1" connections on port 8000"}'

exit $test_exit_code
