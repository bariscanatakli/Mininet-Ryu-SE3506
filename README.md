# FlowMeMaybe - DASH Video Streaming in SDN Environment

This project demonstrates Dynamic Adaptive Streaming over HTTP (DASH) in a Software-Defined Network (SDN) environment using Mininet and Ryu controller. The implementation features a hierarchical network topology with Python-based load balancing for distributing video streaming requests across multiple servers.

## Network Topology

![Topology](assets/FlowMeMaybe_new.jpg)


## Features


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
   sudo ./setup_ovs.sh 

   # Default 8
   sudo python3 enhanced_network.py --servers 8

   # Look at the controller_scripts for more script
   ryu-manager --observe-links controller_scripts/streaming_controller.py 

   
3. **Access the dashboard:**
   - From host machine: `http://<VM_IP>:8000/`
   - From Mininet CLI: `h1 curl http://10.0.0.100:8000/`



### Available Interfaces

- **Main Dashboard**: `http://10.0.0.100:8000/`
- **Simple Player**: `http://10.0.0.100:8000/simple_player.html`
- **Enhanced Player**: `http://10.0.0.100:8000/enhanced_player.html`
- **Network Stats**: `http://10.0.0.100:8000/network_stats.html`
- **Direct Servers**: `http://10.0.0.101:8000/` (server1), etc.



## Project Structure

```
Mininet-Ryu-SE350/
├── assets/
│   ├── FlowMeMaybe.jpg
│   ├── FlowMeMaybe.png
│   ├── FlowMeMaybe.svg
│   ├── FlowMeMaybe_new.jpg
│   ├── FlowMeMaybe_new.png
│   └── FlowMeMaybe_new.svg
│
├── bbb_30fps/
│   ├── bbb_30fps.mpd
│   ├── bbb_30fps_320x180_400k/
│   ├── bbb_30fps_480x270_600k/
│   ├── bbb_30fps_640x360_800k/
│   └── bbb_30fps_640x360_1000k/
│
├── controller_scripts/
│   ├── streaming_controller.py
│   ├── best_way.py
│   ├── random.py
│   ├── round_robin.py
│   └── weighted_round_robin.py
│
├── dashboard/
│   ├── index.html
│   ├── dashplayer.html
│   ├── enhanced_player.html
│   ├── network_stats.html
│   ├── simple_player.html
│   ├── dash.all.debug.js
│   └── test_load_balancer.py
├── outputs/
│   ├── http_server.log
│   ├── network_output.log
│   ├── random_lb.log
│   └── ryu_controller.log
│
├── report/
│   ├── FlowMeMaybe_SE3506.pdf
│   └── FlowMeMaybe_SE3506.tex
│
├── topologies/
│   ├── network_topology.json
│   ├── demo_topology.json
│   ├── mesh_topology.json
│   └── network_topology.png
│
├── utils/
│   ├── exceptions.py
│   ├── __init__.py
│   ├── logger.py
│   └── validators.py
│
├── .gitignore
├── README.md
├── CONTRIBUTING.md    
├── LICENSE
├── requirements.txt
├── enhanced_load_balancer.py
├── enhanced_network.py
├── dashboard_creator.py
├── dashplayer.html
├── favicon.ico
├── instructions.txt
├── setup_ovs.sh
├── test_connectivity.py
└── video_server.py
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


## Development Notes

- Network uses 10.0.0.0/24 subnet for all hosts
- Load balancer runs on port 8000 with NAT forwarding
- Each server serves identical content from unique document roots
- Dashboard files are automatically created if missing
- All components support graceful startup and shutdown

## Future Enhancements

* **Complex Topologies:** Scaling and efficient operation with various complex topologies such as fat-trees or mesh.
* **Machine Learning Integration:** AI-based load balancing algorithms.
* **Edge Computing:** CDN-like edge server deployment.
* **Advanced QoS:** Dynamic bandwidth allocation.
* **Analytics:** Advanced streaming analytics.
* **Scalability:** Kubernetes-based orchestration.
* **Network Function Virtualization (NFV) Integration:**
* **5G Network Slicing:** Integration for video streaming.
* **Blockchain-based Content Distribution:**
* **Edge AI for Real-time Video Processing:**


## Contact

* **Ozan Uslan:** [uslanozan@gmail.com](mailto:uslanozan@gmail.com)
* **Barış Can Ataklı:** [bariscan.atakli@hotmail.com](mailto:bariscan.atakli@hotmail.com)
* **Şeyma Nur Demirkoparan:** [seymanurdmrkprn@gmail.com](mailto:seymanurdmrkprn@gmail.com)


## License

This project is open source and available under the MIT License.    