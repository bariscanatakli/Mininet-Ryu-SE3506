#!/usr/bin/env python3

from ryu.base import app_manager
from ryu.controller import ofp_event
from ryu.controller.handler import CONFIG_DISPATCHER, MAIN_DISPATCHER, DEAD_DISPATCHER
from ryu.controller.handler import set_ev_cls
from ryu.ofproto import ofproto_v1_3
from ryu.lib.packet import packet, ethernet, ipv4, tcp, udp
from ryu.lib import hub
import logging

class DashVideoController(app_manager.RyuApp):
    """
    Enhanced Ryu controller with QoS support for DASH video streaming
    """
    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]
    
    def __init__(self, *args, **kwargs):
        super(DashVideoController, self).__init__(*args, **kwargs)
        self.logger.setLevel(logging.INFO)
        self.mac_to_port = {}
        self.datapaths = {}
        self.monitor_thread = hub.spawn(self._monitor)
        self.logger.info("DASH Video Controller initialized")
        
    def _monitor(self):
        """Monitor thread to periodically request statistics from switches"""
        self.logger.info("Starting monitoring thread")
        while True:
            for dp in self.datapaths.values():
                self._request_stats(dp)
            hub.sleep(10)  # Request every 10 seconds
            
    def _request_stats(self, datapath):
        """Request flow statistics from datapath"""
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        req = parser.OFPFlowStatsRequest(datapath)
        datapath.send_msg(req)
    
    @set_ev_cls(ofp_event.EventOFPStateChange, [CONFIG_DISPATCHER, MAIN_DISPATCHER, DEAD_DISPATCHER])
    def _state_change_handler(self, ev):
        """Track connected datapaths"""
        datapath = ev.datapath
        
        if ev.state == CONFIG_DISPATCHER:
            if datapath.id not in self.datapaths:
                self.logger.info('Register datapath: %016x', datapath.id)
                self.datapaths[datapath.id] = datapath
                
        elif ev.state == MAIN_DISPATCHER:
            if datapath.id not in self.datapaths:
                self.logger.info('Register datapath: %016x', datapath.id)
                self.datapaths[datapath.id] = datapath
                
        elif ev.state == DEAD_DISPATCHER:
            if datapath.id in self.datapaths:
                self.logger.info('Unregister datapath: %016x', datapath.id)
                del self.datapaths[datapath.id]
    
    @set_ev_cls(ofp_event.EventOFPFlowStatsReply, MAIN_DISPATCHER)
    def _flow_stats_reply_handler(self, ev):
        """Handle flow statistics replies"""
        body = ev.msg.body
        datapath = ev.msg.datapath
        
        self.logger.debug('datapath %016x - %d flows', datapath.id, len(body))
        
        # Log stats for flows with video traffic (port 8000)
        for stat in body:
            if 'tcp_dst' in stat.match and stat.match['tcp_dst'] == 8000:
                self.logger.info('Video stream flow: %d packets, %d bytes', 
                                stat.packet_count, stat.byte_count)
    
    @set_ev_cls(ofp_event.EventOFPStateChange, [MAIN_DISPATCHER, CONFIG_DISPATCHER])
    def _state_change_handler(self, ev):
        """Track connected datapaths and install flows when switches connect"""
        datapath = ev.datapath

        if ev.state == CONFIG_DISPATCHER:
            if datapath.id not in self.datapaths:
                self.logger.info('Register datapath: %016x', datapath.id)
                self.datapaths[datapath.id] = datapath
                # Install flows when switch connects in CONFIG_DISPATCHER state
                self._install_initial_flows(datapath)

        elif ev.state == MAIN_DISPATCHER:
            if datapath.id not in self.datapaths:
                self.logger.info('Register datapath: %016x', datapath.id)
                self.datapaths[datapath.id] = datapath
                # Also try installing in MAIN_DISPATCHER state as backup
                self._install_initial_flows(datapath)

        elif ev.state == DEAD_DISPATCHER:
            if datapath.id in self.datapaths:
                self.logger.info('Unregister datapath: %016x', datapath.id)
                del self.datapaths[datapath.id]
    
        
    def _install_initial_flows(self, datapath):
        """Install initial flow rules for switch"""
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser

        # Clear existing flows first
        self.clear_all_flows(datapath)

        # Wait a moment for flow tables to clear
        hub.sleep(0.2)

        self.logger.info("Installing initial flows for switch %s", datapath.id)

        # The key rule - NORMAL action for all traffic at high priority
        match = parser.OFPMatch()
        actions = [parser.OFPActionOutput(ofproto.OFPP_NORMAL)]
        self.add_flow(datapath, 500, match, actions)

        self.logger.info("Switch %s: Added NORMAL action rule at priority 500", datapath.id)

    @set_ev_cls(ofp_event.EventOFPSwitchFeatures, CONFIG_DISPATCHER)
    def switch_features_handler(self, ev):
        """Handle switch features reply"""
        # This remains as a backup installation point
        datapath = ev.datapath
        self._install_initial_flows(datapath)
        
    def add_flow(self, datapath, priority, match, actions, buffer_id=None, idle_timeout=0, hard_timeout=0):
        """Add a flow entry to the switch"""
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        
        inst = [parser.OFPInstructionActions(ofproto.OFPIT_APPLY_ACTIONS, actions)]
        
        if buffer_id:
            mod = parser.OFPFlowMod(datapath=datapath, buffer_id=buffer_id,
                                   priority=priority, match=match,
                                   instructions=inst, idle_timeout=idle_timeout,
                                   hard_timeout=hard_timeout)
        else:
            mod = parser.OFPFlowMod(datapath=datapath, priority=priority,
                                   match=match, instructions=inst,
                                   idle_timeout=idle_timeout, hard_timeout=hard_timeout)
        datapath.send_msg(mod)
        
    def clear_all_flows(self, datapath):
        """Clear all flows from the switch"""
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser

        # Create empty match to match all flows
        match = parser.OFPMatch()

        # Delete all flows in table 0
        instructions = []
        flow_mod = parser.OFPFlowMod(
            datapath=datapath,
            table_id=ofproto.OFPTT_ALL,
            command=ofproto.OFPFC_DELETE,
            out_port=ofproto.OFPP_ANY,
            out_group=ofproto.OFPG_ANY,
            match=match,
            instructions=instructions
        )
        datapath.send_msg(flow_mod)
        self.logger.info("Switch %s: Cleared all flows", datapath.id)
    
    def _is_video_traffic(self, in_port, eth_src, eth_dst, ip_src=None, ip_dst=None, tcp_src=None, tcp_dst=None):
        """Identify video streaming traffic"""
        # HTTP streaming typically uses port 8000 in our setup
        if tcp_src == 8000 or tcp_dst == 8000:
            return True
        return False
    
    @set_ev_cls(ofp_event.EventOFPPacketIn, MAIN_DISPATCHER)
    def _packet_in_handler(self, ev):
        """Handle packet-in events"""
        # If packet is truncated, ignore
        if ev.msg.msg_len < ev.msg.total_len:
            self.logger.debug("Packet truncated: only %s of %s bytes", 
                             ev.msg.msg_len, ev.msg.total_len)
            return
            
        msg = ev.msg
        datapath = msg.datapath
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        in_port = msg.match['in_port']
        
        # Parse packet
        pkt = packet.Packet(msg.data)
        eth = pkt.get_protocol(ethernet.ethernet)
        
        # Ignore LLDP packets
        if eth.ethertype == 0x88cc:
            return
            
        # Get Ethernet addresses
        dst = eth.dst
        src = eth.src
        
        # Get datapath ID (switch ID)
        dpid = datapath.id
        
        # Create entry for this switch if it doesn't exist
        self.mac_to_port.setdefault(dpid, {})
        
        # Learn MAC addresses to avoid FLOOD for known destinations
        self.mac_to_port[dpid][src] = in_port
        
        # Initialize variables for IP and TCP information
        ip_src = None
        ip_dst = None
        tcp_src = None
        tcp_dst = None
        is_video = False
        
        # Log MAC info for debugging
        self.logger.info("PacketIn: Switch %s Port %s Src %s Dst %s", dpid, in_port, src, dst)
        
        # Extract IP header if present
        ip_pkt = pkt.get_protocol(ipv4.ipv4)
        if ip_pkt:
            ip_src = ip_pkt.src
            ip_dst = ip_pkt.dst
            
            # Extract TCP header if present
            tcp_pkt = pkt.get_protocol(tcp.tcp)
            if tcp_pkt:
                tcp_src = tcp_pkt.src_port
                tcp_dst = tcp_pkt.dst_port
                
                # Check if this is video traffic
                is_video = self._is_video_traffic(in_port, src, dst, ip_src, ip_dst, tcp_src, tcp_dst)
                
                # Log TCP info for debugging
                self.logger.info("TCP Packet: %s:%d -> %s:%d", ip_src, tcp_src, ip_dst, tcp_dst)
        
        # Determine output port: known host or flood
        if dst in self.mac_to_port[dpid]:
            out_port = self.mac_to_port[dpid][dst]
            self.logger.info("Known destination: forwarding to port %s", out_port)
        else:
            out_port = ofproto.OFPP_FLOOD
            self.logger.info("Unknown destination: flooding")
        
        # Prepare packet forwarding action
        actions = [parser.OFPActionOutput(out_port)]
        
        # Set higher priority and longer timeout for video traffic
        priority = 10 if is_video else 1
        idle_timeout = 30 if is_video else 10
        
        # Install a flow to avoid packet_in next time (if not flooding)
        if out_port != ofproto.OFPP_FLOOD:
            # Define match fields
            match_fields = {
                'in_port': in_port,
                'eth_dst': dst,
                'eth_src': src
            }
            
            # Add IP and TCP fields if available
            if ip_pkt:
                match_fields['eth_type'] = 0x0800  # IPv4
                match_fields['ipv4_src'] = ip_src
                match_fields['ipv4_dst'] = ip_dst
                
                if tcp_pkt:
                    match_fields['ip_proto'] = 6  # TCP
                    match_fields['tcp_src'] = tcp_src
                    match_fields['tcp_dst'] = tcp_dst
            
            match = parser.OFPMatch(**match_fields)
            
            # Log video streaming flows
            if is_video:
                self.logger.info("Video streaming flow detected: %s:%d -> %s:%d", 
                               ip_src, tcp_src, ip_dst, tcp_dst)
            
            # Add flow entry
            if msg.buffer_id != ofproto.OFP_NO_BUFFER:
                self.add_flow(datapath, priority, match, actions, msg.buffer_id, idle_timeout)
                return
            else:
                self.add_flow(datapath, priority, match, actions, idle_timeout=idle_timeout)
        
        # For cases where we still need to forward the packet:
        # - Flooding (no specific destination)
        # - First packet of a flow (flow entry just added, but need to forward this packet)
        data = None
        if msg.buffer_id == ofproto.OFP_NO_BUFFER:
            data = msg.data
            
        out = parser.OFPPacketOut(datapath=datapath, buffer_id=msg.buffer_id,
                                 in_port=in_port, actions=actions, data=data)
        datapath.send_msg(out)