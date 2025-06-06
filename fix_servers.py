#!/usr/bin/env python3

import os
import time
import subprocess

def run_cmd(cmd):
    print(f"Running: {cmd}")
    # Use subprocess.run for better control if needed, os.system is simpler for this context
    return os.system(cmd)

def main():
    print("=== Fixing Servers and Load Balancer (Python Script Method) ===")
    
    # Define the HTML template
    # {0} is server number, {1} is server_ip, {2} is player_link
    html_template = '''<!DOCTYPE html>
<html>
<head>
    <title>Server {0}</title>
    <style>
        body {{ font-family: Arial, sans-serif; text-align: center; margin-top: 50px; }}
        h1 {{ color: #333; }}
        .server-id {{ font-size: 24px; color: #0066cc; margin: 20px 0; }}
    </style>
</head>
<body>
    <h1>DASH Streaming Server</h1>
    <div class="server-id">You are connected to Server {0}</div>
    <p>IP Address: {1}</p>
    <p><a href="{2}">Access DASH Content via Player (LB Proxied)</a></p>
</body>
</html>'''

    # Base document root for servers
    doc_root_base = "/tmp/server_www"

    # Fix each server
    for i in range(1, 4): # Assuming 3 servers
        server_host_name = f"server{i}"
        server_ip = f"10.0.0.10{i}"
        server_doc_root = f"{doc_root_base}/s{i}"
        
        mpd_path_for_player = "/bbb_30fps/bbb_30fps.mpd" # Relative to LB
        player_link = f"/simple_player.html?mpd={mpd_path_for_player}"
        
        print(f"Setting up Server {i} ({server_host_name}) in {server_doc_root}...")
        
        html_content = html_template.format(i, server_ip, player_link)
        
        # Create a temporary file on h1 (where this script runs)
        temp_html_on_h1 = f"/tmp/s{i}_index_via_py.html"
        with open(temp_html_on_h1, "w") as f:
            f.write(html_content)
        
        # Commands to be executed on the target server host
        # 1. Create directory
        run_cmd(f"{server_host_name} bash -c 'mkdir -p {server_doc_root}'")
        # 2. Copy the index.html file to the server (from h1 to serverX)
        # This requires h1 to be able to scp or similar, or use Mininet's file sharing if setup.
        # A simpler way is to echo the content directly, similar to the shell script.
        # For simplicity, this example assumes 'cat > file' redirection works via 'host cmd' from h1.
        run_cmd(f"{server_host_name} bash -c 'cat > {server_doc_root}/index.html' < {temp_html_on_h1}")
        # 3. Symlink video content
        run_cmd(f"{server_host_name} bash -c 'ln -sf /home/mininet/flowMeMaybe/bbb_30fps {server_doc_root}/bbb_30fps'")
        # 4. Restart the HTTP server
        run_cmd(f"{server_host_name} bash -c 'pkill -f \"python3 -m http.server 8000.*{server_doc_root}\" || true; cd {server_doc_root} && python3 -m http.server 8000 &'")
        # Clean up temp file on h1
        os.remove(temp_html_on_h1)

    # Create/Restart load balancer script (similar to fix_servers_direct.sh)
    print("Setting up/Restarting load balancer on host 'lb'...")
    lb_script_on_h1 = "/tmp/lb_via_py.py"
    # Using the same LB script content as in fix_servers_direct.sh for consistency
    lb_script_content='''#!/usr/bin/env python3
import http.server
import socketserver
import urllib.request
import threading
import sys

SERVERS = ["http://10.0.0.101:8000", "http://10.0.0.102:8000", "http://10.0.0.103:8000"]
current_server = 0
server_lock = threading.Lock()
DEBUG_FILE = sys.stderr

class LoadBalancer(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        global current_server
        with server_lock:
            server_idx = current_server
            if not SERVERS: self.send_error(503); return
            server = SERVERS[server_idx]
            current_server = (current_server + 1) % len(SERVERS)
            print(f"Request {self.path} → Server {server_idx+1}: {server}", file=DEBUG_FILE, flush=True)
        try:
            req = urllib.request.Request(f"{server}{self.path}")
            for hdr in ["User-Agent", "Accept", "Accept-Language", "Referer"]:
                if hdr in self.headers: req.add_header(hdr, self.headers[hdr])
            resp = urllib.request.urlopen(req, timeout=10)
            self.send_response(resp.getcode())
            for k, v in resp.getheaders(): self.send_header(k, v)
            self.end_headers()
            self.wfile.write(resp.read())
            print(f"Resp from {server_idx+1} ({resp.getcode()}) sent.", file=DEBUG_FILE, flush=True)
        except Exception as e:
            print(f"Error fwd to {server}: {e}", file=DEBUG_FILE, flush=True)
            self.send_error(500, str(e))

if __name__ == "__main__":
    print("LB (py fix) starting on port 8000", file=DEBUG_FILE, flush=True)
    httpd = socketserver.ThreadingTCPServer(("", 8000), LoadBalancer)
    httpd.serve_forever()
'''
    with open(lb_script_on_h1, "w") as f:
        f.write(lb_script_content)
    
    run_cmd(f"lb bash -c 'cat > /tmp/lb_via_py_on_lb.py' < {lb_script_on_h1}")
    run_cmd("lb bash -c 'chmod +x /tmp/lb_via_py_on_lb.py'")
    run_cmd("lb bash -c 'pkill -f \"python3 /tmp/load_balancer.py\" || true; pkill -f \"python3 /tmp/lb_via_py_on_lb.py\" || true; pkill -f \"python3 /tmp/lb_direct_fix.py\" || true'") # Kill all possible LB scripts
    run_cmd("lb bash -c 'python3 /tmp/lb_via_py_on_lb.py > /tmp/lb_via_py_stdout.log 2> /tmp/lb_via_py_stderr.log &'")
    os.remove(lb_script_on_h1)
    
    print("Waiting for services to start...")
    time.sleep(3) # Increased sleep
    
    # Test server connections (from h1)
    print("\n=== Testing Server Connections (Python Script Method) ===")
    for i in range(1, 4):
        print(f"Testing Server {i}:")
        # Use subprocess.run to capture output for verification
        result = subprocess.run(f"wget -q -O - http://10.0.0.10{i}:8000/ | grep 'You are connected to Server {i}'", shell=True, capture_output=True, text=True)
        if result.returncode == 0 and result.stdout.strip():
            print(f"Server {i} ID: Correctly identified.")
        else:
            print(f"Server {i} ID: FAILED or wrong identification. Grep output: '{result.stdout.strip()}'")
    
    # Test load balancer (from h1)
    print("\n=== Testing Load Balancer (Python Script Method) ===")
    for i in range(1, 7): # 6 requests
        result = subprocess.run(f"wget -q -O - http://10.0.0.100:8000/?req={i} | grep 'You are connected to Server'", shell=True, capture_output=True, text=True)
        if result.returncode == 0 and result.stdout.strip():
            print(f"Request {i}: {result.stdout.strip()}")
        else:
            print(f"Request {i}: FAILED or unknown server. Grep output: '{result.stdout.strip()}'")

    print("\n=== Python fix script completed successfully! ===")
    print("You can now run: h1 python3 ./test_load_balancer.py for a more detailed test.")

if __name__ == "__main__":
    main()
