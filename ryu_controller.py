from ryu.base import app_manager
from ryu.controller import ofp_event
from ryu.controller.handler import CONFIG_DISPATCHER, MAIN_DISPATCHER, set_ev_cls
from ryu.ofproto import ofproto_v1_3
from ryu.lib.packet import packet, ethernet, ether_types, arp, ipv4
from ryu.topology import event
from ryu.topology.api import get_switch, get_link
from ryu.lib import hub
from flask import Flask, jsonify, request
import threading
import networkx as nx
import importlib

# Flask REST API
flask_app = Flask(__name__)
selected_algorithm = 'random'
controller_instance = None

@flask_app.route('/select_server', methods=['POST'])
def select_server():
    client_ip = request.json.get('client_ip')
    if not controller_instance:
        return jsonify({'error': 'Controller not ready'}), 503
    best_server = controller_instance.select_server(client_ip)
    return jsonify({'server_ip': best_server})

@flask_app.route('/set_algorithm', methods=['POST'])
def set_algorithm():
    global selected_algorithm
    alg = request.json.get('algorithm')
    if alg in ['random', 'rr', 'wrr', 'best_way']:
        selected_algorithm = alg
        return jsonify({'status': 'ok', 'algorithm': alg})
    return jsonify({'error': 'Invalid algorithm'}), 400

class SDNStreamingController(app_manager.RyuApp):
    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]

    def __init__(self, *args, **kwargs):
        super(SDNStreamingController, self).__init__(*args, **kwargs)
        global controller_instance
        controller_instance = self
        self.mac_to_port = {}
        self.ip_to_mac = {}
        self.network = nx.DiGraph()
        self.datapaths = {}
        self.server_pool = [
            '10.0.0.101', '10.0.0.102', '10.0.0.103', '10.0.0.104', '10.0.0.105'
        ]
        self.virtual_ip = '10.0.0.100'
        self.rr_index = 0
        hub.spawn(self._discover_topology)
        threading.Thread(target=flask_app.run, kwargs={'host': '0.0.0.0', 'port': 5001}).start()

    def _discover_topology(self):
        while True:
            self._update_topology()
            hub.sleep(10)

    def _update_topology(self):
        self.network.clear()
        switches = get_switch(self)
        links = get_link(self)
        for sw in switches:
            self.network.add_node(sw.dp.id)
        for link in links:
            self.network.add_edge(link.src.dpid, link.dst.dpid, port=link.src.port_no)
            self.network.add_edge(link.dst.dpid, link.src.dpid, port=link.dst.port_no)

    def select_server(self, client_ip):
        module = importlib.import_module(f'algorithms.{selected_algorithm}_alg')
        return module.select_server(client_ip, self.server_pool)

    @set_ev_cls(ofp_event.EventOFPSwitchFeatures, CONFIG_DISPATCHER)
    def switch_features_handler(self, ev):
        datapath = ev.msg.datapath
        parser = datapath.ofproto_parser
        ofproto = datapath.ofproto
        self.datapaths[datapath.id] = datapath
        match = parser.OFPMatch()
        actions = [parser.OFPActionOutput(ofproto.OFPP_CONTROLLER, ofproto.OFPCML_NO_BUFFER)]
        self.add_flow(datapath, 0, match, actions)

    def add_flow(self, datapath, priority, match, actions):
        parser = datapath.ofproto_parser
        ofproto = datapath.ofproto
        inst = [parser.OFPInstructionActions(ofproto.OFPIT_APPLY_ACTIONS, actions)]
        mod = parser.OFPFlowMod(datapath=datapath, priority=priority, match=match, instructions=inst)
        datapath.send_msg(mod)

    @set_ev_cls(ofp_event.EventOFPPacketIn, MAIN_DISPATCHER)
    def _packet_in_handler(self, ev):
        msg = ev.msg
        datapath = msg.datapath
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        in_port = msg.match['in_port']
        pkt = packet.Packet(msg.data)
        eth = pkt.get_protocols(ethernet.ethernet)[0]

        if eth.ethertype == ether_types.ETH_TYPE_LLDP:
            return

        dst = eth.dst
        src = eth.src
        dpid = datapath.id
        self.mac_to_port.setdefault(dpid, {})
        self.mac_to_port[dpid][src] = in_port

        if dst in self.mac_to_port[dpid]:
            out_port = self.mac_to_port[dpid][dst]
        else:
            out_port = ofproto.OFPP_FLOOD

        actions = [parser.OFPActionOutput(out_port)]
        data = msg.data
        out = parser.OFPPacketOut(
            datapath=datapath, buffer_id=msg.buffer_id,
            in_port=in_port, actions=actions, data=data
        )
        datapath.send_msg(out)
