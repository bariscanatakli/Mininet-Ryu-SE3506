# DASH Video Streaming in SDN Environment

This project demonstrates Dynamic Adaptive Streaming over HTTP (DASH) in a Software-Defined Network (SDN) environment using Mininet and Ryu controller. The implementation shows how video streaming can adapt to different network conditions in an SDN-controlled network.

## Architecture Overview

The project builds a hierarchical network topology with:

- 3 client hosts with different bandwidth characteristics:
  - h1: High bandwidth (10 Mbps, 5ms delay)
  - h2: Medium bandwidth (5 Mbps, 10ms delay)
  - h3: Low bandwidth (2 Mbps, 20ms delay)
- 1 video streaming server (50 Mbps connection)
- 3 OpenFlow switches in a hierarchical topology
- 1 Ryu controller implementing QoS for video traffic
- NAT for external access to the video server

## Features

- **Dynamic Adaptive Streaming**: Automatically adjusts video quality based on network conditions
- **Different DASH Players**:
  - Simple Player: Basic DASH player with minimal features
  - Enhanced Player: Advanced player with real-time metrics and configuration options
- **Network Statistics**: Real-time monitoring of network performance
- **Quality of Service**: Prioritization for video streaming traffic
- **Multiple Client Profiles**: Simulating different bandwidth constraints
- **Network Simulation**: Options to simulate poor, average, and good network conditions

## Prerequisites

- Python 3
- Mininet
- Ryu SDN Controller
- Sample DASH video content (Big Buck Bunny)

## Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/yourusername/dash-network-project.git
   cd dash-network-project
   ```

2. Ensure the Big Buck Bunny DASH dataset exists at `/home/mininet/flowMeMaybe/bbb_30fps`

3. Make sure the `dash.all.debug.js` file is available

## Usage

1. Run the demo script:
   ```bash
   chmod +x run_demo.sh
   ./run_demo.sh
   ```

2. Access the DASH video players:
   - Open a web browser and navigate to:
     - Simple Player: http://localhost:8000/simple_player.html
     - Enhanced Player: http://localhost:8000/enhanced_player.html
     - Network Stats: http://localhost:8000/network_stats.html

3. In the Mininet CLI, you can test connectivity with:
   ```bash
   mininet> pingall
   ```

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
└── test_connectivity.py   # Network connectivity testing script
```

## Development

To extend or modify this project:

1. The Ryu controller (`ryu_controller.py`) handles OpenFlow communication and QoS rules
2. The network topology (`network_topology.py`) defines the Mininet setup
3. Web interfaces are provided through HTML/JS files

## License

This project is open source and available under the MIT License.