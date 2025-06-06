#!/usr/bin/env python3

import os
import sys
import time
from mininet.net import Mininet
from mininet.node import RemoteController
from mininet.cli import CLI
from mininet.log import setLogLevel, info

def run_test():
    # Enable verbose logging
    setLogLevel('info')
    
    # Start the network through our regular topology script
    info("*** Running network topology script\n")
    topology_result = os.system('sudo python3 ./network_topology.py')
    
    if topology_result != 0:
        info("*** Error running network topology\n")
        sys.exit(1)

if __name__ == '__main__':
    run_test()
