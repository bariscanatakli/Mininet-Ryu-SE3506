#!/usr/bin/env python3
# filepath: /home/mininet/flowMeMaybe/dash_network_project/network_topology.py

from mininet.net import Mininet
from mininet.node import RemoteController
from mininet.cli import CLI
from mininet.log import setLogLevel, info
from mininet.link import TCLink
from mininet.nodelib import NAT
import time
import os
import sys
import traceback
from mininet.util import dumpNodeConnections

class VideoStreamingNetwork:
    """Advanced network topology for video streaming applications"""
    
    def __init__(self, controller_ip='127.0.0.1', controller_port=6653, nat_enabled=True):
        self.controller_ip = controller_ip
        self.controller_port = controller_port
        self.nat_enabled = nat_enabled
        self.net = None
        self.server = None
        self.nat = None
    
    def build(self):
        """Create network topology"""
        try:
            # Create network with QoS support and remote controller
            self.net = Mininet(controller=RemoteController, link=TCLink, waitConnected=True)
            
            # Add controller
            info('*** Adding controller\n')
            self.net.addController('c0', ip=self.controller_ip, port=self.controller_port)
            
            # Add hosts
            info('*** Adding hosts\n')
            # Client hosts with different bandwidth characteristics
            h1 = self.net.addHost('h1', ip='10.0.0.1/24')
            h2 = self.net.addHost('h2', ip='10.0.0.2/24')
            h3 = self.net.addHost('h3', ip='10.0.0.3/24')
            
            # Video streaming server
            self.server = self.net.addHost('server', ip='10.0.0.100/24')
            
            # Add switches
            info('*** Adding switches\n')
            # Core switch
            s1 = self.net.addSwitch('s1')
            
            # Edge switches (one for clients, one for server)
            s2 = self.net.addSwitch('s2')  # Client switch
            s3 = self.net.addSwitch('s3')  # Server switch
            
            # Add NAT for external access if enabled
            if self.nat_enabled:
                info('*** Adding NAT for external access\n')
                self.nat = self.net.addHost('nat', cls=NAT, ip='10.0.0.254/24', inNamespace=False)
            
            # Create links with appropriate QoS parameters
            info('*** Creating links\n')
            # Connect clients to their edge switch with different QoS parameters
            self.net.addLink(h1, s2, bw=10, delay='5ms')   # 10 Mbps, 5ms delay
            self.net.addLink(h2, s2, bw=5, delay='10ms')   # 5 Mbps, 10ms delay
            self.net.addLink(h3, s2, bw=2, delay='20ms')   # 2 Mbps, 20ms delay
            
            # Connect server to its edge switch
            self.net.addLink(self.server, s3, bw=50, delay='2ms')  # 50 Mbps, 2ms delay
            
            # Connect edge switches to core
            self.net.addLink(s2, s1, bw=20, delay='2ms')  # 20 Mbps, 2ms delay
            self.net.addLink(s3, s1, bw=20, delay='2ms')  # 20 Mbps, 2ms delay
            
            # Connect NAT to core switch if enabled
            if self.nat_enabled:
                self.net.addLink(self.nat, s1)
        except Exception as e:
            info(f'*** Error building network: {str(e)}\n')
            traceback.print_exc()
            sys.exit(1)
    
    def configure(self):
        """Configure network components after startup"""
        try:
            # Set default routes for all hosts
            info('*** Setting default routes\n')
            for host in self.net.hosts:
                if host.name != 'nat':
                    host.cmd('ip route add default via 10.0.0.254')
            
            if self.nat_enabled and self.nat:
                info('*** Configuring NAT\n')
                # Forward external port 8000 to server:8000
                self.nat.cmd('iptables -t nat -F')  # Clear any existing rules
                self.nat.cmd('iptables -t nat -A PREROUTING -p tcp --dport 8000 -j DNAT --to-destination 10.0.0.100:8000')
                self.nat.cmd('iptables -t nat -A POSTROUTING -s 10.0.0.0/8 -j MASQUERADE')
                # Enable IP forwarding
                self.nat.cmd('echo 1 > /proc/sys/net/ipv4/ip_forward')
            
            # Create symbolic link to the bbb_30fps folder in the web server directory
            info('*** Setting up video files for streaming\n')
            self.server.cmd('mkdir -p /home/mininet/flowMeMaybe/dash_network_project')
            self.server.cmd('ln -sf /home/mininet/flowMeMaybe/bbb_30fps /home/mininet/flowMeMaybe/dash_network_project/bbb_30fps')
            
            # Start HTTP server on the server host
            info('*** Starting HTTP server on server\n')
            self.server.cmd('cd /home/mininet/flowMeMaybe/dash_network_project && python3 -m http.server 8000 &')
            time.sleep(2)  # Give server time to start
        except Exception as e:
            info(f'*** Error configuring network: {str(e)}\n')
            traceback.print_exc()
    
    def start(self):
        """Start the network"""
        try:
            if not self.net:
                info('*** Network not built yet, building now\n')
                self.build()
                
            info('*** Starting network\n')
            self.net.start()
            
            # Configure after network start
            self.configure()
            
            # Display network info
            info('*** Network details:\n')
            dumpNodeConnections(self.net.hosts)
            
            # Test basic connectivity
            info('\n*** Testing connectivity\n')
            self.net.pingAll(timeout='2')  # Shorter timeout for ping
            
            # Test HTTP connectivity
            self._test_http()
            
            return self.net
        except Exception as e:
            info(f'*** Error starting network: {str(e)}\n')
            traceback.print_exc()
            if self.net:
                self.net.stop()
            sys.exit(1)
    
    def _test_http(self):
        """Test HTTP connectivity to the streaming server"""
        try:
            info('\n*** Testing HTTP connection to video server\n')
            h1 = self.net.get('h1')
            
            # Test basic connection
            info('*** Testing basic HTTP connection\n')
            result = h1.cmd('wget -O - http://10.0.0.100:8000/ --timeout=5 | head -n 10')
            info(f'*** Result: {result}\n')
            
            # Test MPD file access
            info('*** Testing MPD manifest access\n')
            result = h1.cmd('wget -O - http://10.0.0.100:8000/bbb_30fps/bbb_30fps.mpd --timeout=5 | head -n 10')
            if 'MPD' in result:
                info('*** MPD file accessible\n')
            else:
                info(f'*** MPD file access failed: {result}\n')
        except Exception as e:
            info(f'*** Error testing HTTP: {str(e)}\n')
            traceback.print_exc()
    
    def cli(self):
        """Start the Mininet CLI"""
        if self.net:
            info('\n*** Running CLI\n')
            try:
                CLI(self.net)
            except Exception as e:
                info(f'*** Error in CLI: {str(e)}\n')
                traceback.print_exc()
    
    def stop(self):
        """Stop the network"""
        if self.net:
            info('\n*** Stopping network\n')
            self.net.stop()

if __name__ == '__main__':
    # Set log level
    setLogLevel('info')
    
    # Create and start network
    network = VideoStreamingNetwork()
    
    try:
        net = network.start()
        # Important: The CLI must be called here
        network.cli()
    except KeyboardInterrupt:
        info("\n*** Interrupted by user\n")
    except Exception as e:
        info(f"\n*** Error: {str(e)}\n")
        traceback.print_exc()
    finally:
        # Clean up
        network.stop()