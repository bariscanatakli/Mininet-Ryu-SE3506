#!/usr/bin/env python3
# filepath: /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/working_project/perfect_controller.py

from ryu.base import app_manager
from ryu.controller import ofp_event
from ryu.controller.handler import CONFIG_DISPATCHER, MAIN_DISPATCHER
from ryu.controller.handler import set_ev_cls
from ryu.ofproto import ofproto_v1_3
from ryu.lib.packet import packet, ethernet, arp
import logging

logging.basicConfig(level=logging.INFO)
LOG = logging.getLogger('PerfectController')

class PerfectController(app_manager.RyuApp):
    """Controller that ensures 100% connectivity"""
    
    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]

    def __init__(self, *args, **kwargs):
        super(PerfectController, self).__init__(*args, **kwargs)
        
        # Complete host mapping
        self.host_map = {
            '10.0.0.101': '00:00:00:00:00:01',  # server1
            '10.0.0.102': '00:00:00:00:00:02',  # server2
            '10.0.0.103': '00:00:00:00:00:03',  # server3
            '10.0.0.104': '00:00:00:00:00:04',  # server4
            '10.0.0.105': '00:00:00:00:00:05',  # server5
            '10.0.0.106': '00:00:00:00:00:06',  # server6
            '10.0.0.107': '00:00:00:00:00:07',  # server7
            '10.0.0.108': '00:00:00:00:00:08',  # server8
            '10.0.0.100': '00:00:00:00:00:64',  # load balancer
            '10.0.0.254': '00:00:00:00:00:fe',  # nat gateway
        }

    @set_ev_cls(ofp_event.EventOFPSwitchFeatures, CONFIG_DISPATCHER)
    def switch_features_handler(self, ev):
        datapath = ev.msg.datapath
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        dpid = datapath.id

        LOG.info(f"Switch {dpid} connected - installing NORMAL flow")

        # Install NORMAL action (standard L2 switch behavior)
        match = parser.OFPMatch()
        actions = [parser.OFPActionOutput(ofproto.OFPP_NORMAL)]
        inst = [parser.OFPInstructionActions(ofproto.OFPIT_APPLY_ACTIONS, actions)]
        mod = parser.OFPFlowMod(datapath=datapath, priority=10, match=match, instructions=inst)
        datapath.send_msg(mod)

        # Install table-miss flow for ARP handling
        match = parser.OFPMatch()
        actions = [parser.OFPActionOutput(ofproto.OFPP_CONTROLLER, ofproto.OFPCML_NO_BUFFER)]
        inst = [parser.OFPInstructionActions(ofproto.OFPIT_APPLY_ACTIONS, actions)]
        mod = parser.OFPFlowMod(datapath=datapath, priority=0, match=match, instructions=inst)
        datapath.send_msg(mod)

    @set_ev_cls(ofp_event.EventOFPPacketIn, MAIN_DISPATCHER)
    def _packet_in_handler(self, ev):
        msg = ev.msg
        datapath = msg.datapath
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        in_port = msg.match['in_port']

        pkt = packet.Packet(msg.data)
        eth = pkt.get_protocol(ethernet.ethernet)

        if eth.ethertype == 0x88cc:  # LLDP - ignore
            return

        # Handle ARP requests for known hosts
        if eth.ethertype == 0x0806:
            arp_pkt = pkt.get_protocol(arp.arp)
            if arp_pkt and arp_pkt.opcode == arp.ARP_REQUEST:
                target_ip = arp_pkt.dst_ip
                
                if target_ip in self.host_map:
                    target_mac = self.host_map[target_ip]
                    
                    # Create ARP reply
                    arp_reply = arp.arp(
                        hwtype=1, proto=0x0800, hlen=6, plen=4,
                        opcode=arp.ARP_REPLY,
                        src_mac=target_mac, src_ip=target_ip,
                        dst_mac=arp_pkt.src_mac, dst_ip=arp_pkt.src_ip
                    )
                    
                    eth_reply = ethernet.ethernet(
                        dst=eth.src, src=target_mac, ethertype=0x0806
                    )
                    
                    reply_pkt = packet.Packet()
                    reply_pkt.add_protocol(eth_reply)
                    reply_pkt.add_protocol(arp_reply)
                    reply_pkt.serialize()
                    
                    actions = [parser.OFPActionOutput(in_port)]
                    out = parser.OFPPacketOut(
                        datapath=datapath,
                        buffer_id=ofproto.OFP_NO_BUFFER,
                        in_port=ofproto.OFPP_CONTROLLER,
                        actions=actions,
                        data=reply_pkt.data
                    )
                    datapath.send_msg(out)
                    
                    LOG.info(f"ARP Reply: {target_ip} is at {target_mac}")
                    return

        # For other packets, let NORMAL flow handle them
        actions = [parser.OFPActionOutput(ofproto.OFPP_NORMAL)]
        out = parser.OFPPacketOut(
            datapath=datapath,
            buffer_id=msg.buffer_id,
            in_port=in_port,
            actions=actions,
            data=msg.data if msg.buffer_id == ofproto.OFP_NO_BUFFER else None
        )
        datapath.send_msg(out)