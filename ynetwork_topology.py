#!/usr/bin/env python3

from mininet.net import Mininet
from mininet.node import RemoteController
from mininet.cli import CLI
from mininet.log import setLogLevel, info
from mininet.link import TCLink
from mininet.nodelib import NAT
from mininet.util import dumpNodeConnections
import time
import os
import sys
import traceback
import argparse

class VideoStreamingNetwork:
    """Advanced network topology for video streaming applications with load balancing"""

    def __init__(self, controller_ip='127.0.0.1', controller_port=6653, nat_enabled=True, server_count=3):
        self.controller_ip = controller_ip
        self.controller_port = controller_port
        self.nat_enabled = nat_enabled
        self.net = None
        self.servers = []
        self.load_balancer = None
        self.nat = None
        self.server_count = server_count

    def build(self):
        """Create network topology with load balancer and servers"""
        try:
            self.net = Mininet(controller=RemoteController, link=TCLink, waitConnected=True)

            # Add controller
            info('*** Adding controller\n')
            self.net.addController('c0', ip=self.controller_ip, port=self.controller_port)
            
            # Core switches - merkezi backbone
            s1 = self.net.addSwitch('s1')  # Ana core switch
            s2 = self.net.addSwitch('s2')  # Load balancer switch
            s3 = self.net.addSwitch('s3')  # Distribution switch 1
            s4 = self.net.addSwitch('s4')  # Distribution switch 2

            # Access switches - edge switches
            s5 = self.net.addSwitch('s5')   # Client access 1
            s6 = self.net.addSwitch('s6')   # Client access 2
            s7 = self.net.addSwitch('s7')   # Client access 3
            s8 = self.net.addSwitch('s8')   # Server access 1
            s9 = self.net.addSwitch('s9')   # Server access 2
            s10 = self.net.addSwitch('s10') # Server access 3
            s11 = self.net.addSwitch('s11') # Server access 4
            s12 = self.net.addSwitch('s12') # Server access 5

            # Core backbone connections - her şey s1'e bağlı
            self.net.addLink(s1, s2)  # Load balancer bağlantısı
            self.net.addLink(s1, s3)  # Distribution 1
            self.net.addLink(s1, s4)  # Distribution 2
            
            # Distribution to access connections
            self.net.addLink(s3, s5)   # Client access
            self.net.addLink(s3, s6)   # Client access
            self.net.addLink(s4, s7)   # Client access
            self.net.addLink(s4, s8)   # Server access
            self.net.addLink(s4, s9)   # Server access
            self.net.addLink(s1, s10)  # Direct to core for load balancing
            self.net.addLink(s1, s11)  # Direct to core for load balancing
            self.net.addLink(s1, s12)  # Direct to core for load balancing

            # Load balancer
            self.load_balancer = self.net.addHost('lb', ip='10.0.0.100/24')
            self.net.addLink(self.load_balancer, s2)

            # Servers
            server1 = self.net.addHost('server1', ip='10.0.0.101/24', mac='00:00:00:00:00:01')
            server2 = self.net.addHost('server2', ip='10.0.0.102/24', mac='00:00:00:00:00:02')
            server3 = self.net.addHost('server3', ip='10.0.0.103/24', mac='00:00:00:00:00:03')
            server4 = self.net.addHost('server4', ip='10.0.0.104/24', mac='00:00:00:00:00:04')
            server5 = self.net.addHost('server5', ip='10.0.0.105/24', mac='00:00:00:00:00:05')

            # Server connections
            self.net.addLink(server1, s8)
            self.net.addLink(server2, s9)
            self.net.addLink(server3, s10)
            self.net.addLink(server4, s11)
            self.net.addLink(server5, s12)

            # Add servers to the list (only the ones we actually use)
            self.servers = [server1, server2, server3]
            if self.server_count > 3:
                self.servers.append(server4)
            if self.server_count > 4:
                self.servers.append(server5)

            # Clients
            h1 = self.net.addHost('h1', ip='10.0.0.1/24')
            h2 = self.net.addHost('h2', ip='10.0.0.2/24')
            h3 = self.net.addHost('h3', ip='10.0.0.3/24')
            h4 = self.net.addHost('h4', ip='10.0.0.4/24')
            h5 = self.net.addHost('h5', ip='10.0.0.5/24')

            # Client connections - farklı switchlere dağıt
            self.net.addLink(h1, s5)
            self.net.addLink(h2, s5)
            self.net.addLink(h3, s6)
            self.net.addLink(h4, s6)
            self.net.addLink(h5, s7)

            # NAT (varsa)
            if self.nat_enabled:
                self.nat = self.net.addNAT('nat', ip='10.0.0.254/24')
                self.net.addLink(self.nat, s1)  # NAT'ı core switch'e bağla
                
        except Exception as e:
            info(f'*** Error building network: {str(e)}\n')
            traceback.print_exc()
            sys.exit(1)
    
    def configure(self):
        """Configure network components after startup"""
        try:
            # Set default routes for all hosts
            info('*** Setting default routes\n')
            for host in self.net.hosts:
                if host.name != 'nat':
                    host.cmd('route add default gw 10.0.0.254')
            
            if self.nat_enabled and self.nat:
                self.nat.cmd('echo 1 > /proc/sys/net/ipv4/ip_forward')
                # Configure NAT port forwarding
                self.nat.cmd('iptables -t nat -F')
                self.nat.cmd('iptables -t nat -A PREROUTING -p tcp --dport 8000 -j DNAT --to-destination 10.0.0.100:8000')
                self.nat.cmd('iptables -t nat -A POSTROUTING -s 10.0.0.0/8 -j MASQUERADE')
            
            # Create individual server configurations WITHOUT CORS (load balancer will handle CORS)
            info('*** Setting up video files for streaming on each server (no CORS headers)\n')
            for i, server in enumerate(self.servers):
                self._setup_simple_server(server, i + 1)
            
            # Configure load balancer with CORS support
            info('*** Configuring CORS-enabled load balancer\n')
            self._configure_cors_load_balancer()
            
        except Exception as e:
            info(f'*** Error configuring network: {str(e)}\n')
            traceback.print_exc()

    def _setup_simple_server(self, server, server_num):
        """Setup individual server WITHOUT CORS (load balancer will handle CORS)"""
        server_ip = f'10.0.0.10{server_num}'
        server_doc_root = f'/tmp/server_www/s{server_num}'
        
        # Create directory structure
        server.cmd(f'mkdir -p {server_doc_root}/video')
        server.cmd(f'ln -sf /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/bbb_30fps/* {server_doc_root}/video/')

        # Create simple HTTP server script WITHOUT CORS headers
        simple_server_script = f'''#!/usr/bin/env python3
import http.server
import socketserver
import os

class SimpleHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        # Special handling for MPD files
        if self.path.endswith('.mpd'):
            self.send_response(200)
            self.send_header('Content-Type', 'application/dash+xml')
            self.end_headers()
        elif self.path.endswith('.m4v') or self.path.endswith('.m4s'):
            self.send_response(200)
            self.send_header('Content-Type', 'video/mp4')
            self.end_headers()
        
        super().do_GET()

os.chdir('{server_doc_root}')
PORT = 8000
Handler = SimpleHTTPRequestHandler

with socketserver.TCPServer(("", PORT), Handler) as httpd:
    print(f"Simple Server {server_num} serving at port {{PORT}}")
    httpd.serve_forever()
'''
        
        # Write and start simple server
        server.cmd(f'cat > /tmp/simple_server_{server_num}.py << EOF\n{simple_server_script}\nEOF')
        server.cmd(f'chmod +x /tmp/simple_server_{server_num}.py')
        server.cmd(f'pkill -f "python3 /tmp/simple_server_{server_num}.py" || true')
        server.cmd(f'python3 /tmp/simple_server_{server_num}.py > /tmp/server_{server_num}_log.txt 2>&1 &')
        
        info(f'*** Simple HTTP server started on server{server_num} at {server_ip}:8000\n')

    def _configure_cors_load_balancer(self):
        """Configure CORS-enabled load balancer"""
        try:
            # Create dashboard files
            self._create_dashboard_files()
            
            lb_static_root = '/tmp/lb_static_www'
            self.load_balancer.cmd(f'mkdir -p {lb_static_root}')
            
            # Copy dashboard files
            project_root_path = os.path.dirname(os.path.abspath(__file__))
            dashboard_files = ["index.html", "simple_player.html", "enhanced_player.html", "network_stats.html", "dash.all.debug.js"]
            
            for f_name in dashboard_files:
                src_path = os.path.join(project_root_path, "dashboard", f_name)
                if os.path.exists(src_path):
                    self.load_balancer.cmd(f'cp {src_path} {os.path.join(lb_static_root, f_name)}')

            server_list_str = ", ".join([f'"http://10.0.0.10{i+1}:8000"' for i in range(self.server_count)])

            # CORS-enabled load balancer script - Bu load balancer CORS header'larını ekleyecek
            balancer_script = f'''#!/usr/bin/env python3
import http.server
import socketserver
import urllib.request
import urllib.parse
import threading
import time
import sys
import os

SERVERS = [{server_list_str}]
current_server = 0
server_lock = threading.Lock()
LB_STATIC_ROOT = "{lb_static_root}"

STATIC_FILES_MAP = {{
    "/": "index.html",
    "/dashboard": "index.html",
    "/dashboard/": "index.html",
    "/simple_player.html": "simple_player.html",
    "/enhanced_player.html": "enhanced_player.html",
    "/network_stats.html": "network_stats.html",
    "/dash.all.debug.js": "dash.all.debug.js"
}}

CONTENT_TYPES = {{
    ".html": "text/html",
    ".js": "application/javascript",
    ".mpd": "application/dash+xml",
    ".m4s": "video/mp4",
    ".m4v": "video/mp4",
    ".mp4": "video/mp4"
}}

DEBUG_FILE = open("/tmp/loadbalancer_debug.log", "w")

class CORSLoadBalancer(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        print(f"LB Access: {{self.client_address[0]}} - {{format % args}}", file=DEBUG_FILE, flush=True)

    def end_headers(self):
        # Add CORS headers to all responses - sadece bir kez
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS, HEAD')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization, Range, X-Requested-With')
        self.send_header('Access-Control-Expose-Headers', 'Content-Range, Accept-Ranges, Content-Length')
        super().end_headers()
    
    def do_OPTIONS(self):
        self.send_response(200)
        self.end_headers()
    
    def do_GET(self):
        global current_server
        path = self.path
        parsed_url = urllib.parse.urlparse(path)
        base_path = parsed_url.path
        
        # Serve dashboard files locally
        if base_path in STATIC_FILES_MAP:
            self._serve_static_file(base_path)
            return
        
        # Proxy to backend servers with load balancing
        with server_lock:
            server_url = SERVERS[current_server]
            current_server = (current_server + 1) % len(SERVERS)
            print(f"LB: Proxying {{path}} to {{server_url}} (Server {{current_server}})", file=DEBUG_FILE, flush=True)
        
        try:
            req_url = f"{{server_url}}{{path}}"
            req = urllib.request.Request(req_url)
            
            # Copy headers from original request
            for header_name in ["User-Agent", "Accept", "Accept-Language", "Accept-Encoding", "Range"]:
                if header_name in self.headers:
                    req.add_header(header_name, self.headers[header_name])
            
            response = urllib.request.urlopen(req, timeout=10)
            
            # Send response status
            self.send_response(response.getcode())
            
            # Copy response headers from backend - CORS headers hariç
            for header, value in response.getheaders():
                header_lower = header.lower()
                if header_lower not in ['connection', 'transfer-encoding', 'access-control-allow-origin', 
                                       'access-control-allow-methods', 'access-control-allow-headers',
                                       'access-control-expose-headers']:
                    self.send_header(header, value)
            
            # Add appropriate content type
            if path.endswith('.mpd'):
                self.send_header('Content-Type', 'application/dash+xml')
            elif path.endswith(('.m4s', '.m4v', '.mp4')):
                self.send_header('Content-Type', 'video/mp4')
            
            # End headers (CORS headers will be added automatically)
            self.end_headers()
            
            # Stream response data
            response_data = response.read()
            self.wfile.write(response_data)
            
            print(f"LB: Successfully proxied {{path}} to {{server_url}}", file=DEBUG_FILE, flush=True)
            
        except Exception as e:
            print(f"LB Error proxying to {{server_url}}: {{e}}", file=DEBUG_FILE, flush=True)
            self._serve_error_page(str(e))
    
    def _serve_static_file(self, base_path):
        try:
            file_name = STATIC_FILES_MAP[base_path]
            file_path = os.path.join(LB_STATIC_ROOT, file_name)
            
            if os.path.exists(file_path):
                with open(file_path, 'rb') as file:
                    content = file.read()
                
                file_ext = os.path.splitext(file_name)[1]
                content_type = CONTENT_TYPES.get(file_ext, "text/plain")
                
                self.send_response(200)
                self.send_header('Content-type', content_type)
                self.send_header('Content-length', str(len(content)))
                self.end_headers()
                self.wfile.write(content)
                print(f"LB: Served static file {{file_name}}", file=DEBUG_FILE, flush=True)
            else:
                print(f"LB: Static file not found: {{file_path}}", file=DEBUG_FILE, flush=True)
                self._serve_error_page(f"File not found: {{file_name}}")
                
        except Exception as e:
            print(f"Error serving static file: {{e}}", file=DEBUG_FILE, flush=True)
            self._serve_error_page(str(e))
    
    def _serve_error_page(self, error_msg):
        self.send_response(500)
        self.send_header('Content-type', 'text/html')
        self.end_headers()
        error_html = f"""
        <html><body>
        <h1>Load Balancer Error</h1>
        <p>{{error_msg}}</p>
        <p><a href="/">Return to Dashboard</a></p>
        </body></html>
        """
        self.wfile.write(error_html.encode())

try:
    server = socketserver.ThreadingTCPServer(("", 8000), CORSLoadBalancer)
    print("CORS Load balancer started on port 8000", file=DEBUG_FILE, flush=True)
    server.serve_forever()
except Exception as e:
    print(f"Failed to start load balancer: {{e}}", file=DEBUG_FILE, flush=True)
    sys.exit(1)
'''
            
            # Write and start load balancer
            self.load_balancer.cmd('cat > /tmp/cors_load_balancer.py << EOF\n%s\nEOF' % balancer_script)
            self.load_balancer.cmd('chmod +x /tmp/cors_load_balancer.py')
            self.load_balancer.cmd('pkill -f "python3 /tmp/cors_load_balancer.py" || true')
            self.load_balancer.cmd('python3 /tmp/cors_load_balancer.py > /tmp/lb_stdout.log 2> /tmp/lb_stderr.log &')
            time.sleep(3)
            
            pid_result = self.load_balancer.cmd('pgrep -f "python3 /tmp/cors_load_balancer.py"')
            if pid_result.strip():
                info(f'*** CORS Load balancer is running with PID: {pid_result.strip()}\n')
            else:
                info('*** Warning: CORS Load balancer may not be running properly\n')
                
        except Exception as e:
            info(f'*** Error configuring CORS load balancer: {str(e)}\n')
            traceback.print_exc()

    def _create_dashboard_files(self):
        """Create enhanced dashboard files with DASH player"""
        dashboard_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dashboard")
        os.makedirs(dashboard_dir, exist_ok=True)
        
        files_to_create = {
            "index.html": """<!DOCTYPE html>
<html><head><title>DASH Streaming Dashboard</title></head>
<body><h1>DASH Video Streaming Network with Load Balancing</h1>
<p><a href="/simple_player.html">Simple DASH Player</a></p>
<p><a href="/enhanced_player.html">Enhanced DASH Player</a></p>
<p><a href="/network_stats.html">Network Statistics</a></p>
<h2>Available MPD Endpoints (Load Balanced):</h2>
<ul>
<li><a href="/video/bbb_30fps.mpd" target="_blank">Big Buck Bunny MPD</a></li>
</ul>
<h2>Test CORS Headers:</h2>
<button onclick="testCORS()">Test CORS Headers</button>
<div id="corsResults"></div>
<script>
async function testCORS() {
    const results = document.getElementById('corsResults');
    results.innerHTML = '<p>Testing CORS...</p>';
    
    try {
        const response = await fetch('/video/bbb_30fps.mpd');
        const corsHeaders = [];
        for (let [key, value] of response.headers.entries()) {
            if (key.toLowerCase().includes('access-control')) {
                corsHeaders.push(key + ': ' + value);
            }
        }
        results.innerHTML = '<h3>CORS Headers:</h3><pre>' + corsHeaders.join('\\n') + '</pre>';
    } catch(e) {
        results.innerHTML = '<p>Error: ' + e.message + '</p>';
    }
}
</script>
</body></html>""",
            
            "simple_player.html": """<!DOCTYPE html>
<html>
<head>
    <title>Simple DASH Player</title>
</head>
<body>
    <h1>Simple DASH Player (Load Balanced)</h1>
    <video id="videoPlayer" controls width="640" height="360">
        <source src="/video/bbb_30fps.mpd" type="application/dash+xml">
        Your browser does not support DASH streaming.
    </video>
    <p>MPD URL: <code>/video/bbb_30fps.mpd</code> (Load Balanced)</p>
    <p><a href="/">Back to Dashboard</a></p>
    
    <h3>Test Video Access:</h3>
    <button onclick="testMPD()">Test MPD File</button>
    <button onclick="testVideo()">Test Video Segment</button>
    <div id="testResult"></div>
    
    <script>
    async function testMPD() {
        const result = document.getElementById('testResult');
        try {
            const response = await fetch('/video/bbb_30fps.mpd');
            const text = await response.text();
            const corsHeader = response.headers.get('Access-Control-Allow-Origin');
            result.innerHTML = '<p>MPD Status: ' + response.status + '</p>' +
                              '<p>CORS Header: ' + (corsHeader || 'Not found') + '</p>' +
                              '<pre>' + text.substring(0, 500) + '...</pre>';
        } catch(e) {
            result.innerHTML = '<p>Error: ' + e.message + '</p>';
        }
    }
    
    async function testVideo() {
        const result = document.getElementById('testResult');
        try {
            const response = await fetch('/video/bbb_30fps_480x270_600k/bbb_30fps_480x270_600k_0.m4v');
            const corsHeader = response.headers.get('Access-Control-Allow-Origin');
            result.innerHTML = '<p>Video Status: ' + response.status + '</p>' +
                              '<p>CORS Header: ' + (corsHeader || 'Not found') + '</p>' +
                              '<p>Content Length: ' + response.headers.get('Content-Length') + '</p>';
        } catch(e) {
            result.innerHTML = '<p>Error: ' + e.message + '</p>';
        }
    }
    </script>
</body>
</html>""",
            
            "enhanced_player.html": """<!DOCTYPE html>
<html>
<head>
    <title>Enhanced DASH Player</title>
</head>
<body>
    <h1>Enhanced DASH Player (Load Balanced)</h1>
    <video id="videoPlayer" controls width="640" height="360"></video>
    <div id="stats">
        <h3>Playback Statistics</h3>
        <p>Status: <span id="status">Ready</span></p>
        <p>MPD URL: <code>/video/bbb_30fps.mpd</code></p>
        <p>Load Balanced: Yes</p>
        <p>CORS Enabled: Yes</p>
    </div>
    <p><a href="/">Back to Dashboard</a></p>
</body>
</html>""",
            
            "network_stats.html": """<!DOCTYPE html>
<html>
<head>
    <title>Network Statistics</title>
</head>
<body>
    <h1>Network Statistics</h1>
    <div id="stats">
        <h3>Load Balancer Status</h3>
        <p>Endpoint: <code>http://10.0.0.100:8000/</code></p>
        <p>CORS: Enabled (Load Balancer Only)</p>
        <p>MPD Access: <code>/video/bbb_30fps.mpd</code></p>
        
        <h3>Available Servers (Backend)</h3>
        <ul id="serverList">
            <li>Server 1: 10.0.0.101:8000 (No CORS)</li>
            <li>Server 2: 10.0.0.102:8000 (No CORS)</li>
            <li>Server 3: 10.0.0.103:8000 (No CORS)</li>
            <li>Server 4: 10.0.0.104:8000 (No CORS)</li>
            <li>Server 5: 10.0.0.105:8000 (No CORS)</li>
        </ul>
        
        <h3>Test Load Balancer Distribution</h3>
        <button onclick="testLoadBalancer()">Test Distribution (10 requests)</button>
        <div id="lbTests"></div>
    </div>
    <p><a href="/">Back to Dashboard</a></p>
    
    <script>
    async function testLoadBalancer() {
        const results = document.getElementById('lbTests');
        results.innerHTML = '<p>Testing load balancer distribution...</p>';
        
        const serverCounts = {};
        for(let i = 0; i < 10; i++) {
            try {
                const response = await fetch('/?test=' + i);
                const text = await response.text();
                // Server detection logic could be improved
                results.innerHTML += '<p>Request ' + (i+1) + ': Success</p>';
            } catch(e) {
                results.innerHTML += '<p>Request ' + (i+1) + ': Error - ' + e.message + '</p>';
            }
        }
    }
    </script>
</body>
</html>""",
            
            "dash.all.debug.js": "/* DASH.js library placeholder - Add actual DASH.js content here */"
        }
        
        for filename, content in files_to_create.items():
            filepath = os.path.join(dashboard_dir, filename)
            if not os.path.exists(filepath):
                with open(filepath, 'w') as f:
                    f.write(content)

    def start(self):
        """Start the network"""
        try:
            info('*** Building Y-network topology\n')
            self.build()
            
            info('*** Starting network\n')
            self.net.start()
            
            self.configure()
            
            info('*** Network details:\n')
            dumpNodeConnections(self.net.hosts)
            
            info('\n*** Testing connectivity\n')
            self.net.pingAll()
            
            self._test_cors_http()
            
            return self.net
            
        except Exception as e:
            info(f'*** Error starting network: {str(e)}\n')
            traceback.print_exc()
            return None
    
    def _test_cors_http(self):
        """Test CORS-enabled HTTP connectivity"""
        try:
            info('\n*** Testing CORS-enabled HTTP connections\n')
            h1 = self.net.get('h1')
            
            # Test basic connectivity to load balancer
            info('*** Testing load balancer connectivity\n')
            ping_result = h1.cmd('ping -c 1 10.0.0.100')
            if 'bytes from' in ping_result:
                info('*** Load balancer ping: OK\n')
            else:
                info('*** Load balancer ping: FAILED\n')
            
            # Test dashboard access
            info('*** Testing dashboard access\n')
            dashboard_result = h1.cmd('wget -q -O - http://10.0.0.100:8000/ --timeout=10 | head -5')
            if 'DASH' in dashboard_result:
                info('*** Dashboard access: OK\n')
            else:
                info('*** Dashboard access: Failed\n')
            
            # Test MPD file access through load balancer
            info('*** Testing MPD file access through load balancer\n')
            result = h1.cmd('wget -q -O - http://10.0.0.100:8000/video/bbb_30fps.mpd --timeout=10 | head -5')
            if 'MPD' in result or 'xml' in result:
                info('*** MPD file access: OK\n')
            else:
                info('*** MPD file access: Failed\n')
            
            # Test CORS headers - sadece bir tane olmalı
            info('*** Testing CORS headers (should be single)\n')
            cors_result = h1.cmd('curl -I http://10.0.0.100:8000/video/bbb_30fps.mpd 2>/dev/null | grep -i "access-control-allow-origin"')
            if cors_result.strip():
                info(f'*** CORS header: {cors_result.strip()}\n')
                if cors_result.count('*') == 1:
                    info('*** CORS header validation: OK (single origin)\n')
                else:
                    info('*** CORS header validation: WARNING (multiple origins)\n')
            else:
                info('*** CORS headers: Not found\n')
            
            # Test video segment access
            info('*** Testing video segment access\n')
            segment_result = h1.cmd('curl -I http://10.0.0.100:8000/video/bbb_30fps_480x270_600k/bbb_30fps_480x270_600k_0.m4v 2>/dev/null | head -5')
            if '200 OK' in segment_result:
                info('*** Video segment access: OK\n')
            else:
                info('*** Video segment access: Failed\n')
            
        except Exception as e:
            info(f'*** Error testing CORS HTTP: {str(e)}\n')
            traceback.print_exc()
    
    def cli(self):
        """Start the Mininet CLI"""
        if self.net:
            info('\n*** Running CLI\n')
            info('*** Access DASH content at: http://10.0.0.100:8000/\n')
            info('*** MPD file: http://10.0.0.100:8000/video/bbb_30fps.mpd\n')
            info('*** Test commands:\n')
            info('***   h1 curl -I http://10.0.0.100:8000/video/bbb_30fps.mpd\n')
            info('***   h1 curl -I http://10.0.0.100:8000/video/bbb_30fps_480x270_600k/bbb_30fps_480x270_600k_0.m4v\n')
            try:
                CLI(self.net)
            except Exception as e:
                info(f'*** Error in CLI: {str(e)}\n')
                traceback.print_exc()
    
    def stop(self):
        """Stop the network"""
        if self.net:
            info('\n*** Stopping network\n')
            if self.load_balancer:
                self.load_balancer.cmd('pkill -f "python3 /tmp/cors_load_balancer.py"')
            
            for i, server in enumerate(self.servers):
                server.cmd(f'pkill -f "python3 /tmp/simple_server_{i+1}.py"')
                
            self.net.stop()

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Start DASH video streaming network topology with CORS-enabled load balancing')
    parser.add_argument('--debug', action='store_true', help='Enable debug logging')
    parser.add_argument('--servers', type=int, default=3, help='Number of streaming servers (default: 3)')
    args = parser.parse_args()

    if args.debug:
        setLogLevel('debug')
    else:
        setLogLevel('info')

    info('*** Y-Network configured with CORS-enabled load balancer and multiple servers\n')
    network = VideoStreamingNetwork(server_count=args.servers)
    try:
        net = network.start()
        network.cli()
    except KeyboardInterrupt:
        info("\n*** Interrupted by user\n")
    except Exception as e:
        info(f"\n*** Error: {str(e)}\n")
        traceback.print_exc()
    finally:
        network.stop()