from ryu.base import app_manager
from ryu.controller import ofp_event
from ryu.controller.handler import CONFIG_DISPATCHER, MAIN_DISPATCHER, set_ev_cls
from ryu.ofproto import ofproto_v1_3
from ryu.lib.packet import packet, ethernet, ipv4

class RoundRobinLoadBalancer(app_manager.RyuApp):
    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]

    def __init__(self, *args, **kwargs):
        super(RoundRobinLoadBalancer, self).__init__(*args, **kwargs)
        self.server_pool = [
            {'ip': '10.0.0.101', 'mac': '00:00:00:00:00:01'},
            {'ip': '10.0.0.102', 'mac': '00:00:00:00:00:02'},
            {'ip': '10.0.0.103', 'mac': '00:00:00:00:00:03'},
            {'ip': '10.0.0.104', 'mac': '00:00:00:00:00:04'},
            {'ip': '10.0.0.105', 'mac': '00:00:00:00:00:05'},
        ]
        self.virtual_ip = '10.0.0.100'
        self.virtual_mac = 'AA:BB:CC:DD:EE:FF'
        self.rr_index = 0  # Round Robin index
        self.rr_limit = len(self.server_pool) # Round Robin limit
        self.logger.info("Round Robin Load Balancer started. VIP: %s", self.virtual_ip)

    @set_ev_cls(ofp_event.EventOFPSwitchFeatures, CONFIG_DISPATCHER)
    def switch_features_handler(self, ev):
        datapath = ev.msg.datapath
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser

        # send everything to controller
        match = parser.OFPMatch()
        actions = [parser.OFPActionOutput(ofproto.OFPP_CONTROLLER, ofproto.OFPCML_NO_BUFFER)]
        self.add_flow(datapath, 0, match, actions)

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

        pkt = packet.Packet(msg.data)
        eth = pkt.get_protocol(ethernet.ethernet)
        ip = pkt.get_protocol(ipv4.ipv4)

        # if received packet is an IP packet and receiver ip is LB's IP (VIP)
        if ip and ip.dst == self.virtual_ip:
            backend = self.server_pool[self.rr_index]
            
            self.rr_index = (self.rr_index + 1) % (self.rr_limit)

            self.logger.info("Client %s -> Backend %s", ip.src, backend['ip'])
            
              # packet is routing to MAC and IP of backend
            actions = [
                parser.OFPActionSetField(ipv4_dst=backend['ip']),   
                parser.OFPActionSetField(eth_dst=backend['mac']),   
                parser.OFPActionOutput(ofproto.OFPP_FLOOD)           # forward to all ports (flooding)
            ]

            # IP(client) and VIP(load balancer)
            match = parser.OFPMatch(eth_type=0x0800, ipv4_dst=self.virtual_ip)
            # add flow on switch and forward to choosen (random) backend server
            self.add_flow(datapath, 10, match, actions)
            # IDK packet out
            #* It's necessary for starting of each flow.
            out = parser.OFPPacketOut(
                datapath=datapath,
                buffer_id=msg.buffer_id,
                in_port=msg.match['in_port'],
                actions=actions,
                data=msg.data
            )
            # send to switch
            datapath.send_msg(out) 

