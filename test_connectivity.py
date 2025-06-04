#!/usr/bin/env python3
# filepath: /home/mininet/flowMeMaybe/dash_network_project/test_connectivity.py

from mininet.net import Mininet
from mininet.node import Controller, OVSSwitch
from mininet.cli import CLI
from mininet.log import setLogLevel

def simpleTest():
    net = Mininet(controller=Controller, switch=OVSSwitch)
    
    # Add controller
    c0 = net.addController('c0')
    
    # Add switches
    s1 = net.addSwitch('s1')
    s2 = net.addSwitch('s2')
    s3 = net.addSwitch('s3')
    
    # Add hosts
    h1 = net.addHost('h1', ip='10.0.0.1/24')
    h2 = net.addHost('h2', ip='10.0.0.2/24')
    h3 = net.addHost('h3', ip='10.0.0.3/24')
    server = net.addHost('server', ip='10.0.0.100/24')
    
    # Add links
    # Connect hosts to switches
    net.addLink(h1, s2)
    net.addLink(h2, s2)
    net.addLink(h3, s2)
    net.addLink(server, s3)
    
    # Connect switches to each other
    net.addLink(s1, s2)
    net.addLink(s1, s3)
    
    # Start network
    net.start()
    
    # Test connectivity
    print("*** Testing connectivity")
    net.pingAll()
    
    # Start CLI
    CLI(net)
    
    # Clean up
    net.stop()

if __name__ == '__main__':
    setLogLevel('info')
    simpleTest()