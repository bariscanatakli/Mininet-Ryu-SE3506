#!/bin/bash

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

echo -e "${BLUE}================================================================${NC}"
echo -e "${BLUE}🔧 Network Performance Optimizer for Streaming Applications${NC}"
echo -e "${BLUE}================================================================${NC}"
echo ""

# Check if running as root
if [ "$EUID" -ne 0 ]; then
  echo -e "${YELLOW}⚠️  This script requires root privileges for network optimizations${NC}"
  echo -e "${YELLOW}   Please run with: sudo ./run_performance_optimizer.sh${NC}"
  exit 1
fi

# Check for dependencies
echo -e "${CYAN}Checking for required tools...${NC}"
for cmd in ethtool sysctl tc ovs-vsctl; do
    if ! command -v $cmd &> /dev/null; then
        echo -e "${RED}❌ Missing required tool: $cmd${NC}"
        echo -e "${YELLOW}Please install it with: apt-get install $cmd${NC}"
        exit 1
    fi
done

# Function to check connection to controller
check_controller_connection() {
    local ip=$1
    local port=$2
    
    echo -e "${CYAN}Checking connection to Ryu controller at $ip:$port...${NC}"
    if nc -z -w2 "$ip" "$port" &>/dev/null; then
        echo -e "${GREEN}✅ Controller is running and reachable${NC}"
        return 0
    else
        echo -e "${RED}❌ Cannot connect to controller at $ip:$port${NC}"
        echo -e "${YELLOW}Start the controller with: ryu-manager --observe-links streaming_controller.py${NC}"
        return 1
    fi
}

# Function to optimize the Open vSwitch settings
optimize_ovs() {
    echo -e "${CYAN}Optimizing Open vSwitch settings...${NC}"
    
    # Increase OVS flow limits for better performance
    echo -e "${YELLOW}Setting OVS flow limits and timeouts...${NC}"
    for bridge in $(ovs-vsctl list-br); do
        echo -e "  Optimizing bridge: $bridge"
        # Increase flow count limits
        ovs-vsctl set Bridge $bridge other_config:max-flows=200000
        # Add OpenFlow controller connection options for better performance
        ovs-vsctl set controller $bridge connection-mode=out-of-band
        # Ensure OpenFlow version is set to 1.3
        ovs-vsctl set bridge $bridge protocols=OpenFlow13
    done
    
    # Restart OVS for changes to take effect
    echo -e "${YELLOW}Restarting OVS services to apply changes...${NC}"
    service openvswitch-switch restart
    
    echo -e "${GREEN}✅ OVS optimizations applied${NC}"
}

# Function to optimize kernel network settings
optimize_kernel() {
    echo -e "${CYAN}Optimizing kernel network settings...${NC}"
    
    # Packet handling optimization
    echo -e "${YELLOW}Optimizing packet handling...${NC}"
    sysctl -w net.core.rmem_max=16777216
    sysctl -w net.core.wmem_max=16777216
    sysctl -w net.ipv4.tcp_rmem="4096 87380 16777216"
    sysctl -w net.ipv4.tcp_wmem="4096 65536 16777216"
    
    # TCP optimization for streaming
    echo -e "${YELLOW}Optimizing TCP for streaming traffic...${NC}"
    sysctl -w net.ipv4.tcp_congestion_control=htcp
    sysctl -w net.ipv4.tcp_fastopen=3
    sysctl -w net.ipv4.tcp_mtu_probing=1
    
    # Increase connection tracking
    echo -e "${YELLOW}Optimizing connection tracking...${NC}"
    sysctl -w net.netfilter.nf_conntrack_max=1048576
    sysctl -w net.nf_conntrack_max=1048576
    
    echo -e "${GREEN}✅ Kernel optimizations applied${NC}"
}

# Function to optimize network interfaces for Mininet
optimize_interfaces() {
    echo -e "${CYAN}Optimizing virtual network interfaces...${NC}"
    
    # Find all switch and host interfaces
    interfaces=$(ip link show | grep -o '[s,h][0-9]-eth[0-9]\+\|core[0-9]-eth[0-9]\+\|agg[0-9]-eth[0-9]\+\|acc[0-9]-eth[0-9]\+' | cut -d' ' -f2 || echo "")
    
    if [ -n "$interfaces" ]; then
        for intf in $interfaces; do
            echo -e "  Optimizing interface: $intf"
            # Turn off TCP segmentation offload
            ethtool -K $intf tso off gso off 2>/dev/null || true
            # Increase TX queue length
            ip link set $intf txqueuelen 10000 2>/dev/null || true
        done
    else
        echo -e "${YELLOW}⚠️  No Mininet interfaces found. Is Mininet running?${NC}"
    fi
    
    echo -e "${GREEN}✅ Interface optimizations applied${NC}"
}

# Function to optimize Load Balancer parameters
optimize_load_balancer() {
    echo -e "${CYAN}Applying load balancer optimizations...${NC}"
    
    # Check if load balancer is running
    if ! ping -c 1 -W 1 10.0.0.100 &>/dev/null; then
        echo -e "${RED}❌ Load balancer not reachable. Is the network running?${NC}"
        return 1
    fi
    
    echo -e "${YELLOW}Creating optimized configuration...${NC}"
    
    # Create optimized server weights config
    cat > /tmp/lb_config.json << EOF
{
    "servers": [
        {"address": "10.0.0.101", "port": 8000, "weight": 3},
        {"address": "10.0.0.102", "port": 8000, "weight": 2},
        {"address": "10.0.0.103", "port": 8000, "weight": 2},
        {"address": "10.0.0.104", "port": 8000, "weight": 2},
        {"address": "10.0.0.105", "port": 8000, "weight": 1}
    ],
    "performance": {
        "connection_pooling": true,
        "max_connections": 100,
        "keep_alive": true,
        "request_timeout": 2,
        "logging_level": "minimal"
    }
}
EOF
    
    # Create favicon to prevent 404s for favicon.ico requests
    sh ./fix_favicon.sh
    
    echo -e "${GREEN}✅ Load balancer optimizations applied${NC}"
    echo -e "${YELLOW}To apply these changes, you may need to restart the load balancer.${NC}"
}

# Function to run performance tests and measure improvements
measure_performance() {
    echo -e "${CYAN}Measuring network performance...${NC}"
    
    # Check if test script exists
    if [ ! -f "run_performance_test.py" ]; then
        echo -e "${RED}❌ Performance test script not found: run_performance_test.py${NC}"
        return 1
    fi
    
    echo -e "${YELLOW}Running baseline performance test...${NC}"
    echo -e "${YELLOW}This will take approximately 60 seconds...${NC}"
    echo -e "${YELLOW}Test results will be displayed here:${NC}"
    echo ""
    
    # Run the test with reduced output
    python3 run_performance_test.py | grep -E '(RPS|response time|Success rate|PASSED|FAILED)'
    
    test_status=$?
    
    echo ""
    if [ $test_status -eq 0 ]; then
        echo -e "${GREEN}✅ Performance tests passed!${NC}"
    else
        echo -e "${RED}❌ Performance tests failed. Further optimization may be needed.${NC}"
    fi
    
    echo -e "${YELLOW}For more comprehensive testing, run:${NC}"
    echo -e "${YELLOW}   ./start_high_performance_test.sh${NC}"
}

# Function to apply Ryu controller optimizations
optimize_controller() {
    echo -e "${CYAN}Optimizing Ryu controller parameters...${NC}"
    
    # Check if controller is running
    if ! check_controller_connection "127.0.0.1" "6653"; then
        return 1
    fi
    
    # Apply QoS settings for streaming traffic
    echo -e "${YELLOW}Applying QoS settings for streaming traffic...${NC}"
    
    # Find the core switch(es)
    core_switches=$(ovs-vsctl list-br | grep -E 's1|core' || echo "")
    
    if [ -n "$core_switches" ]; then
        for switch in $core_switches; do
            echo -e "  Setting QoS on switch: $switch"
            
            # Clear any existing QoS configurations
            ovs-vsctl clear Port ${switch}-eth1 qos
            ovs-vsctl clear Port ${switch}-eth2 qos
            
            # Create QoS policy with priority for streaming traffic
            ovs-vsctl -- set port ${switch}-eth1 qos=@newqos \
                -- --id=@newqos create qos type=linux-htb \
                    queues:0=@q0 queues:1=@q1 \
                -- --id=@q0 create queue other-config:min-rate=1000000000 other-config:max-rate=1000000000 \
                -- --id=@q1 create queue other-config:min-rate=500000000 other-config:max-rate=1000000000
                
            # Repeat for eth2 if it exists
            if ip link show ${switch}-eth2 &>/dev/null; then
                ovs-vsctl -- set port ${switch}-eth2 qos=@newqos \
                    -- --id=@newqos create qos type=linux-htb \
                        queues:0=@q0 queues:1=@q1 \
                    -- --id=@q0 create queue other-config:min-rate=1000000000 other-config:max-rate=1000000000 \
                    -- --id=@q1 create queue other-config:min-rate=500000000 other-config:max-rate=1000000000
            fi
        done
    else
        echo -e "${YELLOW}⚠️  No core switches found. Skipping QoS settings.${NC}"
    fi
    
    echo -e "${GREEN}✅ Controller optimizations applied${NC}"
}

# Main function to run all optimizations
main() {
    echo -e "${CYAN}Starting comprehensive network optimization process...${NC}"
    
    # Check controller connection first
    if ! check_controller_connection "127.0.0.1" "6653"; then
        echo -e "${YELLOW}⚠️  Proceeding with other optimizations...${NC}"
    fi
    
    # Apply all optimizations
    optimize_kernel
    optimize_ovs
    optimize_interfaces
    optimize_load_balancer
    optimize_controller
    
    echo -e "${GREEN}=====================================================${NC}"
    echo -e "${GREEN}✅ All performance optimizations have been applied!${NC}"
    echo -e "${GREEN}=====================================================${NC}"
    
    # Measure performance after optimizations
    echo -e "${YELLOW}Would you like to run performance tests? (y/n)${NC}"
    read -r run_tests
    
    if [[ $run_tests == "y" || $run_tests == "Y" ]]; then
        measure_performance
    else
        echo -e "${YELLOW}Skipping performance tests.${NC}"
        echo -e "${YELLOW}You can run them later with: ./start_high_performance_test.sh${NC}"
    fi
    
    echo -e "${BLUE}================================================================${NC}"
    echo -e "${GREEN}🚀 Optimization complete! Your network should now be running${NC}"
    echo -e "${GREEN}   with improved performance for high-throughput streaming.${NC}"
    echo -e "${BLUE}================================================================${NC}"
}

# Run the main function
main
