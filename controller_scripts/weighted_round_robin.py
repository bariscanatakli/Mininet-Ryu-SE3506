from ryu.base import app_manager
from ryu.controller import ofp_event
from ryu.controller.handler import CONFIG_DISPATCHER, MAIN_DISPATCHER, set_ev_cls
from ryu.ofproto import ofproto_v1_3
from ryu.lib.packet import packet, ethernet, ipv4, ether_types

class WeightedRoundRobinLoadBalancer(app_manager.RyuApp):
    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.mac_to_port = {}  # L2 için MAC adresleri
        self.server_pool = [
            {'ip': '10.0.0.101', 'mac': '00:00:00:00:00:01', 'weight': 5},
            {'ip': '10.0.0.102', 'mac': '00:00:00:00:00:02', 'weight': 3},
            {'ip': '10.0.0.103', 'mac': '00:00:00:00:00:03', 'weight': 6},
            {'ip': '10.0.0.104', 'mac': '00:00:00:00:00:04', 'weight': 2},
            {'ip': '10.0.0.105', 'mac': '00:00:00:00:00:05', 'weight': 4},
        ]
        self.virtual_ip = '10.0.0.100'
        self.virtual_mac = 'AA:BB:CC:DD:EE:FF'
        self.rr_index = 0
        self.current_weight = 0
        self.logger.info("Weighted Round Robin LB started. VIP: %s", self.virtual_ip)

    @set_ev_cls(ofp_event.EventOFPSwitchFeatures, CONFIG_DISPATCHER)
    def switch_features_handler(self, ev):
        dp = ev.msg.datapath
        ofproto = dp.ofproto
        parser = dp.ofproto_parser
        match = parser.OFPMatch()
        actions = [parser.OFPActionOutput(ofproto.OFPP_CONTROLLER, ofproto.OFPCML_NO_BUFFER)]
        self.add_flow(dp, 0, match, actions)

    def add_flow(self, dp, priority, match, actions, buffer_id=None):
        ofproto = dp.ofproto
        parser = dp.ofproto_parser
        inst = [parser.OFPInstructionActions(ofproto.OFPIT_APPLY_ACTIONS, actions)]
        if buffer_id:
            mod = parser.OFPFlowMod(datapath=dp, buffer_id=buffer_id,
                                    priority=priority, match=match, instructions=inst)
        else:
            mod = parser.OFPFlowMod(datapath=dp, priority=priority, match=match, instructions=inst)
        dp.send_msg(mod)

    @set_ev_cls(ofp_event.EventOFPPacketIn, MAIN_DISPATCHER)
    def _packet_in_handler(self, ev):
        msg = ev.msg
        dp = msg.datapath
        ofproto = dp.ofproto
        parser = dp.ofproto_parser
        in_port = msg.match['in_port']

        pkt = packet.Packet(msg.data)
        eth = pkt.get_protocol(ethernet.ethernet)
        ip = pkt.get_protocol(ipv4.ipv4)

        # 1) LLDP paketlerini atla
        if eth.ethertype == ether_types.ETH_TYPE_LLDP:
            return

        # 2) Eğer hedef VIP ise Weighted Round Robin Load Balancing yap
        if ip and ip.dst == self.virtual_ip:
            backend = self.server_pool[self.rr_index]
            # Kendi ağırlığı kadar kal, sonra sıradakine geç
            if self.current_weight >= backend['weight']:
                self.current_weight = 0
                self.rr_index = (self.rr_index + 1) % len(self.server_pool)
                backend = self.server_pool[self.rr_index]
            self.current_weight += 1

            self.logger.info("WRR: Client %s -> Backend %s (count: %d/%d)",
                             ip.src, backend['ip'], self.current_weight, backend['weight'])

            actions = [
                parser.OFPActionSetField(ipv4_dst=backend['ip']),
                parser.OFPActionSetField(eth_dst=backend['mac']),
                parser.OFPActionOutput(ofproto.OFPP_FLOOD)
            ]
            match = parser.OFPMatch(eth_type=0x0800, ipv4_dst=self.virtual_ip)
            self.add_flow(dp, 10, match, actions)
            out = parser.OFPPacketOut(
                datapath=dp, buffer_id=msg.buffer_id, in_port=in_port,
                actions=actions, data=msg.data
            )
            dp.send_msg(out)
            return

        # 3) Diğer tüm trafik: L2 switching (MAC öğrenme + FLOOD)
        dst = eth.dst
        src = eth.src
        dpid = dp.id
        self.mac_to_port.setdefault(dpid, {})
        self.mac_to_port[dpid][src] = in_port

        if dst in self.mac_to_port[dpid]:
            out_port = self.mac_to_port[dpid][dst]
        else:
            out_port = ofproto.OFPP_FLOOD

        actions = [parser.OFPActionOutput(out_port)]

        if out_port != ofproto.OFPP_FLOOD:
            match = parser.OFPMatch(in_port=in_port, eth_dst=dst, eth_src=src)
            if msg.buffer_id != ofproto.OFP_NO_BUFFER:
                self.add_flow(dp, 1, match, actions, msg.buffer_id)
                return
            else:
                self.add_flow(dp, 1, match, actions)
        data = None
        if msg.buffer_id == ofproto.OFP_NO_BUFFER:
            data = msg.data
        out = parser.OFPPacketOut(
            datapath=dp, buffer_id=msg.buffer_id,
            in_port=in_port, actions=actions, data=data)
        dp.send_msg(out)
