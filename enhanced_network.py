#!/usr/bin/env python3

from mininet.net import Mininet
from mininet.node import RemoteController
from mininet.cli import CLI
from mininet.log import setLogLevel, info
from mininet.link import TCLink
from mininet.nodelib import NAT
from mininet.util import dumpNodeConnections
from dashboard_creator import DashboardCreator
from matplotlib import pyplot as plt
from matplotlib.lines import Line2D 
import networkx as nx
import time
import os
import sys
import traceback
import argparse
import subprocess
import json

class EnhancedStreamingNetwork:
    """Dynamic network topology builder based on JSON configuration"""

    def __init__(self, topology_file='network_topology.json', controller_ip='127.0.0.1', controller_port=6653, nat_enabled=True):
        self.controller_ip = controller_ip
        self.controller_port = controller_port
        self.nat_enabled = nat_enabled
        self.net = None
        self.servers = []
        self.load_balancer = None
        self.nat = None
        self.project_root = '/home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506'
        
        # Load topology from JSON file
        self.topology_file = os.path.join(self.project_root+'/topologies', topology_file)
        self.topology = self._load_topology(self.topology_file)
        
        # Initialize dashboard creator
        self.dashboard_creator = DashboardCreator(self.project_root)

        # Check if controller port is open before proceeding
        self._check_controller_connection(controller_ip, controller_port)

        # Draw topology
        print("OE")
        self.visualTopology(self.topology_file)
        print("OE2")

    def _load_topology(self, topology_file):
        """Load topology configuration from JSON file"""
        try:
            info(f'*** Loading topology from {topology_file}\n')
            with open(topology_file, 'r') as f:
                topology = json.load(f)
            
            # Override controller settings if provided in arguments
            if self.controller_ip != '127.0.0.1' or self.controller_port != 6653:
                topology['controller']['ip'] = self.controller_ip
                topology['controller']['port'] = self.controller_port
                
            info(f'*** Topology loaded: {len(topology["switches"])} switches, {len(topology["servers"])} servers\n')
            return topology
        except Exception as e:
            info(f'*** Error loading topology: {str(e)}\n')
            sys.exit(1)
    
    def _check_controller_connection(self, ip, port):
        """Check if we can connect to the controller"""
        import socket
        try:
            info(f'*** Testing connection to controller at {ip}:{port}...\n')
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(3)
            s.connect((ip, port))
            s.close()
            info('*** Controller connection verified\n')
        except Exception as e:
            info(f'*** WARNING: Cannot connect to controller at {ip}:{port}: {str(e)}\n')
            info('*** Make sure the Ryu controller is running before starting the network\n')
            info('*** You can start it with: ryu-manager --observe-links streaming_controller.py\n')
            # Don't exit here, just warn the user

    @staticmethod
    def cleanup():
        """Clean up any existing Mininet resources and interfaces"""
        info('*** Cleaning up any previous Mininet instances and interfaces\n')
        
        # Stop any running Mininet instances
        os.system('sudo mn -c > /dev/null 2>&1')
        
        # Find and delete any lingering veth interfaces
        info('*** Cleaning up old veth interfaces\n')
        try:
            # Get list of interfaces that start with 's' or 'h' (switch/host interfaces from Mininet)
            cmd = "ip link show | grep -o '[s,h][0-9]-eth[0-9]\\+\\|core[0-9]-eth[0-9]\\+\\|agg[0-9]-eth[0-9]\\+\\|acc[0-9]-eth[0-9]\\+' | cut -d' ' -f2"
            interfaces = subprocess.check_output(cmd, shell=True, stderr=subprocess.STDOUT)
            interfaces = interfaces.decode('utf-8').strip().split('\n')
            
            # Remove each interface
            for intf in interfaces:
                if intf:  # Skip empty strings
                    os.system(f'ip link delete {intf} 2>/dev/null')
            
            # Additional cleanup for OVS
            os.system('sudo pkill -f "ovs-testcontroller" > /dev/null 2>&1')
            os.system('sudo killall ovsdb-server > /dev/null 2>&1')
            os.system('sudo killall ovs-vswitchd > /dev/null 2>&1')
        except subprocess.CalledProcessError:
            info('*** No lingering interfaces found\n')
        except Exception as e:
            info(f'*** Warning: Error during interface cleanup: {str(e)}\n')
        
        # Give system time to remove interfaces
        time.sleep(1)
    
    def build(self):
        """Build network topology based on JSON configuration"""
        try:
            info('*** Building network topology from JSON configuration\n')
            
            # First verify OVS is running
            if os.system('sudo ovs-vsctl show > /dev/null 2>&1') != 0:
                info('*** Restarting Open vSwitch service\n')
                if os.system('sudo service openvswitch-switch restart > /dev/null 2>&1') != 0:
                    info('*** Error: Failed to restart Open vSwitch service\n')
                    info('*** Try running: sudo /etc/init.d/openvswitch-switch restart\n')
                    sys.exit(1)
                time.sleep(2)
            
            # Create the network with the configured controller
            self.net = Mininet(controller=RemoteController, link=TCLink, waitConnected=True)
            
            # Add controller
            controller_config = self.topology['controller']
            info(f'*** Adding controller: {controller_config["name"]} at {controller_config["ip"]}:{controller_config["port"]}\n')
            self.net.addController(controller_config["name"], ip=controller_config["ip"], port=controller_config["port"])
            
            # Add switches
            switches = {}
            info('*** Adding switches\n')
            for switch_name in self.topology['switches']:
                info(f'    Adding switch {switch_name}\n')
                switches[switch_name] = self.net.addSwitch(switch_name)
            
            # Add servers
            info('*** Adding servers\n')
            servers = {}
            for server in self.topology['servers']:
                info(f'    Adding server {server["name"]} with IP {server["ip"]}\n')
                servers[server["name"]] = self.net.addHost(
                    server["name"], 
                    ip=server["ip"],
                    mac=server["mac"]
                )
                self.servers.append(servers[server["name"]])
            
            # Add load balancer
            lb_config = self.topology['load_balancer']
            info(f'*** Adding load balancer {lb_config["name"]} with IP {lb_config["ip"]}\n')
            self.load_balancer = self.net.addHost(lb_config["name"], ip=lb_config["ip"])
            
            # Add NAT if enabled
            if self.nat_enabled and 'nat' in self.topology:
                nat_config = self.topology['nat']
                info(f'*** Adding NAT {nat_config["name"]} with IP {nat_config["ip"]}\n')
                self.nat = self.net.addNAT(nat_config["name"], ip=nat_config["ip"])
            
            # Add links from JSON configuration
            info('*** Adding links\n')
            for link in self.topology['links']:
                src, dst = link
                src_node = None
                dst_node = None
                
                # Determine source node
                if src in switches:
                    src_node = switches[src]
                elif src in servers:
                    src_node = servers[src]
                elif src == lb_config["name"]:
                    src_node = self.load_balancer
                elif self.nat_enabled and src == self.topology['nat']["name"]:
                    src_node = self.nat
                
                # Determine destination node
                if dst in switches:
                    dst_node = switches[dst]
                elif dst in servers:
                    dst_node = servers[dst]
                elif dst == lb_config["name"]:
                    dst_node = self.load_balancer
                elif self.nat_enabled and dst == self.topology['nat']["name"]:
                    dst_node = self.nat
                
                # Add link if both nodes exist
                if src_node and dst_node:
                    info(f'    Adding link: {src} <-> {dst}\n')
                    self._add_link_with_retry(src_node, dst_node, f"{src} <-> {dst}")
                else:
                    info(f'*** Warning: Cannot add link between {src} and {dst}, one or both nodes not found\n')
            
            info('*** Network topology built successfully from JSON configuration\n')
                
        except Exception as e:
            info(f'*** Error building network: {str(e)}\n')
            traceback.print_exc()
            sys.exit(1)
    
    def _add_link_with_retry(self, node1, node2, description, max_retries=3):
        """Add a link with retry mechanism"""
        for attempt in range(1, max_retries + 1):
            try:
                self.net.addLink(node1, node2)
                if attempt > 1:
                    info(f'*** Successfully added link {description} on attempt {attempt}\n')
                break
            except Exception as e:
                if attempt == max_retries:
                    raise Exception(f"Failed to add link {description} after {max_retries} attempts: {str(e)}")
                info(f'*** Attempt {attempt} to add link {description} failed, retrying...\n')
                time.sleep(1)  # Short delay before retry
    
    def configure(self):
        """Configure network components from JSON configuration"""
        try:
            # Default route settings for servers
            info('*** Setting default routes for servers\n')
            nat_ip = self.topology.get('nat', {}).get('ip', '10.0.0.254/24').split('/')[0]
            
            for server in self.servers:
                server.cmd(f'route add default gw {nat_ip}')
            
            if self.load_balancer:
                self.load_balancer.cmd(f'route add default gw {nat_ip}')
            
            # NAT configuration
            if self.nat_enabled and self.nat:
                info('*** Configuring NAT\n')
                self.nat.cmd('echo 1 > /proc/sys/net/ipv4/ip_forward')
                self.nat.cmd('iptables -t nat -F')
                self.nat.cmd('iptables -t nat -A PREROUTING -p tcp --dport 8000 -j DNAT --to-destination 10.0.0.100:8000')
                self.nat.cmd('iptables -t nat -A POSTROUTING -s 10.0.0.0/8 -j MASQUERADE')
            
            # Start servers
            info('*** Starting streaming servers\n')
            for i, server in enumerate(self.servers):
                self._setup_server(server, i + 1)
            
            # Start load balancer
            info('*** Starting enhanced load balancer\n')
            self._setup_load_balancer()
            
            info('*** All services configured successfully\n')
            
        except Exception as e:
            info(f'*** Error configuring network: {str(e)}\n')
            traceback.print_exc()

    def _setup_server(self, server, server_num):
        """Backend server configuration and startup"""
        server_name = server.name
        server_ip = server.IP()
        server_doc_root = f'/tmp/server_www/s{server_num}'
        
        # Create directory structure
        server.cmd(f'mkdir -p {server_doc_root}/video')
        server.cmd(f'mkdir -p {server_doc_root}/bbb_30fps')
        
        # Create symbolic links to video content if it exists
        video_source = f'{self.project_root}/bbb_30fps'
        if os.path.exists(video_source):
            server.cmd(f'ln -sf {video_source}/* {server_doc_root}/bbb_30fps/')
            server.cmd(f'ln -sf {video_source}/* {server_doc_root}/video/')

        # Copy server script
        server.cmd(f'cp {self.project_root}/video_server.py /tmp/video_server_{server_num}.py')
        
        # Kill any existing server processes
        server.cmd(f'pkill -f "python3 /tmp/video_server_{server_num}.py" || true')
        
        # Start new server
        server.cmd(f'python3 /tmp/video_server_{server_num}.py {server_num} > /tmp/server_{server_num}_stdout.log 2>&1 &')
        
        # Wait a moment for server to initialize and create content
        time.sleep(2)
        
        # Check if server started and content is available
        pid = server.cmd(f'pgrep -f "python3 /tmp/video_server_{server_num}.py"')
        if pid.strip():
            info(f'*** Server {server_name} ({server_ip}) started successfully (PID: {pid.strip()})\n')
            
            # Verify video content was created
            mpd_check = server.cmd(f'ls -la {server_doc_root}/bbb_30fps/bbb_30fps.mpd 2>/dev/null || echo "NOT_FOUND"')
            mp4_check = server.cmd(f'ls -la {server_doc_root}/bbb_30fps/bbb_30fps.mp4 2>/dev/null || echo "NOT_FOUND"')
            
            if 'NOT_FOUND' not in mpd_check:
                info(f'*** Server {server_name}: DASH manifest created\n')
            if 'NOT_FOUND' not in mp4_check:
                info(f'*** Server {server_name}: MP4 video created\n')
        else:
            info(f'*** WARNING: Server {server_name} ({server_ip}) may not have started properly\n')

    def _setup_load_balancer(self):
        """Load balancer configuration and startup"""
        try:
            # Create test files using the module
            test_dir = self.dashboard_creator.create_all_dashboard_files()
            info(f'*** Test files created at: {test_dir}\n')
            
            # Copy test files to load balancer
            lb_static_root = '/tmp/lb_static_www'
            self.load_balancer.cmd(f'mkdir -p {lb_static_root}')
            
            # Copy dashboard files
            dashboard_files = self.dashboard_creator.get_dashboard_files()
            for f_name in dashboard_files:
                src_path = os.path.join(test_dir, f_name)
                if os.path.exists(src_path):
                    self.load_balancer.cmd(f'cp {src_path} {lb_static_root}/{f_name}')
                    info(f'*** Copied test file: {f_name}\n')
                else:
                    info(f'*** WARNING: Test file not found: {src_path}\n')
            
            # Copy and start load balancer script
            lb_script_path = os.path.join(self.project_root, 'enhanced_load_balancer.py')
            self.load_balancer.cmd(f'cp {lb_script_path} /tmp/enhanced_load_balancer.py')
            
            # Kill any existing load balancer process
            self.load_balancer.cmd('pkill -f "python3 /tmp/enhanced_load_balancer.py" || true')
            
            # Update load balancer configuration with server information from JSON
            servers_config = []
            for idx, server in enumerate(self.topology['servers']):
                # Extract server IP without subnet mask
                server_ip = server['ip'].split('/')[0]
                # Assign weights: first 4 servers get higher weights
                weight = 4 if idx == 0 else 3 if idx < 4 else 2 if idx < 7 else 1
                servers_config.append({
                    'address': server_ip,
                    'port': 8000,
                    'weight': weight
                })
            
            # Write server configuration to JSON file
            config_data = {"servers": servers_config}
            config_json = json.dumps(config_data, indent=2)
            self.load_balancer.cmd(f'echo \'{config_json}\' > /tmp/lb_config.json')
            
            info(f'*** Load balancer configured with {len(servers_config)} servers\n')
            for i, server in enumerate(servers_config):
                info(f'***   Server {i+1}: {server["address"]}:{server["port"]} (weight: {server["weight"]})\n')
            
            # Start load balancer with config file
            self.load_balancer.cmd('python3 /tmp/enhanced_load_balancer.py -c /tmp/lb_config.json > /tmp/lb_stdout.log 2>&1 &')
            
            # Wait a moment for load balancer to start
            time.sleep(2)
            
            # Check if load balancer started
            pid = self.load_balancer.cmd('pgrep -f "python3 /tmp/enhanced_load_balancer.py"')
            if pid.strip():
                info(f'*** Load balancer started successfully (PID: {pid.strip()})\n')
            else:
                info(f'*** WARNING: Load balancer may not have started properly\n')
            
        except Exception as e:
            info(f'*** Error setting up load balancer: {str(e)}\n')
            traceback.print_exc()
            if self.net:
                info('*** Stopping network due to error\n')
                self.net.stop()
    
    def cli(self):
        """Start the Mininet CLI"""
        if self.net:
            info('\n*** Running CLI\n')
            info('*** Load Balancer: http://10.0.0.100:8000/\n')
            info('*** Test commands:\n')
            info('***   lb curl -I http://localhost:8000/\n')
            info('***   lb python3 /tmp/lb_static_www/test_load_balancer.py\n')
            info('***   server1 curl -I http://10.0.0.100:8000/\n')
            info('***   pingall\n')
            try:
                CLI(self.net)
            except Exception as e:
                info(f'*** Error in CLI: {str(e)}\n')
                traceback.print_exc()

    def run_external_test(self):
        """Run load balancer test from external script"""
        try:
            info('*** Running external load balancer test...\n')
            success = self.dashboard_creator.run_load_balancer_test(num_requests=10)
            
            if success:
                info('*** External test: ✅ PASSED\n')
            else:
                info('*** External test: ❌ FAILED\n')
                
            return success
            
        except Exception as e:
            info(f'*** External test error: {str(e)}\n')
            return False

    def stop(self):
        """Stop the network"""
        if self.net:
            info('\n*** Stopping network\n')
            if self.load_balancer:
                self.load_balancer.cmd('pkill -f "python3 /tmp/enhanced_load_balancer.py" || true')
            
            for i, server in enumerate(self.servers):
                server.cmd(f'pkill -f "python3 /tmp/video_server_{i+1}.py" || true')
                
            self.net.stop()
            info('*** Network stopped\n')
    
    def start(self):
        """Start the network"""
        try:
            # Build the network
            self.build()
            
            # Start the network
            info('*** Starting network\n')
            self.net.start()
            
            # Configure components
            info('*** Configuring network components\n')
            self.configure()
            
            info('*** Network is running\n')
            return self.net
            
        except Exception as e:
            info(f'*** Error starting network: {str(e)}\n')
            traceback.print_exc()
            if self.net:
                self.net.stop()
            return None

    def visualTopology(self, json_file):
        """
        Reads a network topology from a specified JSON file and visualizes it.

        Args:
            json_file (str): Path to the JSON file to be visualized.
        """
        # --- Renk eşlemeleri: Düğüm türlerine göre çizimde renk verilecek ---
        node_colors = {
            "switch": "gold",
            "server": "green",
            "load_balancer": "orange",
            "nat": "red",
            "other": "gray"
        }

        G = nx.Graph()  # Boş bir grafik başlat

        try:
            with open(json_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            print(f"Successfully loaded topology data from '{json_file}'.")

            # --- Switch'leri düğüm olarak ekle ---
            for sw in data.get("switches", []):
                G.add_node(sw, type="switch")

            # --- Sunucuları düğüm olarak ekle (dict formatında geliyor) ---
            for server in data.get("servers", []):
                G.add_node(server["name"], type="server")

            # --- Load balancer varsa ekle ---
            lb = data.get("load_balancer")
            if lb:
                G.add_node(lb["name"], type="load_balancer")

            # --- NAT varsa ekle ---
            nat = data.get("nat")
            if nat:
                G.add_node(nat["name"], type="nat")

            # --- Linkleri ekle: liste içinde [source, target] olarak veriliyor ---
            for link in data.get("links", []):
                if isinstance(link, list) and len(link) == 2:
                    G.add_edge(link[0], link[1])
                else:
                    print(f"Warning: Invalid link format: {link}")

        except FileNotFoundError:
            print(f"Error: File '{json_file}' not found. Please check the file path.")
            return
        except json.JSONDecodeError as e:
            print(f"Error: Invalid or corrupted JSON file. Details: {e}")
            return
        except Exception as e:
            print(f"Error: An unexpected error occurred while reading the JSON file or creating the graph: {e}")
            return

        if not G.nodes:
            print("Warning: No nodes were found in the JSON file or nodes could not be processed correctly.")
            return

        # --- Her düğümün türüne göre rengini belirle ---
        colorX = [
            node_colors.get(data.get("type", "other"), "gray")
            for _, data in G.nodes(data=True)
        ]

        # --- Grafiği çiz ---
        plt.figure(figsize=(12, 10))
        plt.title('Airtel Network Topology', loc='center', fontsize=20, fontweight='bold', color='black', fontstyle='italic')

        pos = nx.spring_layout(G, k=0.15, iterations=50)

        nx.draw(G, pos,
                node_color=colorX,
                with_labels=True,
                node_size=2500,
                font_size=9,
                font_weight='bold',
                edge_color='gray',
                width=1.5,
                alpha=0.8,
                font_color='black'
            )

        # --- Açıklama kutusu (legend) ---
        legend_elements = [
            Line2D([0], [0], marker='o', color='w', label='Switch', markerfacecolor=node_colors["switch"], markersize=12),
            Line2D([0], [0], marker='o', color='w', label='Server', markerfacecolor=node_colors["server"], markersize=12),
            Line2D([0], [0], marker='o', color='w', label='Load Balancer', markerfacecolor=node_colors["load_balancer"], markersize=12),
            Line2D([0], [0], marker='o', color='w', label='NAT', markerfacecolor=node_colors["nat"], markersize=12)
        ]

        if "gray" in colorX:
            legend_elements.append(Line2D([0], [0], marker='o', color='w', label='Other/Undefined',
                                        markerfacecolor='gray', markersize=12))

        plt.legend(handles=legend_elements, loc='upper left', bbox_to_anchor=(1, 1),
                title="Node Types", frameon=False)

        file_name = os.path.basename(json_file)
        file_name_without_ext = os.path.splitext(file_name)[0]

        plt.tight_layout(rect=[0, 0, 0.9, 1])
        plt.savefig("topologies/" + file_name_without_ext + ".png")

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Start server-only DASH video streaming network')
    parser.add_argument('--debug', action='store_true', help='Enable debug logging')
    parser.add_argument('--servers', type=int, default=5, help='Number of streaming servers (1-5, default: 5)')
    parser.add_argument('--clean', action='store_true', help='Clean up before starting (default: True)', default=True)
    parser.add_argument('--controller', default='127.0.0.1:6653', help='Controller IP:port (default: 127.0.0.1:6653)')
    parser.add_argument('--topology', default='network_topology.json', help='JSON topology file (default: network_topology.json)')
    args = parser.parse_args()

    if args.debug:
        setLogLevel('debug')
    else:
        setLogLevel('info')

    info('*** Server-Only Video Streaming Network\n')
    
    # Clean up before starting
    if args.clean:
        EnhancedStreamingNetwork.cleanup()
    
    # Parse controller info
    try:
        controller_ip, controller_port = args.controller.split(':')
        controller_port = int(controller_port)
    except:
        controller_ip = '127.0.0.1'
        controller_port = 6653
    
    network = EnhancedStreamingNetwork(
        topology_file=args.topology,
        controller_ip=controller_ip, 
        controller_port=controller_port
    )
    
    try:
        net = network.start()
        if net:  # Only enter CLI if network started successfully
            network.cli()
    except KeyboardInterrupt:
        info("\n*** Interrupted by user\n")
    except Exception as e:
        info(f"\n*** Error: {str(e)}\n")
        traceback.print_exc()
    finally:
        if 'network' in locals():
            network.stop()
        # Run one final cleanup to ensure everything is removed
        EnhancedStreamingNetwork.cleanup()