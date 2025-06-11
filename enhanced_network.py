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
import subprocess

class EnhancedStreamingNetwork:
    """Geliştirilmiş video streaming ağ topolojisi"""

    def __init__(self, controller_ip='127.0.0.1', controller_port=6653, nat_enabled=True, server_count=5):
        self.controller_ip = controller_ip
        self.controller_port = controller_port
        self.nat_enabled = nat_enabled
        self.net = None
        self.servers = []
        self.load_balancer = None
        self.nat = None
        self.server_count = min(5, max(1, server_count))  # En az 1, en fazla 5 sunucu
        self.project_root = '/home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506'

        # Check if controller port is open before proceeding
        self._check_controller_connection(controller_ip, controller_port)
    
    def _check_controller_connection(self, ip, port):
        """Check if we can connect to the controller"""
        import socket
        try:
            info(f'*** Testing connection to controller at {ip}:{port}...\n')
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(3)
            s.connect((ip, port))
            s.close()
            info('*** Controller connection verified\n')
        except Exception as e:
            info(f'*** WARNING: Cannot connect to controller at {ip}:{port}: {str(e)}\n')
            info('*** Make sure the Ryu controller is running before starting the network\n')
            info('*** You can start it with: ryu-manager --observe-links streaming_controller.py\n')
            # Don't exit here, just warn the user

    @staticmethod
    def cleanup():
        """Clean up any existing Mininet resources and interfaces"""
        info('*** Cleaning up any previous Mininet instances and interfaces\n')
        
        # Stop any running Mininet instances
        os.system('sudo mn -c > /dev/null 2>&1')
        
        # Find and delete any lingering veth interfaces
        info('*** Cleaning up old veth interfaces\n')
        try:
            # Get list of interfaces that start with 's' or 'h' (switch/host interfaces from Mininet)
            cmd = "ip link show | grep -o '[s,h][0-9]-eth[0-9]\\+' | cut -d' ' -f2"
            interfaces = subprocess.check_output(cmd, shell=True, stderr=subprocess.STDOUT)
            interfaces = interfaces.decode('utf-8').strip().split('\n')
            
            # Remove each interface
            for intf in interfaces:
                if intf:  # Skip empty strings
                    os.system(f'ip link delete {intf} 2>/dev/null')
            
            # Additional cleanup for OVS
            os.system('sudo pkill -f "ovs-testcontroller" > /dev/null 2>&1')
            os.system('sudo killall ovsdb-server > /dev/null 2>&1')
            os.system('sudo killall ovs-vswitchd > /dev/null 2>&1')
        except subprocess.CalledProcessError:
            info('*** No lingering interfaces found\n')
        except Exception as e:
            info(f'*** Warning: Error during interface cleanup: {str(e)}\n')
        
        # Give system time to remove interfaces
        time.sleep(1)
    
    def build(self):
        """Ağ topolojisini oluştur"""
        try:
            info('*** Building enhanced Y-network topology\n')
            
            # First verify OVS is running
            if os.system('sudo ovs-vsctl show > /dev/null 2>&1') != 0:
                info('*** Restarting Open vSwitch service\n')
                if os.system('sudo service openvswitch-switch restart > /dev/null 2>&1') != 0:
                    info('*** Error: Failed to restart Open vSwitch service\n')
                    info('*** Try running: sudo /etc/init.d/openvswitch-switch restart\n')
                    sys.exit(1)
                time.sleep(2)
            
            # Create the network with the configured controller
            self.net = Mininet(controller=RemoteController, link=TCLink, waitConnected=True)
            
            # Add controller with a timeout
            info('*** Adding controller\n')
            c0 = self.net.addController('c0', ip=self.controller_ip, port=self.controller_port)
            
            # Ana switch yapısını oluştur
            s1 = self.net.addSwitch('s1')  # Core switch
            s2 = self.net.addSwitch('s2')  # Load balancer switch
            s3 = self.net.addSwitch('s3')  # Client distribution switch
            s4 = self.net.addSwitch('s4')  # Server distribution switch

            # Client ve server edge switchleri
            client_switches = []
            for i in range(3):  # 3 client switch
                client_switches.append(self.net.addSwitch(f's{5+i}'))
            
            server_switches = []
            for i in range(self.server_count):  # Server sayısı kadar switch
                server_switches.append(self.net.addSwitch(f's{8+i}'))

            # Ana bağlantıları kur - with retries for error handling
            self._add_link_with_retry(s1, s2, "Core - Load balancer")  
            self._add_link_with_retry(s1, s3, "Core - Client distribution")
            self._add_link_with_retry(s1, s4, "Core - Server distribution")
            
            # Client dağıtım bağlantıları
            for i, switch in enumerate(client_switches):
                self._add_link_with_retry(s3, switch, f"Client distribution - Client switch {i+1}")
            
            # Server dağıtım bağlantıları
            for i, switch in enumerate(server_switches):
                self._add_link_with_retry(s4, switch, f"Server distribution - Server switch {i+1}")

            # Load balancer
            info('*** Adding load balancer\n')
            self.load_balancer = self.net.addHost('lb', ip='10.0.0.100/24')
            self._add_link_with_retry(self.load_balancer, s2, "Load balancer - Switch")

            # Sunucular
            info(f'*** Adding {self.server_count} streaming servers\n')
            self.servers = []
            for i in range(self.server_count):
                server = self.net.addHost(f'server{i+1}', 
                                          ip=f'10.0.0.10{i+1}/24',
                                          mac=f'00:00:00:00:00:0{i+1}')
                self.servers.append(server)
                self._add_link_with_retry(server, server_switches[i], f"Server {i+1} - Switch")

            # İstemciler
            info('*** Adding clients\n')
            clients = []
            for i in range(5):  # 5 client
                client = self.net.addHost(f'h{i+1}', ip=f'10.0.0.{i+1}/24')
                clients.append(client)
            
            # Clientleri switchlere dağıt
            for i, client in enumerate(clients):
                switch_index = i % len(client_switches)
                self._add_link_with_retry(client, client_switches[switch_index], f"Client {i+1} - Switch")

            # NAT (İnternet erişimi için)
            if self.nat_enabled:
                info('*** Adding NAT\n')
                self.nat = self.net.addNAT('nat', ip='10.0.0.254/24')
                self._add_link_with_retry(self.nat, s1, "NAT - Core switch")
            
            info('*** Network topology built successfully\n')
                
        except Exception as e:
            info(f'*** Error building network: {str(e)}\n')
            traceback.print_exc()
            sys.exit(1)
    
    def _add_link_with_retry(self, node1, node2, description, max_retries=3):
        """Add a link with retry mechanism"""
        for attempt in range(1, max_retries + 1):
            try:
                self.net.addLink(node1, node2)
                if attempt > 1:
                    info(f'*** Successfully added link {description} on attempt {attempt}\n')
                break
            except Exception as e:
                if attempt == max_retries:
                    raise Exception(f"Failed to add link {description} after {max_retries} attempts: {str(e)}")
                info(f'*** Attempt {attempt} to add link {description} failed, retrying...\n')
                time.sleep(1)  # Short delay before retry
    
    def configure(self):
        """Ağdaki bileşenleri yapılandır"""
        try:
            # Default route ayarları
            info('*** Setting default routes\n')
            for host in self.net.hosts:
                if host.name != 'nat':
                    host.cmd('route add default gw 10.0.0.254')
            
            # NAT yapılandırması
            if self.nat_enabled and self.nat:
                info('*** Configuring NAT\n')
                self.nat.cmd('echo 1 > /proc/sys/net/ipv4/ip_forward')
                self.nat.cmd('iptables -t nat -F')
                self.nat.cmd('iptables -t nat -A PREROUTING -p tcp --dport 8000 -j DNAT --to-destination 10.0.0.100:8000')
                self.nat.cmd('iptables -t nat -A POSTROUTING -s 10.0.0.0/8 -j MASQUERADE')
            
            # Sunucuları başlat
            info('*** Starting streaming servers\n')
            for i, server in enumerate(self.servers):
                self._setup_server(server, i + 1)
            
            # Load balancer'ı başlat
            info('*** Starting enhanced load balancer\n')
            self._setup_load_balancer()
            
            info('*** All services configured successfully\n')
            
        except Exception as e:
            info(f'*** Error configuring network: {str(e)}\n')
            traceback.print_exc()

    def _setup_server(self, server, server_num):
        """Backend sunucuları konfigüre et ve başlat"""
        server_ip = f'10.0.0.10{server_num}'
        server_doc_root = f'/tmp/server_www/s{server_num}'
        
        # Dizin yapısını oluştur
        server.cmd(f'mkdir -p {server_doc_root}/video')
        server.cmd(f'ln -sf {self.project_root}/bbb_30fps/* {server_doc_root}/video/')

        # Sunucu script'ini kopyala
        server.cmd(f'cp {self.project_root}/enhanced_server.py /tmp/enhanced_server_{server_num}.py')
        
        # Varsa eski sunucu süreçlerini sonlandır
        server.cmd(f'pkill -f "python3 /tmp/enhanced_server_{server_num}.py" || true')
        
        # Yeni sunucuyu başlat
        server.cmd(f'python3 /tmp/enhanced_server_{server_num}.py {server_num} > /tmp/server_{server_num}_stdout.log 2>&1 &')
        
        # Sunucunun başladığını kontrol et
        time.sleep(1)
        pid = server.cmd(f'pgrep -f "python3 /tmp/enhanced_server_{server_num}.py"')
        if pid.strip():
            info(f'*** Server {server_num} started successfully (PID: {pid.strip()})\n')
        else:
            info(f'*** WARNING: Server {server_num} may not have started properly\n')

    def _setup_load_balancer(self):
        """Load balancer'ı yapılandır ve başlat"""
        try:
            # Dashboard dosyaları için dizin oluştur
            self._create_dashboard_files()
            
            # Dashboard dosyalarını kopyala
            lb_static_root = '/tmp/lb_static_www'
            self.load_balancer.cmd(f'mkdir -p {lb_static_root}')
            
            dashboard_dir = f'{self.project_root}/dashboard'
            dashboard_files = ["index.html", "simple_player.html", "enhanced_player.html", 
                              "network_stats.html", "dash.all.debug.js"]
            
            for f_name in dashboard_files:
                src_path = f'{dashboard_dir}/{f_name}'
                if os.path.exists(src_path):
                    self.load_balancer.cmd(f'cp {src_path} {lb_static_root}/{f_name}')
                else:
                    info(f'*** WARNING: Dashboard file not found: {src_path}\n')
            
            # Load balancer script'ini kopyala ve başlat
            self.load_balancer.cmd(f'cp {self.project_root}/enhanced_load_balancer.py /tmp/enhanced_load_balancer.py')
            
            # Varsa eski load balancer sürecini sonlandır
            self.load_balancer.cmd('pkill -f "python3 /tmp/enhanced_load_balancer.py" || true')
            
            # Yeni load balancer'ı başlat
            self.load_balancer.cmd('python3 /tmp/enhanced_load_balancer.py > /tmp/lb_stdout.log 2>&1 &')
            
            # Load balancer'ın başladığını kontrol et
            time.sleep(2)
            pid = self.load_balancer.cmd('pgrep -f "python3 /tmp/enhanced_load_balancer.py"')
            if pid.strip():
                info(f'*** Load balancer started successfully (PID: {pid.strip()})\n')
            else:
                info('*** WARNING: Load balancer may not have started properly\n')
                
        except Exception as e:
            info(f'*** Error setting up load balancer: {str(e)}\n')
            traceback.print_exc()

    def _create_dashboard_files(self):
        """DASH dashboard dosyalarını oluştur"""
        dashboard_dir = f'{self.project_root}/dashboard'
        os.makedirs(dashboard_dir, exist_ok=True)
        
        files_to_create = {
            "index.html": """<!DOCTYPE html>
<html>
<head>
    <title>Enhanced DASH Streaming Dashboard</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 0; padding: 20px; line-height: 1.6; }
        h1 { color: #2c3e50; }
        .container { max-width: 1000px; margin: 0 auto; }
        .card { border: 1px solid #ddd; padding: 15px; margin-bottom: 20px; border-radius: 4px; }
        button { background-color: #3498db; color: white; border: none; padding: 8px 12px; 
                cursor: pointer; border-radius: 4px; }
        button:hover { background-color: #2980b9; }
        pre { background-color: #f8f9fa; padding: 10px; border-radius: 4px; overflow: auto; }
    </style>
</head>
<body>
    <div class="container">
        <h1>Enhanced DASH Video Streaming Dashboard</h1>
        
        <div class="card">
            <h2>Available Players</h2>
            <p><a href="/simple_player.html">🎬 Simple DASH Player</a> - Basic video player</p>
            <p><a href="/enhanced_player.html">🎬 Enhanced DASH Player</a> - Advanced streaming metrics</p>
        </div>

        <div class="card">
            <h2>Network Information</h2>
            <p><a href="/network_stats.html">📊 Network Statistics</a> - View load balancer status</p>
        </div>
        
        <div class="card">
            <h2>Available MPD Endpoints (Load Balanced)</h2>
            <ul>
                <li><a href="/video/bbb_30fps.mpd" target="_blank">Big Buck Bunny MPD</a> - Main stream</li>
            </ul>
        </div>

        <div class="card">
            <h2>Test CORS and Content-Type Headers</h2>
            <button onclick="testHeaders()">Test Headers</button>
            <div id="headerResults"></div>
        </div>
    </div>

    <script>
    async function testHeaders() {
        const results = document.getElementById('headerResults');
        results.innerHTML = '<p>Testing headers...</p>';
        
        try {
            const response = await fetch('/video/bbb_30fps.mpd');
            const headers = [];
            for (let [key, value] of response.headers.entries()) {
                headers.push(`${key}: ${value}`);
            }
            
            const contentType = response.headers.get('content-type');
            const cors = response.headers.get('access-control-allow-origin');
            
            results.innerHTML = `
                <h3>Response Headers:</h3>
                <p><strong>Content-Type:</strong> ${contentType || 'Not found'} 
                   ${contentType === 'application/dash+xml' ? '✅' : '❌ Should be application/dash+xml'}</p>
                <p><strong>CORS:</strong> ${cors || 'Not found'} 
                   ${cors === '*' ? '✅' : '❌ Not properly set'}</p>
                <h4>All Headers:</h4>
                <pre>${headers.join('\n')}</pre>
            `;
        } catch(e) {
            results.innerHTML = `<p>Error: ${e.message}</p>`;
        }
    }
    </script>
</body>
</html>""",
            
            "simple_player.html": """<!DOCTYPE html>
<html>
<head>
    <title>Simple DASH Player</title>
    <script src="https://cdn.dashjs.org/latest/dash.all.min.js"></script>
    <style>
        body { font-family: Arial, sans-serif; margin: 0; padding: 20px; }
        .container { max-width: 800px; margin: 0 auto; }
        .player-container { margin: 20px 0; }
        button { background-color: #3498db; color: white; border: none; padding: 8px 12px; 
                cursor: pointer; margin-right: 10px; border-radius: 4px; }
        button:hover { background-color: #2980b9; }
        pre { background-color: #f8f9fa; padding: 10px; border-radius: 4px; overflow: auto; }
    </style>
</head>
<body>
    <div class="container">
        <h1>Simple DASH Player</h1>
        <p><a href="/">← Back to Dashboard</a></p>
        
        <div class="player-container">
            <video id="videoPlayer" controls width="720" height="400"></video>
        </div>
        
        <div>
            <button onclick="loadVideo()">Load Video</button>
            <button onclick="testHeaders()">Test Headers</button>
        </div>
        
        <div id="testResult"></div>
    </div>
    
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
                document.getElementById('testResult').innerHTML += 
                    `<p>❌ Player error: ${JSON.stringify(e)}</p>`;
            });
            
            document.getElementById('testResult').innerHTML = '<p>🔄 Loading video...</p>';
            
        } catch(e) {
            document.getElementById('testResult').innerHTML = `<p>❌ Error: ${e.message}</p>`;
        }
    }
    
    async function testHeaders() {
        const result = document.getElementById('testResult');
        try {
            const response = await fetch('/video/bbb_30fps.mpd');
            const contentType = response.headers.get('content-type');
            const cors = response.headers.get('access-control-allow-origin');
            
            result.innerHTML = `
                <h3>Header Test Results:</h3>
                <p><strong>Status:</strong> ${response.status} ${response.statusText}</p>
                <p><strong>Content-Type:</strong> ${contentType || 'Not found'} 
                   ${contentType === 'application/dash+xml' ? '✅' : '❌'}</p>
                <p><strong>CORS:</strong> ${cors || 'Not found'} 
                   ${cors === '*' ? '✅' : '❌'}</p>
            `;
                              
            if (contentType === 'application/dash+xml' && cors === '*') {
                result.innerHTML += '<p>✅ All headers are correct! Try loading the video.</p>';
                
                // MPD içeriğini göster
                const text = await response.text();
                result.innerHTML += `
                    <h4>MPD Content Preview:</h4>
                    <pre>${text.substring(0, 300)}...</pre>
                `;
            } else {
                result.innerHTML += '<p>❌ Headers need fixing before video will work.</p>';
            }
        } catch(e) {
            result.innerHTML = `<p>❌ Error: ${e.message}</p>`;
        }
    }
    
    // Sayfa yüklendiğinde header testini otomatik çalıştır
    window.onload = function() {
        testHeaders();
    }
    </script>
</body>
</html>""",
            
            "enhanced_player.html": """<!DOCTYPE html>
<html>
<head>
    <title>Enhanced DASH Player</title>
    <script src="https://cdn.dashjs.org/latest/dash.all.min.js"></script>
    <style>
        body { font-family: Arial, sans-serif; margin: 0; padding: 20px; }
        .container { max-width: 960px; margin: 0 auto; }
        .player-container { margin: 20px 0; }
        .stats-panel { background-color: #f8f9fa; border: 1px solid #ddd; border-radius: 4px; 
                      padding: 15px; margin-top: 20px; }
        .stat-row { display: flex; margin-bottom: 10px; }
        .stat-label { font-weight: bold; width: 200px; }
        .stat-value { flex-grow: 1; }
        .quality-switch { margin-top: 15px; }
        button { background-color: #3498db; color: white; border: none; padding: 8px 12px; 
                cursor: pointer; margin-right: 10px; border-radius: 4px; }
        button:hover { background-color: #2980b9; }
        select { padding: 8px; border-radius: 4px; border: 1px solid #ddd; }
    </style>
</head>
<body>
    <div class="container">
        <h1>Enhanced DASH Player</h1>
        <p><a href="/">← Back to Dashboard</a></p>
        
        <div class="player-container">
            <video id="videoPlayer" controls width="854" height="480"></video>
        </div>
        
        <div class="quality-switch">
            <label for="qualitySelect">Quality: </label>
            <select id="qualitySelect" onchange="switchQuality()">
                <option value="auto">Auto</option>
                <!-- Options will be populated dynamically -->
            </select>
            <button onclick="toggleStats()">Toggle Stats</button>
        </div>
        
        <div id="statsPanel" class="stats-panel">
            <h3>Playback Statistics</h3>
            <div class="stat-row">
                <span class="stat-label">Status:</span>
                <span class="stat-value" id="status">Initializing...</span>
            </div>
            <div class="stat-row">
                <span class="stat-label">Current Bitrate:</span>
                <span class="stat-value" id="bitrate">-</span>
            </div>
            <div class="stat-row">
                <span class="stat-label">Current Resolution:</span>
                <span class="stat-value" id="resolution">-</span>
            </div>
            <div class="stat-row">
                <span class="stat-label">Buffer Length:</span>
                <span class="stat-value" id="bufferLength">-</span>
            </div>
            <div class="stat-row">
                <span class="stat-label">Dropped Frames:</span>
                <span class="stat-value" id="droppedFrames">-</span>
            </div>
            <div class="stat-row">
                <span class="stat-label">Network Activity:</span>
                <span class="stat-value" id="networkActivity">-</span>
            </div>
            <div class="stat-row">
                <span class="stat-label">CORS Status:</span>
                <span class="stat-value" id="corsStatus">Checking...</span>
            </div>
        </div>
    </div>
    
    <script>
    let player = null;
    let statsInterval = null;
    
    // Sayfa yüklendiğinde oynatıcıyı başlat
    window.onload = function() {
        initializePlayer();
        checkCORS();
    };
    
    function initializePlayer() {
        player = dashjs.MediaPlayer().create();
        const video = document.getElementById('videoPlayer');
        const mpd_url = '/video/bbb_30fps.mpd';
        
        player.initialize(video, mpd_url, true);
        player.updateSettings({
            'debug': { 
                'logLevel': dashjs.Debug.LOG_LEVEL_INFO 
            },
            'streaming': {
                'abr': {
                    'autoSwitchBitrate': { 'video': true }
                }
            }
        });
        
        // Event listeners
        player.on(dashjs.MediaPlayer.events.STREAM_INITIALIZED, onStreamInitialized);
        player.on(dashjs.MediaPlayer.events.ERROR, onPlayerError);
        player.on(dashjs.MediaPlayer.events.QUALITY_CHANGE_RENDERED, updateQualityInfo);
        player.on(dashjs.MediaPlayer.events.PLAYBACK_STARTED, startStatsUpdate);
        
        document.getElementById('status').textContent = 'Loading stream...';
    }
    
    function onStreamInitialized() {
        document.getElementById('status').textContent = 'Stream initialized';
        
        // Populate quality options
        const qualities = player.getBitrateInfoListFor("video");
        const select = document.getElementById('qualitySelect');
        
        // Clear existing options
        while (select.options.length > 1) {
            select.remove(1);
        }
        
        // Add available qualities
        qualities.forEach((q, idx) => {
            const option = document.createElement('option');
            option.value = idx;
            option.text = `${q.width}x${q.height} (${Math.round(q.bitrate/1000)} kbps)`;
            select.add(option);
        });
    }
    
    function onPlayerError(e) {
        document.getElementById('status').textContent = `Error: ${e.error.message}`;
    }
    
    function switchQuality() {
        const value = document.getElementById('qualitySelect').value;
        if (value === 'auto') {
            player.updateSettings({
                'streaming': {
                    'abr': {
                        'autoSwitchBitrate': { 'video': true }
                    }
                }
            });
            document.getElementById('status').textContent = 'Switched to automatic quality selection';
        } else {
            const idx = parseInt(value);
            player.updateSettings({
                'streaming': {
                    'abr': {
                        'autoSwitchBitrate': { 'video': false }
                    }
                }
            });
            player.setQualityFor("video", idx);
            document.getElementById('status').textContent = 'Switched to manual quality selection';
        }
    }
    
    function updateQualityInfo() {
        if (!player) return;
        
        const quality = player.getQualityFor("video");
        const bitrates = player.getBitrateInfoListFor("video");
        
        if (bitrates && bitrates[quality]) {
            const q = bitrates[quality];
            document.getElementById('bitrate').textContent = `${Math.round(q.bitrate/1000)} kbps`;
            document.getElementById('resolution').textContent = `${q.width}x${q.height}`;
        }
    }
    
    function startStatsUpdate() {
        if (statsInterval) {
            clearInterval(statsInterval);
        }
        
        statsInterval = setInterval(updateStats, 1000);
    }
    
    function updateStats() {
        if (!player) return;
        
        // Update buffer length
        const bufferLevel = player.getBufferLength("video");
        document.getElementById('bufferLength').textContent = bufferLevel ? 
            `${bufferLevel.toFixed(1)} seconds` : 'Unknown';
        
        // Update dropped frames
        const metrics = player.getMetricsFor("video");
        if (metrics) {
            const dropped = dashjs.MetricsReporting.getDroppedFramesMetrics(metrics);
            if (dropped) {
                document.getElementById('droppedFrames').textContent = 
                    `${dropped.droppedFrames} (${(dropped.droppedFrames/dropped.totalFrames*100).toFixed(1)}%)`;
            }
        }
        
        // Update network activity - very basic implementation
        const httpRequests = player.getActiveStream()?.getRequests() || [];
        const activeRequests = httpRequests.filter(r => r.status === 'open').length;
        document.getElementById('networkActivity').textContent = 
            activeRequests > 0 ? `Active requests: ${activeRequests}` : 'Idle';
    }
    
    function checkCORS() {
        fetch('/video/bbb_30fps.mpd')
            .then(response => {
                const corsHeader = response.headers.get('access-control-allow-origin');
                if (corsHeader === '*') {
                    document.getElementById('corsStatus').textContent = '✅ CORS Enabled';
                } else {
                    document.getElementById('corsStatus').textContent = 
                        '❌ CORS Issue: ' + (corsHeader || 'Header missing');
                }
            })
            .catch(e => {
                document.getElementById('corsStatus').textContent = `❌ Error: ${e.message}`;
            });
    }
    
    function toggleStats() {
        const panel = document.getElementById('statsPanel');
        panel.style.display = panel.style.display === 'none' ? 'block' : 'none';
    }
    </script>
</body>
</html>""",
            
            "network_stats.html": """<!DOCTYPE html>
<html>
<head>
    <title>Network Statistics</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 0; padding: 20px; }
        .container { max-width: 1000px; margin: 0 auto; }
        .card { border: 1px solid #ddd; border-radius: 4px; margin-bottom: 20px; padding: 15px; }
        table { width: 100%; border-collapse: collapse; }
        table, th, td { border: 1px solid #ddd; }
        th, td { padding: 10px; text-align: left; }
        th { background-color: #f2f2f2; }
        button { background-color: #3498db; color: white; border: none; padding: 8px 12px; 
                cursor: pointer; margin-right: 10px; border-radius: 4px; }
        button:hover { background-color: #2980b9; }
        pre { background-color: #f8f9fa; padding: 10px; border-radius: 4px; overflow: auto; }
        .success { color: green; }
        .error { color: red; }
        .loading { color: blue; }
    </style>
</head>
<body>
    <div class="container">
        <h1>Network Statistics Dashboard</h1>
        <p><a href="/">← Back to Main Dashboard</a></p>
        
        <div class="card">
            <h2>Load Balancer Status</h2>
            <p><strong>Endpoint:</strong> <code>http://10.0.0.100:8000/</code></p>
            <p><strong>CORS:</strong> Enabled on Load Balancer</p>
            <p><strong>Content Type Override:</strong> Yes for MPD and video files</p>
            <p><strong>HEAD Method Support:</strong> Yes</p>
        </div>
        
        <div class="card">
            <h2>Server Configuration</h2>
            <table id="serverTable">
                <tr>
                    <th>Server</th>
                    <th>IP Address</th>
                    <th>Status</th>
                    <th>Response Time</th>
                </tr>
                <tr>
                    <td>Load Balancer</td>
                    <td>10.0.0.100:8000</td>
                    <td id="lb-status">Checking...</td>
                    <td id="lb-time">-</td>
                </tr>
                <tr>
                    <td>Server 1</td>
                    <td>10.0.0.101:8000</td>
                    <td id="s1-status">Checking...</td>
                    <td id="s1-time">-</td>
                </tr>
                <tr>
                    <td>Server 2</td>
                    <td>10.0.0.102:8000</td>
                    <td id="s2-status">Checking...</td>
                    <td id="s2-time">-</td>
                </tr>
                <tr>
                    <td>Server 3</td>
                    <td>10.0.0.103:8000</td>
                    <td id="s3-status">Checking...</td>
                    <td id="s3-time">-</td>
                </tr>
                <tr>
                    <td>Server 4</td>
                    <td>10.0.0.104:8000</td>
                    <td id="s4-status">Checking...</td>
                    <td id="s4-time">-</td>
                </tr>
                <tr>
                    <td>Server 5</td>
                    <td>10.0.0.105:8000</td>
                    <td id="s5-status">Checking...</td>
                    <td id="s5-time">-</td>
                </tr>
            </table>
            <p><button onclick="checkAllServers()">Refresh Server Status</button></p>
        </div>
        
        <div class="card">
            <h2>Header Validation</h2>
            <button onclick="validateHeaders()">Test DASH Headers</button>
            <div id="validationResults"></div>
        </div>
        
        <div class="card">
            <h2>Load Balancer Distribution Test</h2>
            <p>This test will make multiple requests to see if the load balancer distributes them across servers.</p>
            <button onclick="testLoadBalancing()">Run Load Balancing Test</button>
            <div id="lbTestResults"></div>
        </div>
    </div>
    
    <script>
    // When page loads, check server status
    window.onload = function() {
        checkAllServers();
    };
    
    function checkServer(url, serverName) {
        const statusId = `${serverName}-status`;
        const timeId = `${serverName}-time`;
        
        document.getElementById(statusId).textContent = 'Testing...';
        document.getElementById(statusId).className = 'loading';
        
        const startTime = performance.now();
        
        fetch(url, { method: 'HEAD' })
            .then(response => {
                const endTime = performance.now();
                const responseTime = (endTime - startTime).toFixed(0);
                
                document.getElementById(statusId).textContent = 'Online ✓';
                document.getElementById(statusId).className = 'success';
                document.getElementById(timeId).textContent = `${responseTime} ms`;
            })
            .catch(error => {
                document.getElementById(statusId).textContent = `Error: ${error.message}`;
                document.getElementById(statusId).className = 'error';
                document.getElementById(timeId).textContent = '-';
            });
    }
    
    function checkAllServers() {
        // Check load balancer
        checkServer('/', 'lb');
        
        // We can't directly check backend servers from browser due to same-origin policy
        // In a real environment, you'd make these requests from the load balancer
        document.getElementById('s1-status').textContent = 'Hidden (Backend)';
        document.getElementById('s2-status').textContent = 'Hidden (Backend)';
        document.getElementById('s3-status').textContent = 'Hidden (Backend)';
        document.getElementById('s4-status').textContent = 'Hidden (Backend)';
        document.getElementById('s5-status').textContent = 'Hidden (Backend)';
    }
    
    async function validateHeaders() {
        const results = document.getElementById('validationResults');
        results.innerHTML = '<p class="loading">Validating headers...</p>';
        
        try {
            // Test MPD file
            const mpdResponse = await fetch('/video/bbb_30fps.mpd');
            const mpdContentType = mpdResponse.headers.get('content-type');
            const mpdCors = mpdResponse.headers.get('access-control-allow-origin');
            
            // Test video segment
            const segmentResponse = await fetch('/video/bbb_30fps_480x270_600k/bbb_30fps_480x270_600k_0.m4v', 
                { method: 'HEAD' });
            const segmentContentType = segmentResponse.headers.get('content-type');
            const segmentCors = segmentResponse.headers.get('access-control-allow-origin');
            
            results.innerHTML = `
                <h3>Header Validation Results</h3>
                <table>
                    <tr>
                        <th>File Type</th>
                        <th>Content-Type</th>
                        <th>Expected Value</th>
                        <th>CORS Header</th>
                        <th>Status</th>
                    </tr>
                    <tr>
                        <td>MPD</td>
                        <td>${mpdContentType || 'Not found'}</td>
                        <td>application/dash+xml</td>
                        <td>${mpdCors || 'Not found'}</td>
                        <td>${(mpdContentType === 'application/dash+xml' && mpdCors === '*') ? 
                              '<span class="success">✓ OK</span>' : 
                              '<span class="error">❌ Failed</span>'}</td>
                    </tr>
                    <tr>
                        <td>Video Segment</td>
                        <td>${segmentContentType || 'Not found'}</td>
                        <td>video/mp4</td>
                        <td>${segmentCors || 'Not found'}</td>
                        <td>${(segmentContentType === 'video/mp4' && segmentCors === '*') ? 
                              '<span class="success">✓ OK</span>' : 
                              '<span class="error">❌ Failed</span>'}</td>
                    </tr>
                </table>
            `;
        } catch(e) {
            results.innerHTML = `<p class="error">Error during validation: ${e.message}</p>`;
        }
    }
    
    async function testLoadBalancing() {
        const results = document.getElementById('lbTestResults');
        results.innerHTML = '<p class="loading">Testing load balancer distribution...</p>';
        
        const responses = [];
        
        try {
            for(let i = 0; i < 10; i++) {
                const startTime = performance.now();
                const response = await fetch(`/?test=${i}&_=${Date.now()}`);
                const endTime = performance.now();
                
                responses.push({
                    requestNum: i + 1,
                    status: response.status,
                    time: (endTime - startTime).toFixed(0)
                });
                
                // Add a small delay between requests
                await new Promise(resolve => setTimeout(resolve, 100));
            }
            
            // Show results
            let resultsHtml = `
                <h3>Load Balancer Test Results</h3>
                <p>10 requests made to test distribution</p>
                <table>
                    <tr>
                        <th>Request #</th>
                        <th>Status</th>
                        <th>Response Time</th>
                    </tr>
            `;
            
            responses.forEach(r => {
                resultsHtml += `
                    <tr>
                        <td>Request ${r.requestNum}</td>
                        <td>${r.status === 200 ? 
                             '<span class="success">200 OK</span>' : 
                             `<span class="error">${r.status}</span>`}</td>
                        <td>${r.time} ms</td>
                    </tr>
                `;
            });
            
            resultsHtml += '</table>';
            results.innerHTML = resultsHtml;
            
        } catch(e) {
            results.innerHTML = `<p class="error">Error during load balancer test: ${e.message}</p>`;
        }
    }
    </script>
</body>
</html>""",
            
            "dash.all.debug.js": "// Bu dosya dashboard'da CDN üzerinden yükleniyor"
        }
        
        for filename, content in files_to_create.items():
            filepath = os.path.join(dashboard_dir, filename)
            with open(filepath, 'w') as f:
                f.write(content)

    def start(self):
        """Start the network"""
        try:
            info('*** Building Y-network topology\n')
            self.build()
            
            info('*** Starting network\n')
            self.net.start()
            
            info('*** Configuring network components\n')
            self.configure()
            
            info('*** Network details:\n')
            dumpNodeConnections(self.net.hosts)
            
            info('\n*** Testing connectivity\n')
            self.net.pingAll()
            
            info('\n*** Network is ready!\n')
            return self.net
            
        except Exception as e:
            info(f'*** Error starting network: {str(e)}\n')
            traceback.print_exc()
            if self.net:
                info('*** Stopping network due to error\n')
                self.net.stop()
            return None
    
    def cli(self):
        """Start the Mininet CLI"""
        if self.net:
            info('\n*** Running CLI\n')
            info('*** Access DASH content at: http://10.0.0.100:8000/\n')
            info('*** MPD file: http://10.0.0.100:8000/video/bbb_30fps.mpd\n')
            info('*** Test commands:\n')
            info('***   h1 curl -I http://10.0.0.100:8000/video/bbb_30fps.mpd\n')
            info('***   h1 wget -q -O - http://10.0.0.100:8000/video/bbb_30fps.mpd | head -20\n')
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
                self.load_balancer.cmd('pkill -f "python3 /tmp/enhanced_load_balancer.py" || true')
            
            for i, server in enumerate(self.servers):
                server.cmd(f'pkill -f "python3 /tmp/enhanced_server_{i+1}.py" || true')
                
            self.net.stop()
            info('*** Network stopped\n')

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Start enhanced DASH video streaming network topology')
    parser.add_argument('--debug', action='store_true', help='Enable debug logging')
    parser.add_argument('--servers', type=int, default=5, help='Number of streaming servers (1-5, default: 5)')
    parser.add_argument('--clean', action='store_true', help='Clean up before starting (default: True)', default=True)
    parser.add_argument('--controller', default='127.0.0.1:6653', help='Controller IP:port (default: 127.0.0.1:6653)')
    args = parser.parse_args()

    if args.debug:
        setLogLevel('debug')
    else:
        setLogLevel('info')

    info('*** Enhanced Video Streaming Network\n')
    
    # Clean up before starting
    if args.clean:
        EnhancedStreamingNetwork.cleanup()
    
    # Parse controller info
    try:
        controller_ip, controller_port = args.controller.split(':')
        controller_port = int(controller_port)
    except:
        controller_ip = '127.0.0.1'
        controller_port = 6653
    
    network = EnhancedStreamingNetwork(
        controller_ip=controller_ip, 
        controller_port=controller_port, 
        server_count=args.servers
    )
    
    try:
        net = network.start()
        if net:  # Only enter CLI if network started successfully
            network.cli()
    except KeyboardInterrupt:
        info("\n*** Interrupted by user\n")
    except Exception as e:
        info(f"\n*** Error: {str(e)}\n")
        traceback.print_exc()
    finally:
        if 'network' in locals():
            network.stop()
        # Run one final cleanup to ensure everything is removed
        EnhancedStreamingNetwork.cleanup()        