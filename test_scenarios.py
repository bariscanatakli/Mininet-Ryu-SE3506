#!/usr/bin/env python3

import argparse
import os
import time
import subprocess
from mininet.net import Mininet
from mininet.node import RemoteController, OVSSwitch
from mininet.cli import CLI
from mininet.log import setLogLevel, info
from mininet.link import TCLink
from mininet.util import dumpNodeConnections

"""
Test script to evaluate DASH streaming performance under different network conditions
"""

def run_scenario(scenario_name, client_loss=None, client_bw=None, client_burst=None):
    """Run a test scenario with specified network conditions"""
    info(f'\n*** Starting scenario: {scenario_name}\n')
    
    net = Mininet(controller=RemoteController, switch=OVSSwitch, link=TCLink)
    
    # Add controller
    c0 = net.addController('c0', ip='127.0.0.1', port=6653)
    
    # Add switches
    s1 = net.addSwitch('s1')
    s2 = net.addSwitch('s2')
    s3 = net.addSwitch('s3')
    
    # Add hosts
    h1 = net.addHost('h1', ip='10.0.0.1/24')
    server = net.addHost('server', ip='10.0.0.100/24')
    
    # Add links - no bandwidth/delay constraints initially
    net.addLink(h1, s2)
    net.addLink(server, s3)
    net.addLink(s1, s2)
    net.addLink(s1, s3)
    
    # Start network
    net.start()
    
    try:
        # Apply network constraints using tc if specified
        if client_loss or client_bw:
            info(f'*** Applying network constraints: loss={client_loss}, bandwidth={client_bw}mbps\n')
            h1_if = h1.defaultIntf()
            
            # Reset any existing tc rules
            h1.cmd(f'tc qdisc del dev {h1_if} root')
            
            # Apply network constraints
            if client_bw:
                if client_burst:
                    h1.cmd(f'tc qdisc add dev {h1_if} root tbf rate {client_bw}mbit burst {client_burst} latency 1ms')
                else:
                    h1.cmd(f'tc qdisc add dev {h1_if} root tbf rate {client_bw}mbit burst 256kb latency 1ms')
            
            if client_loss:
                h1.cmd(f'tc qdisc add dev {h1_if} root netem loss {client_loss}%')
            
            # Verify tc settings
            info(f'*** Current tc settings on {h1_if}:\n')
            tc_output = h1.cmd(f'tc qdisc show dev {h1_if}')
            info(tc_output + '\n')
        
        # Start HTTP server on the server
        server.cmd('cd /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard && python3 -m http.server 8000 &')
        time.sleep(1)  # Give server time to start
        
        # Set up a symbolic link to video content if needed
        server.cmd('mkdir -p /home/mininet/flowMeMaybe/dash_network_project')
        server.cmd('ln -sf /home/mininet/flowMeMaybe/bbb_30fps /home/mininet/flowMeMaybe/dash_network_project/bbb_30fps')
        
        # Run test on client
        info('\n*** Running test on client...\n')
        
        # Test HTTP accessibility
        wget_output = h1.cmd('wget -O - http://10.0.0.100:8000/ --timeout=5 | head -n 5')
        info(f'HTTP server access test:\n{wget_output}\n')
        
        # Test MPD file access
        mpd_output = h1.cmd('wget -O - http://10.0.0.100:8000/bbb_30fps/bbb_30fps.mpd --timeout=5 | head -n 5')
        info(f'MPD file access test:\n{mpd_output}\n')
        
        # Test streaming for 30 seconds
        info('\n*** Running streaming test (30 seconds)...\n')
        
        # Start automatic curl command to simulate streaming
        h1.cmd('curl -s "http://10.0.0.100:8000/bbb_30fps/bbb_30fps.mpd" > /dev/null &')
        
        # Get segments in sequence to simulate playback
        for i in range(1, 6):  # Get first 5 segments
            segment_output = h1.cmd(f'curl -s -w "%{{time_total}}\\n" -o /dev/null "http://10.0.0.100:8000/bbb_30fps/chunk-stream_1-00001.m4s"')
            info(f'Segment {i} downloaded in {segment_output.strip()} seconds\n')
            time.sleep(2)
        
        info('\n*** Test completed. You can now enter CLI commands or press Ctrl+D to end the test.\n')
        CLI(net)
        
    finally:
        # Stop HTTP server
        server.cmd('pkill -f "python3 -m http.server 8000"')
        info('\n*** Stopping network\n')
        net.stop()

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Run DASH streaming test scenarios')
    parser.add_argument('--scenario', type=str, default='normal',
                        choices=['normal', 'packet-loss', 'limited-bandwidth', 'custom'],
                        help='Predefined test scenario')
    parser.add_argument('--loss', type=float, help='Custom packet loss percentage')
    parser.add_argument('--bw', type=int, help='Custom bandwidth in Mbps')
    parser.add_argument('--burst', type=str, default='256kb', help='Custom burst size for bandwidth limiting')
    
    args = parser.parse_args()
    
    # Set log level
    setLogLevel('info')
    
    # Define scenario parameters
    if args.scenario == 'normal':
        run_scenario('Normal Conditions')
    elif args.scenario == 'packet-loss':
        run_scenario('Packet Loss', client_loss=3.0)
    elif args.scenario == 'limited-bandwidth':
        run_scenario('Limited Bandwidth', client_bw=2)
    elif args.scenario == 'custom':
        run_scenario('Custom Conditions', 
                    client_loss=args.loss,
                    client_bw=args.bw,
                    client_burst=args.burst)
