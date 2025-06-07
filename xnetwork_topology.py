#!/usr/bin/env python3

from mininet.net import Mininet
from mininet.node import RemoteController
from mininet.cli import CLI
from mininet.log import setLogLevel, info
from mininet.link import TCLink
from mininet.nodelib import NAT
import time
import os
import sys
import traceback
from mininet.util import dumpNodeConnections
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
        """Create network topology with load balancer"""
        try:
            # Create network with QoS support and remote controller
            self.net = Mininet(controller=RemoteController, link=TCLink, waitConnected=True)
            
            # Add controller
            info('*** Adding controller\n')
            self.net.addController('c0', ip=self.controller_ip, port=self.controller_port)
            
            # Add hosts
            info('*** Adding hosts\n')
            # Client hosts
            # //todo: 5 hosts for each CDN Server
            h1 = self.net.addHost('h1', ip='10.0.0.1/24')
            h2 = self.net.addHost('h2', ip='10.0.0.2/24')
            h3 = self.net.addHost('h3', ip='10.0.0.3/24')
            h4 = self.net.addHost('h3', ip='10.0.0.4/24')
            h5 = self.net.addHost('h3', ip='10.0.0.5/24')
            
            
            # Add load balancer
            info('*** Adding load balancer\n')
            self.load_balancer = self.net.addHost('lb', ip='10.0.0.100/24')
            
            # Add multiple video streaming servers (all on same subnet now)
            info(f'*** Adding {self.server_count} streaming servers\n')
            for i in range(1, self.server_count + 1):
                # Put all servers on same subnet as clients for simplicity
                server = self.net.addHost(f'server{i}', ip=f'10.0.0.10{i}/24')
                self.servers.append(server)
            
            # Add switches
             # //todo: 12 switches
            info('*** Adding switches\n')
            # Core switch (Core Layer)
            s1 = self.net.addSwitch('s1')
            
            # Distribution Layer
            s2 = self.net.addSwitch('s2')  
            s3 = self.net.addSwitch('s3')  
            s4 = self.net.addSwitch('s4')   
            s5 = self.net.addSwitch('s5')
            s6 = self.net.addSwitch('s6')
            s7 = self.net.addSwitch('s7')

            # Distribution Layer
            s8 = self.net.addSwitch('s8')
            s9 = self.net.addSwitch('s9')
            s10 = self.net.addSwitch('s10')
            s11 = self.net.addSwitch('s11')
            s12 = self.net.addSwitch('s12')

            # Add NAT for external access if enabled
            if self.nat_enabled:
                info('*** Adding NAT for external access\n')
                self.nat = self.net.addHost('nat', cls=NAT, ip='10.0.0.254/24', inNamespace=False)
            
            # Create links without bandwidth or delay restrictions
            info('*** Creating links\n')
            # Connect clients to their edge switch
            self.net.addLink(h1, s8)
            self.net.addLink(h2, s9)
            self.net.addLink(h3, s10)
            self.net.addLink(h4, s11)
            self.net.addLink(h5, s12)
            
            #todo: COMMENT LINES MAY BE CANCELLED
            # Connect load balancer to its switch
            #?self.net.addLink(self.load_balancer, s4)
            
            # Connect servers to server switch
            #?for server in self.servers:
            #?    self.net.addLink(server, s3)
            
            # Connect switches 
            self.net.addLink(s2, s1)  
            self.net.addLink(s3, s1)  
            self.net.addLink(s4, s2) 
            self.net.addLink(s4, s5) 
            self.net.addLink(s5, s2)
            self.net.addLink(s5, s3)
            self.net.addLink(s6, s3)
            self.net.addLink(s7, s3)
            self.net.addLink(s8, s4)
            self.net.addLink(s8, s9)
            self.net.addLink(s9, s5)
            self.net.addLink(s9, s10)
            self.net.addLink(s10, s5)
            self.net.addLink(s11, s6)
            self.net.addLink(s11, s12)
            self.net.addLink(s12, s6)
            self.net.addLink(s12, s7)  
            
            # Connect NAT to core switch if enabled
            if self.nat_enabled:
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
                    host.cmd('ip route add default via 10.0.0.254')
            
            if self.nat_enabled and self.nat:
                info('*** Configuring NAT\n')
                # Forward external port 8000 to load balancer:8000
                self.nat.cmd('iptables -t nat -F')  # Clear any existing rules
                self.nat.cmd('iptables -t nat -A PREROUTING -p tcp --dport 8000 -j DNAT --to-destination 10.0.0.100:8000')
                self.nat.cmd('iptables -t nat -A POSTROUTING -s 10.0.0.0/8 -j MASQUERADE')
                # Enable IP forwarding
                self.nat.cmd('echo 1 > /proc/sys/net/ipv4/ip_forward')
            
            # Create individual server configurations
            info('*** Setting up video files for streaming on each server\n')
            for i, server in enumerate(self.servers):
                server_num = i + 1  # Use correct server number (1-based)
                server_ip = f'10.0.0.10{server_num}'
                # Create a unique document root for each server
                server_doc_root = f'/tmp/server_www/s{server_num}' # e.g., /tmp/server_www/s1
                server.cmd(f'mkdir -p {server_doc_root}')
                # Symlink bbb_30fps into this unique root
                server.cmd(f'ln -sf /home/mininet/flowMeMaybe/bbb_30fps {server_doc_root}/bbb_30fps')
                
                # Link to the player, MPD path is relative to LB
                player_link = f'/simple_player.html?mpd=/bbb_30fps/bbb_30fps.mpd'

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
                
                # Write index.html to the server's unique document root
                # Use a temporary file then move to avoid issues with complex heredocs in cmd
                temp_html_path = f'/tmp/index_s{server_num}.html'
                server.cmd(f"echo '{server_id_content}' > {temp_html_path}")
                server.cmd(f"mv {temp_html_path} {server_doc_root}/index.html")
                
                # Kill any existing server on that port and start new one in the correct directory
                server.cmd(f'pkill -f "python3 -m http.server 8000.*{server_doc_root}" || true') # More specific pkill
                server.cmd(f'cd {server_doc_root} && python3 -m http.server 8000 &')
                info(f'*** Started HTTP server on server{server_num} in {server_doc_root} with unique identification\n')
            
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
            
            # Define static www root on LB and copy files
            lb_static_root = '/tmp/lb_static_www'
            self.load_balancer.cmd(f'mkdir -p {lb_static_root}')
            
            # Assuming network_topology.py is run from the project root where these HTML/JS files exist
            # Adjust path if necessary, e.g. /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/
            project_root_path = os.path.dirname(os.path.abspath(__file__)) 
            static_files_to_copy = [
                "dashboard/index.html", 
                "dashboard/simple_player.html", 
                "dashboard/enhanced_player.html", 
                "dashboard/network_stats.html",
                "dashboard/dash.all.debug.js" 
            ]
            for f_name in static_files_to_copy:
                src_path = os.path.join(project_root_path, f_name)
                # Check if file exists before attempting to copy
                if os.path.exists(src_path):
                     # Use a temporary name on lb then move, to avoid issues with self.load_balancer.cmd and paths
                    temp_dest_on_lb = f'/tmp/{f_name}_lb_temp_copy'
                    # First, write content to a temp file on lb host using echo to avoid complex scp logic from within Mininet node
                    # This is tricky for larger files. A better way would be to ensure these files are already on the lb node's image
                    # or use Mininet's support for mounting directories.
                    # For simplicity here, we'll assume `cp` works if paths are correct or use a placeholder.
                    # A more robust way:
                    # with open(src_path, 'r') as f_content_file:
                    #    content = f_content_file.read()
                    #    self.load_balancer.cmd(f"echo '{content}' > {os.path.join(lb_static_root, f_name)}") # This can fail with complex content
                    # Using direct copy command, assuming paths are resolvable or files are small enough for simple echo.
                    # This command is run *on the Mininet host*, not *on the lb node directly by this script's Python interpreter*.
                    # So, the source path must be accessible from where `sudo python3 network_topology.py` is run.
                    self.load_balancer.cmd(f'cp {src_path} {os.path.join(lb_static_root, f_name)}')
                    info(f'Copied {f_name} to {lb_static_root} on lb\n')
                else:
                    info(f'Warning: Static file {src_path} not found, not copied to lb.\n')


            server_list_str = ", ".join([f'"http://10.0.0.10{i+1}:8000"' for i in range(self.server_count)])

            balancer_script = f'''#!/usr/bin/env python3
import http.server
import socketserver
import urllib.request
import urllib.parse # For parsing query strings
import random
import threading
import time
import sys
import os # For file system operations

# Server addresses - dynamically generated
SERVERS = [{server_list_str}]
current_server = 0
server_lock = threading.Lock()

LB_STATIC_ROOT = "{lb_static_root}" # Static files root on LB
STATIC_FILES_MAP = {{
    "/": "index.html",
    "/index.html": "index.html",
    "/simple_player.html": "simple_player.html",
    "/enhanced_player.html": "enhanced_player.html",
    "/network_stats.html": "network_stats.html",
    "/dash.all.debug.js": "dash.all.debug.js"
}}
CONTENT_TYPES = {{
    ".html": "text/html",
    ".js": "application/javascript",
    ".css": "text/css", # Add if needed
    ".png": "image/png", # Add if needed
    ".jpg": "image/jpeg", # Add if needed
    ".ico": "image/x-icon" # Add if needed
}}

# Debug file for more detailed logging
DEBUG_FILE_PATH = "/tmp/loadbalancer_debug.log"
try:
    DEBUG_FILE = open(DEBUG_FILE_PATH, "w")
except IOError:
    DEBUG_FILE = sys.stderr # Fallback to stderr if file can't be opened
print(f"Load balancer starting. Servers: {{SERVERS}}. Static root: {{LB_STATIC_ROOT}}", file=DEBUG_FILE, flush=True)

class LoadBalancer(http.server.BaseHTTPRequestHandler):
    def get_content_type(self, filepath):
        name, ext = os.path.splitext(filepath)
        return CONTENT_TYPES.get(ext, "application/octet-stream")

    def serve_static_file(self, base_path):
        # Map "/" to "index.html"
        file_to_serve = STATIC_FILES_MAP.get(base_path)
        
        if file_to_serve:
            static_file_path = os.path.join(LB_STATIC_ROOT, file_to_serve)
            print(f"Attempting to serve static file: {{static_file_path}} for request {{base_path}}", file=DEBUG_FILE, flush=True)
            if os.path.exists(static_file_path) and os.path.isfile(static_file_path):
                try:
                    with open(static_file_path, 'rb') as f:
                        content = f.read()
                    self.send_response(200)
                    self.send_header("Content-type", self.get_content_type(static_file_path))
                    self.send_header("Content-length", str(len(content)))
                    self.end_headers()
                    self.wfile.write(content)
                    print(f"Successfully served static file: {{static_file_path}}", file=DEBUG_FILE, flush=True)
                    return True
                except Exception as e:
                    print(f"Error serving static file {{static_file_path}}: {{e}}", file=DEBUG_FILE, flush=True)
                    self.send_error(500, f"Error serving file: {{e}}")
                    return True # Handled
            else:
                print(f"Static file not found: {{static_file_path}}", file=DEBUG_FILE, flush=True)
                # Fall through to proxy or 404 if not proxying later
        return False # Not a known static file or not found, try proxying

    def do_GET(self):
        global current_server
        
        # Extract base path before query string
        parsed_path = urllib.parse.urlparse(self.path)
        base_request_path = parsed_path.path
        
        # Try to serve static file first
        if self.serve_static_file(base_request_path):
            return # Static file served or error sent

        # If not a static file, then proxy to backend
        print(f"Path {{base_request_path}} not static, attempting to proxy.", file=DEBUG_FILE, flush=True)
        with server_lock:
            server_idx = current_server
            if not SERVERS:
                self.send_error(503, "No backend servers available")
                print("Error: No backend servers configured.", file=DEBUG_FILE, flush=True)
                return
            target_backend_server = SERVERS[server_idx]
            current_server = (current_server + 1) % len(SERVERS)
            print(f"Proxying request {{self.path}} → Selected server {{server_idx+1}}: {{target_backend_server}}", file=DEBUG_FILE, flush=True)
        
        try:
            print(f"Forwarding proxied request to {{target_backend_server}}{{self.path}}", file=DEBUG_FILE, flush=True)
            headers = {{}}
            for header_name in ['User-Agent', 'Accept', 'Accept-Language', 'Referer']:
                if header_name in self.headers:
                    headers[header_name] = self.headers[header_name]

            request = urllib.request.Request(f"{{target_backend_server}}{{self.path}}", headers=headers)
            response = urllib.request.urlopen(request, timeout=10)
            
            self.send_response(response.getcode())
            for header_name, header_value in response.getheaders():
                self.send_header(header_name, header_value)
            self.end_headers()
            body = response.read()
            self.wfile.write(body)
            
            content_preview = body[:100].decode('utf-8', errors='replace')
            print(f"Proxied response from server {{server_idx+1}} ({{response.getcode()}}): {{content_preview}}...", file=DEBUG_FILE, flush=True)
            
        except urllib.error.HTTPError as e: # Specifically catch HTTP errors from backend
            error_msg = f"HTTPError proxying to {{target_backend_server}}{{self.path}}: {{e.code}} {{e.reason}}"
            print(error_msg, file=DEBUG_FILE, flush=True)
            # Forward the error code and message from the backend if possible
            self.send_error(e.code, f"{{e.reason}} (from backend server {{server_idx+1}})")
        except urllib.error.URLError as e:
            error_msg = f"URLError proxying to {{target_backend_server}}{{self.path}}: {{e}}"
            print(error_msg, file=DEBUG_FILE, flush=True)
            self.send_error(502, f"Bad Gateway: {{e.reason}}")
        except Exception as e:
            error_msg = f"General error proxying request {{self.path}} to {{target_backend_server}}: {{str(e)}} (Type: {{type(e).__name__}})"
            print(error_msg, file=DEBUG_FILE, flush=True)
            self.send_error(500, f"Internal Server Error: {{str(e)}}")
    
    def log_message(self, format, *args):
        print(f"Access: {{self.client_address[0]}} - {{format % args}}", file=DEBUG_FILE, flush=True)

print("Load balancer script attempting to start on port 8000", file=DEBUG_FILE, flush=True)
try:
    server = socketserver.ThreadingTCPServer(("", 8000), LoadBalancer)
    print("Load balancer successfully bound. Serving forever...", file=DEBUG_FILE, flush=True)
    server.serve_forever()
except Exception as e:
    print(f"Failed to start load balancer server: {{e}}", file=DEBUG_FILE, flush=True)
    sys.exit(1)
'''
            
            # Write the script to a file
            self.load_balancer.cmd('cat > /tmp/load_balancer.py << EOF\n%s\nEOF' % balancer_script)
            self.load_balancer.cmd('chmod +x /tmp/load_balancer.py')
            
            # Kill any existing load balancer processes
            self.load_balancer.cmd('pkill -f "/tmp/load_balancer.py" || true')
            
            # Start the load balancer and wait to ensure it starts
            self.load_balancer.cmd('python3 /tmp/load_balancer.py > /tmp/lb_stdout.log 2> /tmp/lb_stderr.log &')
            time.sleep(2)  # Give the load balancer time to start
            
            # Check if load balancer is running
            lb_pid = self.load_balancer.cmd('pgrep -f "python3 /tmp/load_balancer.py"').strip()
            if lb_pid:
                info(f'*** Python load balancer is running with PID: {lb_pid}\n')
                return True
            else:
                info('*** Warning: Load balancer might not be running\n')
                log_content = self.load_balancer.cmd('cat /tmp/lb_stderr.log')
                info(f'*** Load balancer error log: {log_content}\n')
                return False
                
        except Exception as e:
            info(f'*** Error configuring load balancer: {str(e)}\n')
            traceback.print_exc()
            return False

    def start(self):
        """Start the network"""
        try:
            if not self.net:
                info('*** Network not built yet, building now\n')
                self.build()
                
            info('*** Starting network\n')
            self.net.start()
            
            # Configure after network start
            self.configure()
            
            # Display network info
            info('*** Network details:\n')
            dumpNodeConnections(self.net.hosts)
            
            # Test basic connectivity
            info('\n*** Testing connectivity\n')
            self.net.pingAll(timeout='2')  # Shorter timeout for ping
            
            # Test HTTP connectivity to load balancer
            self._test_http()
            
            return self.net
        except Exception as e:
            info(f'*** Error starting network: {str(e)}\n')
            traceback.print_exc()
            if self.net:
                self.net.stop()
            sys.exit(1)
    
    def _test_http(self):
        """Test HTTP connectivity to the load balancer"""
        try:
            info('\n*** Testing HTTP connection to load balancer\n')
            h1 = self.net.get('h1')
            
            # Test direct connection to each server
            for i, server_node in enumerate(self.servers): # Renamed server to server_node to avoid conflict
                server_num = i + 1
                info(f'*** Testing direct HTTP connection to server{server_num}\n')
                # Check for the specific server ID string
                result = h1.cmd(f'wget -q -O - http://10.0.0.10{server_num}:8000/ --timeout=5 | grep "You are connected to Server {server_num}"')
                if result.strip():
                    info(f'*** Result from server{server_num}: Successfully connected and identified.\n')
                    info(f'*** Raw output snippet: {h1.cmd(f"wget -q -O - http://10.0.0.10{server_num}:8000/ --timeout=5 | head -n 10")}\n')
                else:
                    info(f'*** Result from server{server_num}: Failed to identify correctly. Output: {h1.cmd(f"wget -q -O - http://10.0.0.10{server_num}:8000/ --timeout=5")}\n')

            # Test load balancer multiple times to see distribution
            info('*** Testing basic HTTP connection to load balancer (3 requests)\n')
            for i in range(3):
                result = h1.cmd(f'wget -q -O - http://10.0.0.100:8000/?req={i} --timeout=5 | grep "You are connected to Server"')
                info(f'*** Result from load balancer (req {i}): {result.strip()}\n')
            
            # Show load balancer debug log
            info('*** Load balancer debug log (last 15 lines):\n')
            lb_log = self.load_balancer.cmd('cat /tmp/loadbalancer_debug.log | tail -n 15')
            info(f'{lb_log}\n')
            
            # Test MPD file access
            info('*** Testing MPD manifest access\n')
            result = h1.cmd('wget -q -O - http://10.0.0.100:8000/bbb_30fps/bbb_30fps.mpd --timeout=5 | head -n 3')
            if 'MPD' in result:
                info('*** MPD file accessible\n')
            else:
                info(f'*** MPD file access failed. Output snippet: {result}\n')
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
            # Stop HAProxy
            if self.load_balancer:
                self.load_balancer.cmd('pkill haproxy')
            
            # Stop HTTP servers
            for server in self.servers:
                server.cmd('pkill -f "python3 -m http.server 8000"')
                
            self.net.stop()

if __name__ == '__main__':
    # Parse command line arguments
    parser = argparse.ArgumentParser(description='Start DASH video streaming network topology with load balancing')
    parser.add_argument('--debug', action='store_true', help='Enable debug logging')
    parser.add_argument('--servers', type=int, default=3, help='Number of streaming servers (default: 3)')
    args = parser.parse_args()
    
    # Set log level
    if args.debug:
        setLogLevel('debug')
    else:
        setLogLevel('info')
    
    # Print configuration
    info('*** Network configured with load balancer and multiple servers\n')
    
    # Create and start network
    network = VideoStreamingNetwork(server_count=args.servers)
    
    try:
        net = network.start()
        # Important: The CLI must be called here
        network.cli()
    except KeyboardInterrupt:
        info("\n*** Interrupted by user\n")
    except Exception as e:
        info(f"\n*** Error: {str(e)}\n")
        traceback.print_exc()
    finally:
        # Clean up
        network.stop()