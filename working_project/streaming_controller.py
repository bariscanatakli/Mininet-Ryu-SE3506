#!/usr/bin/env python3

from ryu.base import app_manager
from ryu.controller import ofp_event
from ryu.controller.handler import CONFIG_DISPATCHER, MAIN_DISPATCHER
from ryu.controller.handler import set_ev_cls
from ryu.ofproto import ofproto_v1_3
from ryu.lib.packet import packet, ethernet, arp, ipv4, tcp, udp
from ryu.lib import hub
from ryu.topology import event
from ryu.topology.api import get_switch, get_link
import networkx as nx
import time
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
LOG = logging.getLogger('StreamingController')

class StreamingController(app_manager.RyuApp):
    """
    High-performance controller for streaming video network topology
    Optimized for 100+ RPS load balancing scenarios
    """
    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]

    def __init__(self, *args, **kwargs):
        super(StreamingController, self).__init__(*args, **kwargs)
        self.topology_api_app = self
        self.network = nx.DiGraph()
        self.mac_to_port = {}
        self.ip_to_mac = {}
        
        # Performance optimizations
        self.flow_timeout_short = 30  # For load balancer traffic
        self.flow_timeout_long = 300  # For other traffic
        self.priority_high = 20       # High priority flows
        self.priority_normal = 10     # Normal priority flows
        
        self.hosts = {
            # Load balancer (high priority)
            "10.0.0.100": {"mac": "00:00:00:00:00:64", "port": None, "dpid": None, "priority": "high"},
            # Servers (optimized for load balancing)
            "10.0.0.101": {"mac": "00:00:00:00:00:01", "port": None, "dpid": None, "priority": "high"},
            "10.0.0.102": {"mac": "00:00:00:00:00:02", "port": None, "dpid": None, "priority": "high"},
            "10.0.0.103": {"mac": "00:00:00:00:00:03", "port": None, "dpid": None, "priority": "high"},
            "10.0.0.104": {"mac": "00:00:00:00:00:04", "port": None, "dpid": None, "priority": "high"},
            "10.0.0.105": {"mac": "00:00:00:00:00:05", "port": None, "dpid": None, "priority": "high"},
            # NAT
            "10.0.0.254": {"mac": "00:00:00:00:00:fe", "port": None, "dpid": None, "priority": "normal"},
        }
        
        self.datapaths = {}
        self.topo_thread = hub.spawn(self._discover_topology)
        
        # Performance metrics
        self.packet_count = 0
        self.flow_count = 0
        self.start_time = time.time()
        
        self.logger.info("High-Performance Streaming Controller initialized")
        self.logger.info("Optimized for 100+ RPS load balancing")
        self.logger.info("Controller listening on port 6653")

    def _discover_topology(self):
        """
        Periodically discover network topology
        """
        while True:
            try:
                self.get_topology_data()
                hub.sleep(10)  # rediscover every 10 seconds
            except Exception as e:
                self.logger.error("Error discovering topology: %s", str(e))
                hub.sleep(5)

    def get_topology_data(self):
        """
        Get topology information and update network graph
        """
        try:
            # Clear current graph
            self.network.clear()
            
            # Get switches and links
            switch_list = get_switch(self.topology_api_app)
            switches = [switch.dp.id for switch in switch_list]
            self.network.add_nodes_from(switches)
            
            links_list = get_link(self.topology_api_app)
            for link in links_list:
                self.network.add_edge(link.src.dpid, link.dst.dpid)
                # Add port information as edge attributes
                self.network[link.src.dpid][link.dst.dpid]['port'] = link.src.port_no
                self.network.add_edge(link.dst.dpid, link.src.dpid)
                self.network[link.dst.dpid][link.src.dpid]['port'] = link.dst.port_no
            
            self.logger.info("Topology discovered: %s nodes, %s edges", 
                            len(self.network.nodes()), len(self.network.edges()))
                            
            # Log the switches
            self.logger.info("Discovered switches: %s", list(self.network.nodes()))
        except Exception as e:
            self.logger.error("Error getting topology data: %s", str(e))

    def add_flow(self, datapath, priority, match, actions, idle_timeout=0, hard_timeout=0, buffer_id=None):
        """
        Optimized flow entry addition with performance considerations
        """
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser

        inst = [parser.OFPInstructionActions(ofproto.OFPIT_APPLY_ACTIONS, actions)]
        
        # Optimize flow mod for better performance
        if buffer_id:
            mod = parser.OFPFlowMod(datapath=datapath, buffer_id=buffer_id,
                                    priority=priority, match=match, instructions=inst,
                                    idle_timeout=idle_timeout, hard_timeout=hard_timeout)
        else:
            mod = parser.OFPFlowMod(datapath=datapath, priority=priority,
                                    match=match, instructions=inst,
                                    idle_timeout=idle_timeout, hard_timeout=hard_timeout)
        
        datapath.send_msg(mod)
        self.flow_count += 1

    def find_path(self, src_dpid, dst_dpid):
        """
        Find shortest path between two switches
        """
        if src_dpid == dst_dpid:
            return [src_dpid]
        
        try:
            path = nx.shortest_path(self.network, src_dpid, dst_dpid)
            return path
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            self.logger.error("No path found between %s and %s", src_dpid, dst_dpid)
            return None
    
    @set_ev_cls(ofp_event.EventOFPSwitchFeatures, CONFIG_DISPATCHER)
    def switch_features_handler(self, ev):
        """
        Handle switch feature reply to install table-miss flow entry
        """
        datapath = ev.msg.datapath
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        dpid = datapath.id
        
        # Store datapath for future use
        self.datapaths[dpid] = datapath
        
        # Install table-miss flow entry
        match = parser.OFPMatch()
        actions = [parser.OFPActionOutput(ofproto.OFPP_CONTROLLER,
                                          ofproto.OFPCML_NO_BUFFER)]
        self.add_flow(datapath, 0, match, actions)
        self.logger.info("Switch %s connected", dpid)
        
    @set_ev_cls(ofp_event.EventOFPPacketIn, MAIN_DISPATCHER)
    def packet_in_handler(self, ev):
        """
        Optimized packet handling for high-performance load balancing
        """
        msg = ev.msg
        datapath = msg.datapath
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        in_port = msg.match['in_port']
        dpid = datapath.id
        
        # Performance counter
        self.packet_count += 1
        
        # Parse packet
        pkt = packet.Packet(msg.data)
        eth = pkt.get_protocols(ethernet.ethernet)[0]
        
        # Ignore LLDP
        if eth.ethertype == 0x88cc:
            return
        
        dst_mac = eth.dst
        src_mac = eth.src
        
        # Learn MAC to port mapping
        if dpid not in self.mac_to_port:
            self.mac_to_port[dpid] = {}
        self.mac_to_port[dpid][src_mac] = in_port
        
        # Handle ARP packets
        arp_pkt = pkt.get_protocol(arp.arp)
        if arp_pkt:
            self._handle_arp_optimized(datapath, in_port, pkt, eth, arp_pkt)
            return
        
        # Handle IPv4 packets with optimization
        ip_pkt = pkt.get_protocol(ipv4.ipv4)
        if ip_pkt:
            self._handle_ipv4_optimized(msg, datapath, in_port, pkt, eth, ip_pkt)
            return
            
        # For unknown packets, flood them
        self._flood_packet(datapath, msg.buffer_id, in_port, msg.data)
        
    def _handle_arp_optimized(self, datapath, in_port, pkt, eth, arp_pkt):
        """
        Optimized ARP handling for better performance
        """
        src_ip = arp_pkt.src_ip
        src_mac = arp_pkt.src_mac
        dst_ip = arp_pkt.dst_ip
        dpid = datapath.id
        
        # Learn IP to MAC mapping
        self.ip_to_mac[src_ip] = src_mac
        
        # Update host information
        if src_ip in self.hosts:
            self.hosts[src_ip]["mac"] = src_mac
            self.hosts[src_ip]["port"] = in_port
            self.hosts[src_ip]["dpid"] = dpid
            
            # Log important hosts (load balancer, servers)
            if self.hosts[src_ip].get("priority") == "high":
                self.logger.info("Learned high-priority host %s at switch %s port %s", src_ip, dpid, in_port)
        
        if arp_pkt.opcode == arp.ARP_REQUEST:
            # Fast ARP response for known hosts
            if dst_ip in self.ip_to_mac:
                known_mac = self.ip_to_mac[dst_ip]
                self._send_arp_reply(datapath, in_port, eth, arp_pkt, known_mac)
            else:
                # Controlled ARP flooding
                self._flood_arp_request(datapath, in_port, pkt.data)
    
    def _handle_ipv4_optimized(self, msg, datapath, in_port, pkt, eth, ip_pkt):
        """
        Optimized IPv4 handling with priority-based flow installation
        """
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        dpid = datapath.id
        
        src_ip = ip_pkt.src
        dst_ip = ip_pkt.dst
        
        # Learn IP to MAC mapping
        self.ip_to_mac[src_ip] = eth.src
        
        # Install flow if we know the destination
        if eth.dst in self.mac_to_port.get(dpid, {}):
            out_port = self.mac_to_port[dpid][eth.dst]
            
            # Determine priority and timeout based on traffic type
            priority = self.priority_normal
            timeout = self.flow_timeout_long
            
            # High priority for load balancer traffic
            if (src_ip == "10.0.0.100" or dst_ip == "10.0.0.100" or 
                src_ip.startswith("10.0.0.10") or dst_ip.startswith("10.0.0.10")):
                priority = self.priority_high
                timeout = self.flow_timeout_short
            
            # Check for TCP traffic (HTTP/HTTPS)
            tcp_pkt = pkt.get_protocol(tcp.tcp)
            if tcp_pkt:
                # HTTP traffic gets even higher priority
                if tcp_pkt.dst_port == 8000 or tcp_pkt.src_port == 8000:
                    priority = self.priority_high + 5
                    timeout = self.flow_timeout_short
                
                # Install bidirectional flows for TCP connections
                self._install_bidirectional_tcp_flows(datapath, src_ip, dst_ip, 
                                                    tcp_pkt.src_port, tcp_pkt.dst_port,
                                                    in_port, out_port, priority, timeout)
            else:
                # Install unidirectional flow for non-TCP traffic
                match = parser.OFPMatch(
                    eth_type=0x0800,  # IPv4
                    ipv4_src=src_ip,
                    ipv4_dst=dst_ip
                )
                actions = [parser.OFPActionOutput(out_port)]
                self.add_flow(datapath, priority, match, actions, idle_timeout=timeout, buffer_id=msg.buffer_id)
            
            # Send packet out
            self._send_packet_out(datapath, msg.buffer_id, in_port, out_port, msg.data)
            
            # Log high-priority flows
            if priority >= self.priority_high:
                self.logger.debug("High-priority flow: %s -> %s (priority: %d, timeout: %d)", 
                                src_ip, dst_ip, priority, timeout)
        else:
            # Unknown destination - flood
            self._flood_packet(datapath, msg.buffer_id, in_port, msg.data)
    
    def _install_bidirectional_tcp_flows(self, datapath, src_ip, dst_ip, src_port, dst_port,
                                       in_port, out_port, priority, timeout):
        """
        Install bidirectional TCP flows for better performance
        """
        parser = datapath.ofproto_parser
        
        # Forward direction (client to server)
        match_forward = parser.OFPMatch(
            eth_type=0x0800,  # IPv4
            ip_proto=6,       # TCP
            ipv4_src=src_ip,
            ipv4_dst=dst_ip,
            tcp_src=src_port,
            tcp_dst=dst_port
        )
        actions_forward = [parser.OFPActionOutput(out_port)]
        self.add_flow(datapath, priority, match_forward, actions_forward, idle_timeout=timeout)
        
        # Reverse direction (server to client)
        match_reverse = parser.OFPMatch(
            eth_type=0x0800,  # IPv4
            ip_proto=6,       # TCP
            ipv4_src=dst_ip,
            ipv4_dst=src_ip,
            tcp_src=dst_port,
            tcp_dst=src_port
        )
        actions_reverse = [parser.OFPActionOutput(in_port)]
        self.add_flow(datapath, priority, match_reverse, actions_reverse, idle_timeout=timeout)

    @set_ev_cls(event.EventSwitchEnter)
    def switch_enter_handler(self, ev):
        """
        Handle switch enter events with performance optimizations
        """
        dpid = ev.switch.dp.id
        self.logger.info("Switch added: %s", dpid)
        
        # Pre-install some high-priority flows for known traffic patterns
        if dpid in self.datapaths:
            self._install_default_flows(self.datapaths[dpid])
    
    def _install_default_flows(self, datapath):
        """
        Install default high-priority flows for common traffic patterns
        """
        parser = datapath.ofproto_parser
        ofproto = datapath.ofproto
        
        # Install high-priority flow for HTTP traffic to load balancer
        match = parser.OFPMatch(
            eth_type=0x0800,  # IPv4
            ip_proto=6,       # TCP
            ipv4_dst="10.0.0.100",
            tcp_dst=8000
        )
        # This will be handled by packet-in initially, but with higher priority
        actions = [parser.OFPActionOutput(ofproto.OFPP_CONTROLLER, ofproto.OFPCML_NO_BUFFER)]
        self.add_flow(datapath, self.priority_high + 10, match, actions, idle_timeout=5)
        
        self.logger.debug("Installed default high-priority flows for switch %s", datapath.id)

    def get_performance_stats(self):
        """
        Get controller performance statistics
        """
        uptime = time.time() - self.start_time
        pps = self.packet_count / uptime if uptime > 0 else 0
        
        return {
            "uptime_seconds": uptime,
            "total_packets": self.packet_count,
            "packets_per_second": pps,
            "total_flows": self.flow_count,
            "switches_connected": len(self.datapaths),
            "topology_nodes": len(self.network.nodes()),
            "topology_edges": len(self.network.edges())
        }
    
    def _send_arp_reply(self, datapath, in_port, eth, arp_pkt, dst_mac):
        """
        Send an ARP reply packet
        """
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        
        # Create ARP reply
        arp_reply = packet.Packet()
        arp_reply.add_protocol(ethernet.ethernet(
            ethertype=eth.ethertype,
            dst=eth.src,
            src=dst_mac))
        arp_reply.add_protocol(arp.arp(
            opcode=arp.ARP_REPLY,
            src_mac=dst_mac,
            src_ip=arp_pkt.dst_ip,
            dst_mac=arp_pkt.src_mac,
            dst_ip=arp_pkt.src_ip))
        
        # Send packet out
        arp_reply.serialize()
        actions = [parser.OFPActionOutput(in_port)]
        out = parser.OFPPacketOut(datapath=datapath,
                                 buffer_id=ofproto.OFP_NO_BUFFER,
                                 in_port=ofproto.OFPP_CONTROLLER,
                                 actions=actions,
                                 data=arp_reply.data)
        datapath.send_msg(out)
        
    def _flood_arp_request(self, datapath, in_port, data):
        """
        Flood ARP packet to all ports except the input port
        """
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        
        # Flood actions
        actions = [parser.OFPActionOutput(ofproto.OFPP_FLOOD)]
        out = parser.OFPPacketOut(datapath=datapath,
                                 buffer_id=ofproto.OFP_NO_BUFFER,
                                 in_port=in_port,
                                 actions=actions,
                                 data=data)
        datapath.send_msg(out)
    
    def _send_packet_out(self, datapath, buffer_id, in_port, out_port, data):
        """Send a packet out to a specific port"""
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        
        actions = [parser.OFPActionOutput(out_port)]
        
        if buffer_id == ofproto.OFP_NO_BUFFER:
            out = parser.OFPPacketOut(
                datapath=datapath,
                buffer_id=ofproto.OFP_NO_BUFFER,
                in_port=in_port,
                actions=actions,
                data=data
            )
        else:
            out = parser.OFPPacketOut(
                datapath=datapath,
                buffer_id=buffer_id,
                in_port=in_port,
                actions=actions
            )
        
        datapath.send_msg(out)
    
    def _flood_packet(self, datapath, buffer_id, in_port, data):
        """
        Flood packet to all ports except the input port
        """
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        
        # Flood actions
        actions = [parser.OFPActionOutput(ofproto.OFPP_FLOOD)]
        
        # Use correct data parameter
        if buffer_id == ofproto.OFP_NO_BUFFER:
            out = parser.OFPPacketOut(
                datapath=datapath,
                buffer_id=ofproto.OFP_NO_BUFFER,
                in_port=in_port,
                actions=actions,
                data=data
            )
        else:
            out = parser.OFPPacketOut(
                datapath=datapath,
                buffer_id=buffer_id,
                in_port=in_port,
                actions=actions
            )
            
        datapath.send_msg(out)
    
    @set_ev_cls(event.EventSwitchLeave)
    def switch_leave_handler(self, ev):
        """
        Handle switch leave events
        """
        self.logger.info("Switch removed: %s", ev.switch.dp.id)
        if ev.switch.dp.id in self.datapaths:
            del self.datapaths[ev.switch.dp.id]
            
    @set_ev_cls(event.EventLinkAdd)
    def link_add_handler(self, ev):
        """
        Handle link addition events
        """
        src_dpid = ev.link.src.dpid
        dst_dpid = ev.link.dst.dpid
        src_port = ev.link.src.port_no
        dst_port = ev.link.dst.port_no
        self.logger.info("Link added: %s (port %s) -> %s (port %s)",
                        src_dpid, src_port, dst_dpid, dst_port)
        
    @set_ev_cls(event.EventLinkDelete)
    def link_delete_handler(self, ev):
        """
        Handle link deletion events
        """
        self.logger.info("Link deleted: %s -> %s", 
                        ev.link.src.dpid, ev.link.dst.dpid)

    def _install_path(self, src_dpid, dst_dpid, src_port, dst_port, src_ip, dst_ip, src_mac, dst_mac):
        """
        Install bidirectional path between two switches
        """
        # Find path
        path = self.find_path(src_dpid, dst_dpid)
        if not path:
            self.logger.error("No path found between %s and %s", src_dpid, dst_dpid)
            return False
            
        self.logger.info("Path from %s to %s: %s", src_dpid, dst_dpid, path)
        
        # Install flows for each switch in the path
        for i in range(len(path)-1):
            current = path[i]
            next_hop = path[i+1]
            out_port = self.network[current][next_hop]['port']
            
            # Get datapath
            if current not in self.datapaths:
                self.logger.error("Datapath %s not found", current)
                continue
                
            datapath = self.datapaths[current]
            parser = datapath.ofproto_parser
            
            # Forward direction
            match = parser.OFPMatch(
                eth_type=0x0800,  # IPv4
                ipv4_src=src_ip,
                ipv4_dst=dst_ip
            )
            actions = [parser.OFPActionOutput(out_port)]
            self.add_flow(datapath, 20, match, actions, idle_timeout=60)
            
            # Reverse direction
            match = parser.OFPMatch(
                eth_type=0x0800,  # IPv4
                ipv4_src=dst_ip,
                ipv4_dst=src_ip
            )
            
            # If this is the last switch in reverse path, use the src_port
            if i == len(path) - 2:
                in_port = src_port
            else:
                prev_hop = path[i+2]
                in_port = self.network[current][prev_hop]['port']
                
            actions = [parser.OFPActionOutput(in_port)]
            self.add_flow(datapath, 20, match, actions, idle_timeout=60)
            
        return True
