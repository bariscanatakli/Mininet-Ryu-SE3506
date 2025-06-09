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
import subprocess
import json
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

    # ... diğer kodlar aynı ...
   # ...existing code...

   # ...existing code...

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

            # CORS-enabled load balancer script with HEAD support and proper Content-Type override
            #?----
            
           
            # load_balancer.py'nin dosya yolu (aynı dizinde varsayıyorum)
            load_balancer_script_path = './load_balancer.py'

            # Debug log dosyasının yolu (isteğe bağlı, load_balancer.py içinde ayarlanacak)
            load_balancer_debug_log_path = "/tmp/loadbalancer_debug.log"

            # Scriptin çalıştırılabilir olduğundan emin olalım (Linux/macOS için)
            if os.path.exists(load_balancer_script_path):
                # Eğer komut satırı ile 'python3' kullanarak çalıştırıyorsanız bu chmod gerekli olmayabilir
                # Ancak doğrudan "./load_balancer.py" şeklinde çalıştırmak isterseniz gerekli olur.
                os.chmod(load_balancer_script_path, 0o755) # Okuma, yazma, çalıştırma izni
            else:
                print(f"Hata: {load_balancer_script_path} bulunamadı! Lütfen dosyanın varlığını kontrol edin.")
                exit(1)

            # Balancer'ı ayrı bir işlem olarak başlatma fonksiyonu
            def start_load_balancer():
                print('*** Harici load balancer betiği başlatılıyor\n')
                
                # Python listesini JSON string'ine dönüştürün
                # Eğer server_list_str zaten JSON string ise bu adımı atlayın.
                # Örnek: server_list_json_argument = json.dumps(actual_server_list)
                # Burada server_list_str zaten string olduğu için direkt kullanabiliriz.
                server_list_json_argument = server_list_str 

                try:
                    # subprocess.Popen ile betiği arka planda başlat
                    # stdout ve stderr'i /dev/null'a yönlendirmek, ana terminali temiz tutar.
                    # Load balancer kendi debug dosyasına yazacaktır.
                    process = subprocess.Popen(
                        ['python3', load_balancer_script_path, server_list_json_argument, lb_static_root, load_balancer_debug_log_path],
                        stdout=subprocess.DEVNULL, # Standart çıktıyı /dev/null'a yönlendir
                        stderr=subprocess.DEVNULL, # Hata çıktısını /dev/null'a yönlendir
                        preexec_fn=os.setsid # İşlemi bağımsız bir oturumda başlat, Mininet kapanınca da çalışmaya devam etsin
                    )
                    print(f"Load balancer işlemi başlatıldı (PID: {process.pid}). Loglar için: {load_balancer_debug_log_path}\n")
                    return process # İşlem objesini döndür, daha sonra sonlandırmak için kullanılabilir
                except FileNotFoundError:
                    print(f"Hata: 'python3' komutu bulunamadı veya {load_balancer_script_path} dosyası mevcut değil.")
                    return None
                except Exception as e:
                    print(f"Load balancer başlatılırken bir hata oluştu: {e}")
                    return None


            

            #?----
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

# ...existing code...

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
<h2>Test CORS and Content-Type:</h2>
<button onclick="testHeaders()">Test Headers</button>
<div id="headerResults"></div>
<script>
async function testHeaders() {
    const results = document.getElementById('headerResults');
    results.innerHTML = '<p>Testing headers...</p>';
    
    try {
        const response = await fetch('/video/bbb_30fps.mpd');
        const headers = [];
        for (let [key, value] of response.headers.entries()) {
            headers.push(key + ': ' + value);
        }
        const contentType = response.headers.get('content-type');
        const cors = response.headers.get('access-control-allow-origin');
        
        results.innerHTML = '<h3>Response Headers:</h3>' +
                           '<p><strong>Content-Type:</strong> ' + (contentType || 'Not found') + 
                           (contentType === 'application/dash+xml' ? ' ✅ Correct!' : ' ❌ Should be application/dash+xml') + '</p>' +
                           '<p><strong>CORS:</strong> ' + (cors || 'Not found') + 
                           (cors === '*' ? ' ✅ Enabled!' : ' ❌ Not properly set') + '</p>' +
                           '<h4>All Headers:</h4><pre>' + headers.join('\\n') + '</pre>';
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
    <script src="https://cdn.dashjs.org/latest/dash.all.min.js"></script>
</head>
<body>
    <h1>Simple DASH Player (Load Balanced with CORS)</h1>
    <video id="videoPlayer" controls width="640" height="360"></video>
    <p>MPD URL: <code>/video/bbb_30fps.mpd</code> (Load Balanced)</p>
    <p><a href="/">Back to Dashboard</a></p>
    
    <h3>Player Controls:</h3>
    <button onclick="loadVideo()">Load Video</button>
    <button onclick="testHeaders()">Test Headers</button>
    <div id="testResult"></div>
    
    <script>
    let player = null;
    
    function loadVideo() {
        try {
            if (player) {
                player.destroy();
            }
            player = dashjs.MediaPlayer().create();
            const video = document.getElementById('videoPlayer');
            const mpd_url = '/video/bbb_30fps.mpd';
            
            player.initialize(video, mpd_url, true);
            
            // Add event listeners
            player.on(dashjs.MediaPlayer.events.STREAM_INITIALIZED, function() {
                document.getElementById('testResult').innerHTML += '<p>✅ Stream initialized successfully!</p>';
            });
            
            player.on(dashjs.MediaPlayer.events.ERROR, function(e) {
                document.getElementById('testResult').innerHTML += '<p>❌ Player error: ' + JSON.stringify(e) + '</p>';
            });
            
            document.getElementById('testResult').innerHTML = '<p>🔄 Loading video...</p>';
            
        } catch(e) {
            document.getElementById('testResult').innerHTML = '<p>❌ Error: ' + e.message + '</p>';
        }
    }
    
    async function testHeaders() {
        const result = document.getElementById('testResult');
        try {
            const response = await fetch('/video/bbb_30fps.mpd');
            const contentType = response.headers.get('content-type');
            const cors = response.headers.get('access-control-allow-origin');
            
            result.innerHTML = '<h4>Header Test Results:</h4>' +
                              '<p><strong>Status:</strong> ' + response.status + ' ' + response.statusText + '</p>' +
                              '<p><strong>Content-Type:</strong> ' + (contentType || 'Not found') + 
                              (contentType === 'application/dash+xml' ? ' ✅' : ' ❌') + '</p>' +
                              '<p><strong>CORS:</strong> ' + (cors || 'Not found') + 
                              (cors === '*' ? ' ✅' : ' ❌') + '</p>';
                              
            if (contentType === 'application/dash+xml' && cors === '*') {
                result.innerHTML += '<p>✅ All headers are correct! Try loading the video.</p>';
            } else {
                result.innerHTML += '<p>❌ Headers need fixing before video will work.</p>';
            }
        } catch(e) {
            result.innerHTML = '<p>❌ Error: ' + e.message + '</p>';
        }
    }
    </script>
</body>
</html>""",
            
            "enhanced_player.html": """<!DOCTYPE html>
<html>
<head>
    <title>Enhanced DASH Player</title>
    <script src="https://cdn.dashjs.org/latest/dash.all.min.js"></script>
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
        <p>Content-Type: <span id="contentType">Checking...</span></p>
    </div>
    <p><a href="/">Back to Dashboard</a></p>
    
    <script>
    let player = dashjs.MediaPlayer().create();
    const video = document.getElementById('videoPlayer');
    const mpd_url = '/video/bbb_30fps.mpd';
    
    // Test headers first
    fetch(mpd_url)
        .then(response => {
            const contentType = response.headers.get('content-type');
            document.getElementById('contentType').textContent = contentType || 'Not found';
            
            if (contentType === 'application/dash+xml') {
                // Initialize player
                player.initialize(video, mpd_url, true);
                document.getElementById('status').textContent = 'Loading...';
                
                player.on(dashjs.MediaPlayer.events.STREAM_INITIALIZED, function() {
                    document.getElementById('status').textContent = 'Ready to play';
                });
                
                player.on(dashjs.MediaPlayer.events.ERROR, function(e) {
                    document.getElementById('status').textContent = 'Error: ' + e.error;
                });
            } else {
                document.getElementById('status').textContent = 'Wrong Content-Type';
            }
        })
        .catch(e => {
            document.getElementById('status').textContent = 'Network Error';
            document.getElementById('contentType').textContent = 'Error: ' + e.message;
        });
    </script>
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
        <p>CORS: Enabled (Load Balancer)</p>
        <p>Content-Type Override: Yes</p>
        <p>MPD Access: <code>/video/bbb_30fps.mpd</code></p>
        
        <h3>Available Servers (Backend)</h3>
        <ul id="serverList">
            <li>Server 1: 10.0.0.101:8000 (Simple HTTP)</li>
            <li>Server 2: 10.0.0.102:8000 (Simple HTTP)</li>
            <li>Server 3: 10.0.0.103:8000 (Simple HTTP)</li>
            <li>Server 4: 10.0.0.104:8000 (Simple HTTP)</li>
            <li>Server 5: 10.0.0.105:8000 (Simple HTTP)</li>
        </ul>
        
        <h3>Header Validation</h3>
        <button onclick="validateHeaders()">Validate DASH Headers</button>
        <div id="validationResults"></div>
    </div>
    <p><a href="/">Back to Dashboard</a></p>
    
    <script>
    async function validateHeaders() {
        const results = document.getElementById('validationResults');
        results.innerHTML = '<p>Validating headers...</p>';
        
        try {
            // Test MPD file
            const mpdResponse = await fetch('/video/bbb_30fps.mpd');
            const mpdContentType = mpdResponse.headers.get('content-type');
            const mpdCors = mpdResponse.headers.get('access-control-allow-origin');
            
            // Test video segment
            const segmentResponse = await fetch('/video/bbb_30fps_480x270_600k/bbb_30fps_480x270_600k_0.m4v');
            const segmentContentType = segmentResponse.headers.get('content-type');
            const segmentCors = segmentResponse.headers.get('access-control-allow-origin');
            
            results.innerHTML = '<h4>Validation Results:</h4>' +
                               '<table border="1" style="border-collapse: collapse;">' +
                               '<tr><th>File Type</th><th>Content-Type</th><th>Expected</th><th>CORS</th><th>Status</th></tr>' +
                               '<tr><td>MPD</td><td>' + (mpdContentType || 'None') + '</td><td>application/dash+xml</td><td>' + (mpdCors || 'None') + '</td><td>' + 
                               (mpdContentType === 'application/dash+xml' && mpdCors === '*' ? '✅ OK' : '❌ Failed') + '</td></tr>' +
                               '<tr><td>Video Segment</td><td>' + (segmentContentType || 'None') + '</td><td>video/mp4</td><td>' + (segmentCors || 'None') + '</td><td>' + 
                               (segmentContentType === 'video/mp4' && segmentCors === '*' ? '✅ OK' : '❌ Failed') + '</td></tr>' +
                               '</table>';
                               
        } catch(e) {
            results.innerHTML = '<p>❌ Error during validation: ' + e.message + '</p>';
        }
    }
    </script>
</body>
</html>""",
            
            "dash.all.debug.js": "/* DASH.js library placeholder - Use CDN version in HTML files */"
        }
        
        for filename, content in files_to_create.items():
            filepath = os.path.join(dashboard_dir, filename)
            if not os.path.exists(filepath):
                with open(filepath, 'w') as f:
                    f.write(content)

# ...existing code...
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
    #todo: parametre olarak scripti verebiliriz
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