#!/bin/bash

echo "=== Fixing DASH Network Servers and Load Balancer (Direct Method) ==="
echo "NOTE: This script should be run from h1 in Mininet CLI: h1 sh ./fix_servers_direct.sh"

# Define server document roots
DOC_ROOT_BASE="/tmp/server_www"

# Fix Server 1, 2, 3
for i in 1 2 3; do
  SERVER_HOST="server$i"
  SERVER_IP="10.0.0.10$i"
  SERVER_DOC_ROOT="$DOC_ROOT_BASE/s$i"
  # MPD path relative to LB, to be proxied
  MPD_PATH_FOR_PLAYER="/bbb_30fps/bbb_30fps.mpd"
  PLAYER_LINK="/simple_player.html?mpd=$MPD_PATH_FOR_PLAYER"

  echo -e "\nFixing Server $i ($SERVER_HOST)..."
  # Create document root directory on the server host
  $SERVER_HOST bash -c "mkdir -p $SERVER_DOC_ROOT"
  # Create index.html in the server's document root
  $SERVER_HOST bash -c "cat > $SERVER_DOC_ROOT/index.html << EOF
<!DOCTYPE html>
<html>
<head>
    <title>Server $i</title>
    <style>
        body { font-family: Arial, sans-serif; text-align: center; margin-top: 50px; }
        h1 { color: #333; }
        .server-id { font-size: 24px; color: #0066cc; margin: 20px 0; }
    </style>
</head>
<body>
    <h1>DASH Streaming Server</h1>
    <div class=\"server-id\">You are connected to Server $i</div>
    <p>IP Address: $SERVER_IP</p>
    <p><a href=\"$PLAYER_LINK\">Access DASH Content via Player (LB Proxied)</a></p>
</body>
</html>
EOF"

  # Symlink video content
  $SERVER_HOST bash -c "ln -sf /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/bbb_30fps $SERVER_DOC_ROOT/bbb_30fps"

  # Restart HTTP service in the correct directory
  echo "Restarting HTTP service on $SERVER_HOST..."
  $SERVER_HOST bash -c "pkill -f \"python3 -m http.server 8000.*$SERVER_DOC_ROOT\" || true; cd $SERVER_DOC_ROOT && python3 -m http.server 8000 &"
done


# Fix load balancer
echo -e "\nFixing Load Balancer (lb)..."
# The load balancer script should be robust. We'll ensure it's correctly placed and restarted.
# The script content is similar to what network_topology.py sets up.
# For simplicity, we assume the load balancer script in /tmp/load_balancer.py (as set by network_topology.py) is the one to use.
# This fix script will primarily ensure it's restarted.
# If a different LB script is needed, define it here.

LB_SCRIPT_CONTENT='#!/usr/bin/env python3
import http.server
import socketserver
import urllib.request
import threading
import sys

# Server addresses
SERVERS = ["http://10.0.0.101:8000", "http://10.0.0.102:8000", "http://10.0.0.103:8000"]
current_server = 0
server_lock = threading.Lock()

DEBUG_FILE = sys.stderr # Or open("/tmp/lb_direct_fix.log", "w")

class LoadBalancer(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        global current_server
        with server_lock:
            server_idx = current_server
            if not SERVERS:
                self.send_error(503, "No backend servers")
                return
            server = SERVERS[server_idx]
            current_server = (current_server + 1) % len(SERVERS)
            print(f"Request {self.path} → Server {server_idx+1}: {server}", file=DEBUG_FILE, flush=True)
        try:
            req = urllib.request.Request(f"{server}{self.path}")
            for header_name in ["User-Agent", "Accept", "Accept-Language", "Referer"]:
                if header_name in self.headers:
                    req.add_header(header_name, self.headers[header_name])
            
            response = urllib.request.urlopen(req, timeout=10)
            self.send_response(response.getcode())
            for k, v in response.getheaders():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(response.read())
            print(f"Response from {server_idx+1} ({response.getcode()}) sent.", file=DEBUG_FILE, flush=True)
        except Exception as e:
            print(f"Error forwarding to {server}: {e}", file=DEBUG_FILE, flush=True)
            self.send_error(500, str(e))

if __name__ == "__main__":
    print("Load balancer (direct fix) starting on port 8000", file=DEBUG_FILE, flush=True)
    httpd = socketserver.ThreadingTCPServer(("", 8000), LoadBalancer)
    httpd.serve_forever()
'

lb bash -c "echo '${LB_SCRIPT_CONTENT}' > /tmp/lb_direct_fix.py"
lb bash -c "chmod +x /tmp/lb_direct_fix.py"
lb bash -c "pkill -f 'python3 /tmp/load_balancer.py' || true; pkill -f 'python3 /tmp/lb_direct_fix.py' || true"
lb bash -c "python3 /tmp/lb_direct_fix.py > /tmp/lb_direct_fix_stdout.log 2> /tmp/lb_direct_fix_stderr.log &"

echo "Waiting for services to restart..."
sleep 3 # Increased sleep

# Test setup
echo -e "\n=== Testing Fixed Setup (from h1) ==="
for i in 1 2 3; do
  echo "Server $i content:"
  h1 wget -q -O - http://10.0.0.10$i:8000/ | grep "You are connected to Server $i" || echo "Server $i identification FAILED"
done

echo -e "\nTesting load balancer round-robin (from h1):"
for i in 1 2 3 4 5 6; do
  echo "Request $i to LB:"
  h1 wget -q -O - http://10.0.0.100:8000/?req=$i | grep "You are connected to Server" || echo "LB Request $i FAILED or unknown server"
done

echo -e "\nFix script completed. You can now run: h1 python3 ./test_load_balancer.py"
