#!/bin/bash
# filepath: /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/working_project/lb_nat_bridge.sh

echo "Using LB and NAT as bridges between core switches..."

# Clear flows
sudo ovs-ofctl del-flows core1
sudo ovs-ofctl del-flows core2

# Core1: Route inter-core traffic via LB (port 4)
sudo ovs-ofctl add-flow core1 "in_port=2,dl_dst=00:00:00:00:00:05,actions=output:4"  # server5 via LB
sudo ovs-ofctl add-flow core1 "in_port=2,dl_dst=00:00:00:00:00:06,actions=output:4"  # server6 via LB  
sudo ovs-ofctl add-flow core1 "in_port=2,dl_dst=00:00:00:00:00:07,actions=output:4"  # server7 via LB
sudo ovs-ofctl add-flow core1 "in_port=2,dl_dst=00:00:00:00:00:08,actions=output:4"  # server8 via LB

sudo ovs-ofctl add-flow core1 "in_port=3,dl_dst=00:00:00:00:00:05,actions=output:4"  # server5 via LB
sudo ovs-ofctl add-flow core1 "in_port=3,dl_dst=00:00:00:00:00:06,actions=output:4"  # server6 via LB
sudo ovs-ofctl add-flow core1 "in_port=3,dl_dst=00:00:00:00:00:07,actions=output:4"  # server7 via LB  
sudo ovs-ofctl add-flow core1 "in_port=3,dl_dst=00:00:00:00:00:08,actions=output:4"  # server8 via LB

# Local traffic on core1
sudo ovs-ofctl add-flow core1 "in_port=2,actions=output:3,output:4,output:1,output:5"  # agg1 -> others
sudo ovs-ofctl add-flow core1 "in_port=3,actions=output:2,output:4,output:1,output:5"  # agg2 -> others
sudo ovs-ofctl add-flow core1 "in_port=4,actions=output:2,output:3,output:1,output:5"  # lb -> local
sudo ovs-ofctl add-flow core1 "in_port=1,actions=output:2,output:3,output:4,output:5"  # nat -> all
sudo ovs-ofctl add-flow core1 "in_port=5,actions=output:2,output:3,output:4,output:1"  # nat2 -> all

# Core2: Route inter-core traffic via LB (port 3)  
sudo ovs-ofctl add-flow core2 "in_port=1,dl_dst=00:00:00:00:00:01,actions=output:3"  # server1 via LB
sudo ovs-ofctl add-flow core2 "in_port=1,dl_dst=00:00:00:00:00:02,actions=output:3"  # server2 via LB
sudo ovs-ofctl add-flow core2 "in_port=1,dl_dst=00:00:00:00:00:03,actions=output:3"  # server3 via LB
sudo ovs-ofctl add-flow core2 "in_port=1,dl_dst=00:00:00:00:00:04,actions=output:3"  # server4 via LB

sudo ovs-ofctl add-flow core2 "in_port=2,dl_dst=00:00:00:00:00:01,actions=output:3"  # server1 via LB
sudo ovs-ofctl add-flow core2 "in_port=2,dl_dst=00:00:00:00:00:02,actions=output:3"  # server2 via LB
sudo ovs-ofctl add-flow core2 "in_port=2,dl_dst=00:00:00:00:00:03,actions=output:3"  # server3 via LB
sudo ovs-ofctl add-flow core2 "in_port=2,dl_dst=00:00:00:00:00:04,actions=output:3"  # server4 via LB

# Local traffic on core2
sudo ovs-ofctl add-flow core2 "in_port=1,actions=output:2,output:3,output:4"  # agg3 -> others
sudo ovs-ofctl add-flow core2 "in_port=2,actions=output:1,output:3,output:4"  # agg4 -> others  
sudo ovs-ofctl add-flow core2 "in_port=3,actions=output:1,output:2,output:4"  # lb -> local
sudo ovs-ofctl add-flow core2 "in_port=4,actions=output:1,output:2,output:3"  # nat -> local

echo "LB/NAT bridge flows installed."