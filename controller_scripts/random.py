from ryu.base import app_manager
from ryu.controller import ofp_event
from ryu.controller.handler import CONFIG_DISPATCHER, MAIN_DISPATCHER, set_ev_cls
from ryu.ofproto import ofproto_v1_3
from ryu.lib.packet import packet, ethernet, ipv4, ether_types
import random
import os
import logging
# todo: loga tekrar bakılacak

class RandomLoadBalancer(app_manager.RyuApp):
    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]

    def __init__(self, *args, **kwargs):
        super(RandomLoadBalancer, self).__init__(*args, **kwargs)
        self.mac_to_port = {} 
        self.server_pool = [
            {'ip': '10.0.0.101', 'mac': '00:00:00:00:00:01'},
            {'ip': '10.0.0.102', 'mac': '00:00:00:00:00:02'},
            {'ip': '10.0.0.103', 'mac': '00:00:00:00:00:03'},
            {'ip': '10.0.0.104', 'mac': '00:00:00:00:00:04'},
            {'ip': '10.0.0.105', 'mac': '00:00:00:00:00:05'},
        ]
        self.virtual_ip = '10.0.0.100'
        self.virtual_mac = 'AA:BB:CC:DD:EE:FF'

        # Logları dosyaya da yaz
        os.makedirs('outputs', exist_ok=True)
        file_handler = logging.FileHandler('outputs/random_lb.log')
        file_handler.setLevel(logging.INFO)
        formatter = logging.Formatter('%(asctime)s %(levelname)s %(message)s')
        file_handler.setFormatter(formatter)
        self.logger.addHandler(file_handler)
        self.logger.setLevel(logging.INFO)
        self.logger.info("Random Load Balancer started. VIP: %s", self.virtual_ip)

    @set_ev_cls(ofp_event.EventOFPSwitchFeatures, CONFIG_DISPATCHER)
    def switch_features_handler(self, ev):
        datapath = ev.msg.datapath
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser

        # Table-miss flow entry
        match = parser.OFPMatch()
        actions = [parser.OFPActionOutput(ofproto.OFPP_CONTROLLER, ofproto.OFPCML_NO_BUFFER)]
        self.add_flow(datapath, 0, match, actions)
        self.logger.info("Switch %s connected. Table-miss flow entry installed.", datapath.id)

    def add_flow(self, datapath, priority, match, actions, buffer_id=None):
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        inst = [parser.OFPInstructionActions(ofproto.OFPIT_APPLY_ACTIONS, actions)]
        if buffer_id:
            mod = parser.OFPFlowMod(datapath=datapath, buffer_id=buffer_id,
                                    priority=priority, match=match, instructions=inst)
        else:
            mod = parser.OFPFlowMod(datapath=datapath, priority=priority,
                                    match=match, instructions=inst)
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
        ip = pkt.get_protocol(ipv4.ipv4)

        # Ignore LLDP packets
        if eth.ethertype == ether_types.ETH_TYPE_LLDP:
            return

        dpid = datapath.id
        self.mac_to_port.setdefault(dpid, {})

        # Eğer hedef VIP ise: Load Balancing
        if ip and ip.dst == self.virtual_ip:
            backend = random.choice(self.server_pool)
            self.logger.info("Client %s -> Backend %s", ip.src, backend['ip'])

            # Load balancing için flow ekle (VIP -> backend)
            actions = [
                parser.OFPActionSetField(ipv4_dst=backend['ip']),
                parser.OFPActionSetField(eth_dst=backend['mac']),
                parser.OFPActionOutput(ofproto.OFPP_FLOOD)
            ]
            match = parser.OFPMatch(eth_type=0x0800, ipv4_dst=self.virtual_ip)
            self.add_flow(datapath, 10, match, actions)
            out = parser.OFPPacketOut(
                datapath=datapath,
                buffer_id=msg.buffer_id,
                in_port=in_port,
                actions=actions,
                data=msg.data
            )
            datapath.send_msg(out)
            return

        # Aksi halde: L2 switching (basit switch)
        src = eth.src
        dst = eth.dst

        self.logger.info("packet in %s %s %s %s", dpid, src, dst, in_port)
        self.mac_to_port[dpid][src] = in_port

        if dst in self.mac_to_port[dpid]:
            out_port = self.mac_to_port[dpid][dst]
        else:
            out_port = ofproto.OFPP_FLOOD

        actions = [parser.OFPActionOutput(out_port)]

        if out_port != ofproto.OFPP_FLOOD:
            match = parser.OFPMatch(in_port=in_port, eth_dst=dst, eth_src=src)
            if msg.buffer_id != ofproto.OFP_NO_BUFFER:
                self.add_flow(datapath, 1, match, actions, msg.buffer_id)
                return
            else:
                self.add_flow(datapath, 1, match, actions)
        data = None
        if msg.buffer_id == ofproto.OFP_NO_BUFFER:
            data = msg.data

        out = parser.OFPPacketOut(datapath=datapath, buffer_id=msg.buffer_id,
                                  in_port=in_port, actions=actions, data=data)
        datapath.send_msg(out)
