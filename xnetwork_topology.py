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
            
            # Core switch
            s1 = self.net.addSwitch('s1')

            # Load balancer ve kendi switch'i
            self.load_balancer = self.net.addHost('lb', ip='10.0.0.100/24')
            s2 = self.net.addSwitch('s2')
            self.net.addLink(self.load_balancer, s2)
            self.net.addLink(s2, s1)

            # Servers ve kendi switch'leri
            server1 = self.net.addHost('server1', ip='10.0.0.101/24', mac='00:00:00:00:00:01')
            server2 = self.net.addHost('server2', ip='10.0.0.102/24', mac='00:00:00:00:00:02')
            server3 = self.net.addHost('server3', ip='10.0.0.103/24', mac='00:00:00:00:00:03')
            server4 = self.net.addHost('server4', ip='10.0.0.104/24', mac='00:00:00:00:00:04')
            server5 = self.net.addHost('server5', ip='10.0.0.105/24', mac='00:00:00:00:00:05')

            # Add servers to the list (only the ones we actually use)
            self.servers = [server1, server2, server3]
            if self.server_count > 3:
                self.servers.append(server4)
            if self.server_count > 4:
                self.servers.append(server5)

            s3 = self.net.addSwitch('s3')
            s4 = self.net.addSwitch('s4')
            s5 = self.net.addSwitch('s5')
            s6 = self.net.addSwitch('s6')
            s7 = self.net.addSwitch('s7')

            self.net.addLink(server1, s3)
            self.net.addLink(server2, s4)
            self.net.addLink(server3, s5)
            self.net.addLink(server4, s6)
            self.net.addLink(server5, s7)

            self.net.addLink(s3, s1)
            self.net.addLink(s4, s1)
            self.net.addLink(s5, s1)
            self.net.addLink(s6, s1)
            self.net.addLink(s7, s1)

            # Clients ve kendi switch'leri
            h1 = self.net.addHost('h1', ip='10.0.0.1/24')
            h2 = self.net.addHost('h2', ip='10.0.0.2/24')
            h3 = self.net.addHost('h3', ip='10.0.0.3/24')
            h4 = self.net.addHost('h4', ip='10.0.0.4/24')
            h5 = self.net.addHost('h5', ip='10.0.0.5/24')

            s8 = self.net.addSwitch('s8')
            s9 = self.net.addSwitch('s9')
            s10 = self.net.addSwitch('s10')
            s11 = self.net.addSwitch('s11')
            s12 = self.net.addSwitch('s12')

            self.net.addLink(h1, s8)
            self.net.addLink(h2, s9)
            self.net.addLink(h3, s10)
            self.net.addLink(h4, s11)
            self.net.addLink(h5, s12)

            self.net.addLink(s8, s1)
            self.net.addLink(s9, s1)
            self.net.addLink(s10, s1)
            self.net.addLink(s11, s1)
            self.net.addLink(s12, s1)

            # NAT (varsa)
            if self.nat_enabled:
                self.nat = self.net.addNAT('nat', ip='10.0.0.254/24')
                self.net.addLink(self.nat, s1)
                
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
            
            # Create individual server configurations
            info('*** Setting up video files for streaming on each server\n')
            for i, server in enumerate(self.servers):
                server_num = i + 1
                server_ip = f'10.0.0.10{server_num}'
                server_doc_root = f'/tmp/server_www/s{server_num}'
                server.cmd(f'mkdir -p {server_doc_root}/video') # Ensure the 'video' directory exists
                server.cmd(f'ln -sf /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/bbb_30fps/* {server_doc_root}/video/')

                player_link = f'/simple_player.html?mpd=/video/bbb_30fps/bbb_30fps.mpd'

                server_id_content = (
                    f'<!DOCTYPE html>\n'
                    f'<html>\n'
                    f'<head>\n'
                    f'    <title>Server {server_num}</title>\n'
                    f'    <style>\n'
                    f'        body {{ font-family: Arial, sans-serif; text-align: center; margin-top: 50px; }}\n'
                    f'        h1 {{ color: #333; }}\n'
                    f'        .server-id {{ font-size: 24px; color: #0066cc; margin: 20px 0; }}\n'
                    f'    </style>\n'
                    f'</head>\n'
                    f'<body>\n'
                    f'    <h1>DASH Streaming Server</h1>\n'
                    f'    <div class="server-id">You are connected to Server {server_num}</div>\n'
                    f'    <p>IP Address: {server_ip}</p>\n'
                    f'    <p><a href="{player_link}">Access DASH Content via Player (LB Proxied)</a></p>\n'
                    f'</body>\n'
                    f'</html>'
                )
                
                temp_html_path = f'/tmp/index_s{server_num}.html'
                server.cmd(f"echo '{server_id_content}' > {temp_html_path}")
                server.cmd(f"mv {temp_html_path} {server_doc_root}/index.html")
                
                # Start HTTP server
                server.cmd(f'pkill -f "python3 -m http.server 8000.*{server_doc_root}" || true')
                server.cmd(f'cd {server_doc_root} && python3 -m http.server 8000 &')
                info(f'*** HTTP server started on server{server_num} at {server_ip}:8000, serving from {server_doc_root}\n')
            
            # Configure load balancer
            info('*** Configuring load balancer\n')
            self._configure_load_balancer()
            
        except Exception as e:
            info(f'*** Error configuring network: {str(e)}\n')
            traceback.print_exc()

    def _configure_load_balancer(self):
        """Configure a Python-based load balancer that also serves static files."""
        try:
            info('*** Configuring Python-based load balancer with static file serving\n')
            
            # Create dashboard directory and files
            self._create_dashboard_files()
            
            lb_static_root = '/tmp/lb_static_www'
            self.load_balancer.cmd(f'mkdir -p {lb_static_root}')
            
            # Copy dashboard files to load balancer
            project_root_path = os.path.dirname(os.path.abspath(__file__))
            dashboard_files = [
                "index.html", 
                "simple_player.html", 
                "enhanced_player.html", 
                "network_stats.html",
                "dash.all.debug.js"
            ]
            
            for f_name in dashboard_files:
                src_path = os.path.join(project_root_path, "dashboard", f_name)
                if os.path.exists(src_path):
                    self.load_balancer.cmd(f'cp {src_path} {os.path.join(lb_static_root, f_name)}')
                    info(f'Copied {f_name} to {lb_static_root} on lb\n')
                else:
                    info(f'Warning: Dashboard file {src_path} not found\n')

            server_list_str = ", ".join([f'"http://10.0.0.10{i+1}:8000"' for i in range(self.server_count)])

            balancer_script = f'''#!/usr/bin/env python3
import http.server
import socketserver
import urllib.request
import urllib.parse
import threading
import time
import sys
import os

# Server addresses - dynamically generated
SERVERS = [{server_list_str}]
current_server = 0
server_lock = threading.Lock()

LB_STATIC_ROOT = "{lb_static_root}"
# Only serve dashboard files for specific paths, NOT root path
STATIC_FILES_MAP = {{
    "/dashboard": "index.html",
    "/dashboard/": "index.html",
    "/dashboard/index.html": "index.html",
    "/simple_player.html": "simple_player.html",
    "/enhanced_player.html": "enhanced_player.html",
    "/network_stats.html": "network_stats.html",
    "/dash.all.debug.js": "dash.all.debug.js"
}}
CONTENT_TYPES = {{
    ".html": "text/html",
    ".js": "application/javascript",
    ".css": "text/css",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".ico": "image/x-icon"
}}

DEBUG_FILE_PATH = "/tmp/loadbalancer_debug.log"
try:
    DEBUG_FILE = open(DEBUG_FILE_PATH, "w")
except IOError:
    DEBUG_FILE = sys.stderr

print(f"Load balancer starting. Servers: {{SERVERS}}. Static root: {{LB_STATIC_ROOT}}", file=DEBUG_FILE, flush=True)

class LoadBalancer(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        print(f"Access: {{self.client_address[0]}} - {{format % args}}", file=DEBUG_FILE, flush=True)

    def do_GET(self):
        global current_server
        path = self.path
        
        parsed_url = urllib.parse.urlparse(path)
        base_path = parsed_url.path
        
        # Check if this is a request for a specific dashboard file
        if base_path in STATIC_FILES_MAP:
            try:
                file_name = STATIC_FILES_MAP[base_path]
                file_path = os.path.join(LB_STATIC_ROOT, file_name)
                print(f"Serving dashboard file: {{file_path}} for request {{path}}", file=DEBUG_FILE, flush=True)
                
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
                    print(f"Successfully served dashboard file: {{file_path}}", file=DEBUG_FILE, flush=True)
                    return
                else:
                    print(f"Dashboard file not found: {{file_path}}", file=DEBUG_FILE, flush=True)
            except Exception as e:
                print(f"Error serving dashboard file {{file_path}}: {{e}}", file=DEBUG_FILE, flush=True)
        
        # For all other requests (including root "/"), proxy to backend server
        print(f"Proxying request {{path}} to backend server", file=DEBUG_FILE, flush=True)
        
        with server_lock:
            server_url = SERVERS[current_server]
            current_server = (current_server + 1) % len(SERVERS)
            print(f"Selected server {{current_server}} (was {{(current_server-1) % len(SERVERS)}}): {{server_url}}", file=DEBUG_FILE, flush=True)
        
        try:
            req_url = f"{{server_url}}{{path}}"
            print(f"Full request URL: {{req_url}}", file=DEBUG_FILE, flush=True)
            
            req = urllib.request.Request(req_url)
            for header_name in ["User-Agent", "Accept", "Accept-Language", "Accept-Encoding"]:
                if header_name in self.headers:
                    req.add_header(header_name, self.headers[header_name])
            
            response = urllib.request.urlopen(req, timeout=10)
            
            self.send_response(response.getcode())
            for header, value in response.getheaders():
                if header.lower() not in ['connection', 'transfer-encoding']:
                    self.send_header(header, value)
            self.end_headers()
            response_data = response.read()
            self.wfile.write(response_data)
            
            # Log which server responded
            response_preview = response_data[:200].decode('utf-8', errors='replace')
            print(f"Successfully proxied request to {{server_url}} - Response preview: {{response_preview[:100]}}...", file=DEBUG_FILE, flush=True)
            
        except Exception as e:
            print(f"Error proxying to {{server_url}}: {{e}}", file=DEBUG_FILE, flush=True)
            self.send_response(500)
            self.send_header('Content-type', 'text/plain')
            self.end_headers()
            self.wfile.write(f"Load balancer error: {{str(e)}}".encode())

print("Load balancer script attempting to start on port 8000", file=DEBUG_FILE, flush=True)
try:
    server = socketserver.ThreadingTCPServer(("", 8000), LoadBalancer)
    print("Load balancer successfully bound. Serving forever...", file=DEBUG_FILE, flush=True)
    server.serve_forever()
except Exception as e:
    print(f"Failed to start load balancer server: {{e}}", file=DEBUG_FILE, flush=True)
    sys.exit(1)
'''
            
            # Write and start the load balancer script
            self.load_balancer.cmd('cat > /tmp/load_balancer.py << EOF\n%s\nEOF' % balancer_script)
            self.load_balancer.cmd('chmod +x /tmp/load_balancer.py')
            self.load_balancer.cmd('pkill -f "python3 /tmp/load_balancer.py" || true')
            self.load_balancer.cmd('python3 /tmp/load_balancer.py > /tmp/lb_stdout.log 2> /tmp/lb_stderr.log &')
            time.sleep(2)
            
            pid_result = self.load_balancer.cmd('pgrep -f "python3 /tmp/load_balancer.py"')
            if pid_result.strip():
                info(f'*** Python load balancer is running with PID: {pid_result.strip()}\n')
            else:
                info('*** Warning: Load balancer may not be running properly\n')
                
        except Exception as e:
            info(f'*** Error configuring load balancer: {str(e)}\n')
            traceback.print_exc()

    def _create_dashboard_files(self):
        """Create dashboard directory and basic HTML files"""
        dashboard_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dashboard")
        os.makedirs(dashboard_dir, exist_ok=True)
        
        # Create basic dashboard files if they don't exist
        files_to_create = {
            "index.html": """<!DOCTYPE html>
<html><head><title>DASH Streaming Dashboard</title></head>
<body><h1>DASH Video Streaming Network</h1>
<p><a href="/simple_player.html">Simple Player</a></p>
<p><a href="/enhanced_player.html">Enhanced Player</a></p>
<p><a href="/network_stats.html">Network Statistics</a></p>
</body></html>""",
            "simple_player.html": """<!DOCTYPE html>
<html><head><title>Simple DASH Player</title></head>
<body><h1>Simple DASH Player</h1>
<video controls width="640" height="360"></video>
<script>/* Basic player implementation */</script>
</body></html>""",
            "enhanced_player.html": """<!DOCTYPE html>
<html><head><title>Enhanced DASH Player</title></head>
<body><h1>Enhanced DASH Player</h1>
<video controls width="640" height="360"></video>
<div id="stats">Loading...</div>
</body></html>""",
            "network_stats.html": """<!DOCTYPE html>
<html><head><title>Network Statistics</title></head>
<body><h1>Network Statistics</h1>
<div id="stats">Network monitoring dashboard</div>
</body></html>""",
            "dash.all.debug.js": "/* DASH.js placeholder */"
        }
        
        for filename, content in files_to_create.items():
            filepath = os.path.join(dashboard_dir, filename)
            if not os.path.exists(filepath):
                with open(filepath, 'w') as f:
                    f.write(content)

    def start(self):
        """Start the network"""
        try:
            info('*** Building network\n')
            self.build()
            
            info('*** Starting network\n')
            self.net.start()
            
            self.configure()
            
            info('*** Network details:\n')
            dumpNodeConnections(self.net.hosts)
            
            info('\n*** Testing connectivity\n')
            self.net.pingAll()
            
            self._test_http()
            
            return self.net
            
        except Exception as e:
            info(f'*** Error starting network: {str(e)}\n')
            traceback.print_exc()
            return None
    
    def _test_http(self):
        """Test HTTP connectivity to servers and load balancer"""
        try:
            info('\n*** Testing HTTP connections\n')
            h1 = self.net.get('h1')
            
            # Test direct connections to servers
            for i, server_node in enumerate(self.servers):
                server_num = i + 1
                info(f'*** Testing server{server_num}\n')
                result = h1.cmd(f'wget -q -O - http://10.0.0.10{server_num}:8000/ --timeout=5 | grep "You are connected to Server {server_num}"')
                if result.strip():
                    info(f'*** Server{server_num}: OK\n')
                else:
                    info(f'*** Server{server_num}: Failed\n')

            # Test load balancer
            info('*** Testing load balancer (3 requests)\n')
            for i in range(3):
                result = h1.cmd(f'wget -q -O - http://10.0.0.100:8000/?req={i} --timeout=5 | grep "You are connected to Server"')
                info(f'*** LB request {i}: {result.strip()}\n')
            
            # Show debug log
            info('*** Load balancer debug log:\n')
            lb_log = self.load_balancer.cmd('cat /tmp/loadbalancer_debug.log | tail -n 10')
            info(f'{lb_log}\n')
            
        except Exception as e:
            info(f'*** Error testing HTTP: {str(e)}\n')
            traceback.print_exc()
    
    def cli(self):
        """Start the Mininet CLI"""
        if self.net:
            info('\n*** Running CLI\n')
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
                self.load_balancer.cmd('pkill -f "python3 /tmp/load_balancer.py"')
            
            for server in self.servers:
                server.cmd('pkill -f "python3 -m http.server 8000"')
                
            self.net.stop()

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Start DASH video streaming network topology with load balancing')
    parser.add_argument('--debug', action='store_true', help='Enable debug logging')
    parser.add_argument('--servers', type=int, default=3, help='Number of streaming servers (default: 3)')
    args = parser.parse_args()

    if args.debug:
        setLogLevel('debug')
    else:
        setLogLevel('info')

    info('*** Network configured with load balancer and multiple servers\n')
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