# DASH Video Streaming in SDN Environment

This project demonstrates Dynamic Adaptive Streaming over HTTP (DASH) in a Software-Defined Network (SDN) environment using Mininet and Ryu controller. The implementation features a hierarchical network topology with Python-based load balancing for distributing video streaming requests across multiple servers.

## Architecture Overview

The project builds a scalable network topology with:

- **5 client hosts** (h1-h5) for simulating multiple users
- **Python-based load balancer** (lb) with round-robin distribution
- **Configurable streaming servers** (server1-server5, default: 3 active)
- **Hierarchical switch topology** with core and edge switches
- **Ryu SDN controller** for network management
- **NAT gateway** for external access with port forwarding

## Network Topology

```
    Internet
       |
       | (NAT: 10.0.0.254)
       |
    +------+
    |  s1  |  (Core Switch)
    +------+
    /  |   \
   /   |    \  
s8-s12 s2   s3-s7  (Edge Switches)
  |    |     |
clients LB  servers
h1-h5       server1-server5
```

## Features

- **Dynamic Load Balancing**: Python-based load balancer with round-robin algorithm
- **Scalable Architecture**: Support for 1-5 streaming servers (configurable)
- **DASH Streaming**: Adaptive bitrate streaming with Big Buck Bunny content
- **Web Dashboard**: Integrated dashboard with multiple player interfaces
- **Network Monitoring**: Real-time statistics and health checking
- **SDN Integration**: Ryu controller for advanced network features
- **Testing Suite**: Comprehensive connectivity and load balancer testing

## Quick Start

### Prerequisites

- Python 3.x
- Mininet
- Ryu SDN Controller
- Big Buck Bunny DASH content in `/home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/bbb_30fps`

### Installation & Running

1. **Clone and setup:**
   ```bash
   git clone <repository-url>
   cd Mininet-Ryu-SE3506
   ```

2. **Run the demo:**
   ```bash
   # Basic demo with 3 servers
   ./run_demo.sh
   
   # Custom configuration
   ./run_demo.sh --servers 5 --debug
   ```

3. **Access the dashboard:**
   - From host machine: `http://<VM_IP>:8000/`
   - From Mininet CLI: `h1 curl http://10.0.0.100:8000/`

## Testing and Verification

### In Mininet CLI

```bash
# Test load balancer distribution
mininet> h1 python3 ./test_load_balancer.py

# Basic connectivity check  
mininet> h1 python3 ./test_connectivity.py

# Server health check
mininet> h1 sh ./check_servers.sh

# Manual load balancer test
mininet> h1 for i in $(seq 1 6); do wget -qO - http://10.0.0.100:8000/?req=$i | grep "Server"; done
```

### Available Interfaces

- **Main Dashboard**: `http://10.0.0.100:8000/`
- **Simple Player**: `http://10.0.0.100:8000/simple_player.html`
- **Enhanced Player**: `http://10.0.0.100:8000/enhanced_player.html`
- **Network Stats**: `http://10.0.0.100:8000/network_stats.html`
- **Direct Servers**: `http://10.0.0.101:8000/` (server1), etc.

## Configuration Options

### Command Line Arguments

```bash
./run_demo.sh [OPTIONS]
  --debug          Enable debug logging
  --servers COUNT  Number of active servers (1-5, default: 3)
```

### Python Script Arguments

```bash
sudo python3 ./network_topology.py [OPTIONS]
  --debug          Enable debug logging  
  --servers COUNT  Number of streaming servers
```

## Project Structure

```
Mininet-Ryu-SE3506/
├── network_topology.py       # Main network topology (consolidated)
├── ryu_controller.py         # SDN controller implementation
├── run_demo.sh              # Demo launcher script
├── dashboard/               # Web interface files
│   ├── index.html          # Main dashboard
│   ├── simple_player.html  # Basic DASH player
│   ├── enhanced_player.html # Advanced player
│   ├── network_stats.html  # Network monitoring
│   └── dash.all.debug.js   # DASH.js library
├── test_load_balancer.py    # Load balancer testing
├── test_connectivity.py     # Network connectivity tests
├── check_servers.sh         # Server health check
├── fix_servers_direct.sh    # Server repair script
├── outputs/                 # Log files directory
└── README.md               # This documentation
```

## Load Balancing Details

The Python-based load balancer provides:

- **Round-robin distribution** across active servers
- **Static file serving** for dashboard and player files  
- **Request proxying** to backend servers
- **Health monitoring** and error handling
- **Debug logging** for troubleshooting

### Load Balancer Features

- Serves static dashboard files directly
- Proxies video content requests to backend servers
- Maintains request distribution statistics
- Handles server failures gracefully
- Provides detailed access logging

## Troubleshooting

### Common Issues

1. **Servers not responding**: Run `h1 sh ./fix_servers_direct.sh`
2. **Load balancer not working**: Check `/tmp/loadbalancer_debug.log`
3. **Video content missing**: Verify `/home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/bbb_30fps` exists
4. **Controller connection issues**: Check `outputs/ryu_controller.log`

### Debug Commands

```bash
# Check load balancer logs
mininet> lb cat /tmp/loadbalancer_debug.log

# Verify server processes
mininet> server1 ps aux | grep http.server

# Test direct server access
mininet> h1 wget -qO - http://10.0.0.101:8000/
```

## Development Notes

- Network uses 10.0.0.0/24 subnet for all hosts
- Load balancer runs on port 8000 with NAT forwarding
- Each server serves identical content from unique document roots
- Dashboard files are automatically created if missing
- All components support graceful startup and shutdown

## License

This project is open source and available under the MIT License.    