# DASH Video Streaming in SDN Environment

This project demonstrates Dynamic Adaptive Streaming over HTTP (DASH) in a Software-Defined Network (SDN) environment using Mininet and Ryu controller. The implementation shows how video streaming can adapt to different network conditions in an SDN-controlled network, featuring a software-based load balancer.

## Architecture Overview

The project builds a hierarchical network topology with:

- 3 client hosts (h1, h2, h3)
- A Python-based load balancer (lb) for distributing client requests.
- Multiple video streaming servers (configurable, default: 3: server1, server2, server3).
- 4 OpenFlow switches (s1, s2, s3, s4) in a hierarchical topology.
- 1 Ryu controller (optional, for SDN-specific features like QoS, not fully covered by basic LB setup).
- NAT for external access.

## Topology

![Topology](assets/FlowMeMaybe.jpg)

## Features

- **Dynamic Adaptive Streaming**: Automatically adjusts video quality based on network conditions.
- **Load Balancing**: A Python-based load balancer distributes client requests across multiple streaming servers using a round-robin algorithm.
- **Scalability**: Supports concurrent users through distributed server architecture.
- **DASH Players**:
  - Simple Player: Basic DASH player.
  - Enhanced Player: Advanced player with real-time metrics.
- **Network Statistics**: Interface for monitoring network performance.
- **Network Testing**: Scripts to verify server connectivity and load balancer distribution.

## Prerequisites

- Python 3
- Mininet
- Ryu SDN Controller (if using `ryu_controller.py` for advanced SDN features)
- Sample DASH video content (Big Buck Bunny)

## Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/uslanozan/Mininet-Ryu-SE3506.git # Or your repo
   cd Mininet-Ryu-SE3506
   ```

2. Ensure the Big Buck Bunny DASH dataset exists at `/home/mininet/flowMeMaybe/bbb_30fps`. This path is symlinked by the servers.

3. Make sure the `dash.all.debug.js` file is available in the project directory.

## Usage

### Running the Demo

Run the main demo script:

```bash
./run_demo.sh
```
This script initializes the Ryu controller (if `ryu_controller.py` is used) and starts the Mininet network topology defined in `network_topology.py`.

The `network_topology.py` script sets up the client hosts, switches, streaming servers, and the Python-based load balancer. Each streaming server will serve a unique `index.html` page identifying itself.

### Accessing the DASH Players

Once Mininet is running, you can access services. If NAT is configured and you're accessing from the host machine where Mininet VM is running:
- Open a web browser on your host machine and navigate to `http://<VM_IP>:8000/` (where `<VM_IP>` is the IP of your Mininet VM, and port 8000 is forwarded by NAT to the load balancer).
- Player links:
    - `http://<VM_IP>:8000/simple_player.html`
    - `http://<VM_IP>:8000/enhanced_player.html`
    - `http://<VM_IP>:8000/network_stats.html`

From within Mininet (e.g., from host `h1`):
- Load Balancer: `http://10.0.0.100:8000/`
- Direct Server 1: `http://10.0.0.101:8000/` (similarly for server2, server3)

### Testing Connectivity and Load Balancing

In the Mininet CLI (`mininet>`), you can use the provided scripts:

1.  **Initial Check (after `./run_demo.sh` starts Mininet):**
    The `network_topology.py` script performs initial connectivity and HTTP tests. Check its output.

2.  **Verify Server Setup and Load Balancer Distribution:**
    ```bash
    mininet> h1 python3 ./test_load_balancer.py
    ```
    This script first checks if individual servers are responding correctly and then tests the load balancer's round-robin distribution.

3.  **Manual Fix (if needed):**
    If servers or the load balancer are misbehaving, you can try to fix them from `h1`:
    ```bash
    mininet> h1 sh ./fix_servers_direct.sh
    ```
    Or, using the Python-based fix script:
    ```bash
    mininet> h1 python3 ./fix_servers.py
    ```
    After running a fix script, re-run `h1 python3 ./test_load_balancer.py` to verify.

4.  **Manual `wget` / `curl` tests from `h1`:**
    ```bash
    mininet> h1 wget -qO - http://10.0.0.100:8000/
    mininet> h1 curl http://10.0.0.101:8000/
    ```
    To see load balancing in action over multiple requests:
    ```bash
    mininet> h1 for i in $(seq 1 6); do wget -qO - http://10.0.0.100:8000/?req=$i | grep "You are connected to Server"; sleep 0.5; done
    ```

## Network Topology

The network topology consists of a core switch (`s1`) connected to three edge switches:
- `s2`: Connects client hosts (`h1`, `h2`, `h3`).
- `s3`: Connects streaming servers (`server1`, `server2`, `server3`).
- `s4`: Connects the load balancer host (`lb`).
A NAT host is also connected to `s1` for external access.

```
    Internet
       |
       | (NAT)
       |
    +------+
    |  s1  |  (Core Switch)
    +------+
    /  |   \
   /   |    \
  /    |     \
s2     s4     s3  (Edge Switches)
 |     |      |
 |     |      |-------+-------+
clients LB   server1 server2 server3
```

## Load Balancing

The system uses a Python-based load balancer to implement load balancing between multiple streaming servers. The load balancer distributes incoming client connections using a round-robin algorithm to ensure even distribution of load across all servers.

Benefits:
- Higher throughput for multiple concurrent users
- Improved fault tolerance
- Better resource utilization

## Project Structure

```
Mininet-Ryu-SE3506/
├── bbb_30fps/             # Video dataset directory
├── dash.all.debug.js      # DASH.js player library
├── enhanced_player.html   # Advanced DASH player interface
├── index.html             # Main landing page
├── network_output.log     # Network operation logs
├── network_stats.html     # Network statistics interface
├── network_topology.py    # Mininet network topology definition
├── README.md              # Project documentation
├── run_demo.sh            # Demo launcher script
├── ryu_controller.py      # Ryu SDN controller implementation
├── simple_player.html     # Basic DASH player interface
└── test_connectivity.py   # Basic network connectivity testing script
```

## Development Notes

- The network is configured without bandwidth or delay restrictions
- The load balancer distributes client requests across multiple servers for better scalability
- The number of streaming servers can be configured at runtime
- Each server hosts identical content to ensure consistent user experience

## License

This project is open source and available under the MIT License.