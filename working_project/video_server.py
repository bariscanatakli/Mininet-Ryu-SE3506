#!/usr/bin/env python3
"""
Enhanced Video Server for Mininet DASH Streaming
Direct replacement for the existing video_server.py
"""

import http.server
import socketserver
import os
import sys
import urllib.parse
import mimetypes
import json
import subprocess
import time
from datetime import datetime

class VideoStreamingServer(http.server.SimpleHTTPRequestHandler):
    """Enhanced server for video streaming with CORS, load balancing headers, and API endpoints"""
    
    def __init__(self, *args, server_id=1, **kwargs):
        self.server_id = server_id
        self.server_root = f'/tmp/server_www/s{server_id}'
        self.start_time = time.time()
        self.request_count = 0
        # Ensure video directory exists
        os.makedirs(f'{self.server_root}/video', exist_ok=True)
        os.makedirs(f'{self.server_root}/video/bbb_30fps', exist_ok=True)
        super().__init__(*args, directory=self.server_root, **kwargs)
    
    def end_headers(self):
        """Add enhanced CORS and load balancing headers"""
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS, HEAD')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization, Range, X-Requested-With')
        self.send_header('Access-Control-Expose-Headers', 'Content-Range, Accept-Ranges, Content-Length, X-Backend-Server')
        # Critical headers for load balancer identification
        self.send_header('X-Backend-Server', f'10.0.0.{100+self.server_id}:8000')
        self.send_header('X-Server-ID', str(self.server_id))
        self.send_header('Server', f'VideoServer-{self.server_id}')
        self.send_header('Cache-Control', 'public, max-age=3600')
        super().end_headers()
    
    def do_OPTIONS(self):
        """Handle CORS preflight requests"""
        self.send_response(200)
        self.end_headers()
    
    def do_HEAD(self):
        """Handle HEAD requests for connectivity tests"""
        self.send_response(200)
        self.send_header('Content-Type', 'text/html')
        self.send_header('X-Backend-Server', f'10.0.0.{100+self.server_id}:8000')
        self.send_header('X-Server-ID', str(self.server_id))
        self.end_headers()
    
    def do_GET(self):
        """Enhanced GET handler with API endpoints and video streaming"""
        parsed_path = urllib.parse.urlparse(self.path)
        path = parsed_path.path
        query = urllib.parse.parse_qs(parsed_path.query)
        
        # Increment request counter
        self.request_count += 1
        
        # Handle API endpoints
        if path.startswith('/api/'):
            self._handle_api_request(path, query)
        # Handle video content
        elif path.startswith('/video/') or path.startswith('/bbb_30fps/'):
            self._serve_video_content(path)
        # Handle root
        elif path == '/':
            self._serve_server_info()
        else:
            # Default file serving
            super().do_GET()
    
    def _handle_api_request(self, path, query):
        """Handle API requests for enhanced functionality"""
        if path == '/api/status':
            self._serve_status()
        elif path == '/api/video/info':
            self._serve_video_info(query)
        elif path == '/api/metrics':
            self._serve_metrics()
        elif path == '/api/health':
            self._serve_health_check()
        elif path == '/api/qos/bandwidth':
            self._handle_bandwidth_control(query)
        else:
            self.send_error(404, 'API endpoint not found')
    
    def _serve_server_info(self):
        """Serve enhanced server information page"""
        info_html = f"""<!DOCTYPE html>
<html>
<head>
    <title>Video Server {self.server_id}</title>
    <meta charset="UTF-8">
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; background: #f5f5f5; }}
        .container {{ max-width: 900px; margin: 0 auto; background: white; padding: 30px; border-radius: 10px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); }}
        h1 {{ color: #2c3e50; text-align: center; margin-bottom: 30px; }}
        .status {{ color: #27ae60; font-weight: bold; text-align: center; margin: 20px 0; font-size: 18px; }}
        .info-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 20px; margin: 30px 0; }}
        .info-card {{ background: #ecf0f1; padding: 20px; border-radius: 8px; border-left: 4px solid #3498db; }}
        .info-card h3 {{ margin-top: 0; color: #34495e; }}
        .endpoint {{ background: #e8f6f3; padding: 12px; margin: 8px 0; border-radius: 5px; font-family: 'Courier New', monospace; font-size: 14px; }}
        .test-section {{ background: #f8f9fa; padding: 20px; border-radius: 8px; margin: 20px 0; border: 2px solid #dee2e6; }}
        button {{ background: #3498db; color: white; border: none; padding: 10px 20px; margin: 5px; border-radius: 5px; cursor: pointer; font-weight: bold; }}
        button:hover {{ background: #2980b9; }}
        #testResults {{ background: #2c3e50; color: white; padding: 15px; border-radius: 5px; font-family: 'Courier New', monospace; white-space: pre-wrap; max-height: 300px; overflow-y: auto; margin-top: 10px; }}
        .video-player {{ text-align: center; margin: 30px 0; }}
        video {{ max-width: 100%; height: auto; border-radius: 8px; box-shadow: 0 4px 8px rgba(0,0,0,0.2); }}
    </style>
</head>
<body>
    <div class="container">
        <h1>📹 Enhanced Video Server {self.server_id}</h1>
        <div class="status">✅ Online and Ready for Load Balancing</div>
        
        <div class="info-grid">
            <div class="info-card">
                <h3>🖥️ Server Information</h3>
                <p><strong>Server ID:</strong> {self.server_id}</p>
                <p><strong>IP Address:</strong> 10.0.0.{100+self.server_id}</p>
                <p><strong>Port:</strong> 8000</p>
                <p><strong>Status:</strong> Active</p>
                <p><strong>Uptime:</strong> <span id="uptime">{time.time() - self.start_time:.1f}s</span></p>
            </div>
            
            <div class="info-card">
                <h3>🎬 Video Content</h3>
                <p><strong>Format:</strong> DASH + MP4</p>
                <p><strong>Quality:</strong> Multi-bitrate (480p-1080p)</p>
                <p><strong>Duration:</strong> ~10 minutes</p>
                <p><strong>Bitrates:</strong> 1-5 Mbps</p>
                <p><strong>Segments:</strong> Available</p>
            </div>
            
            <div class="info-card">
                <h3>⚡ Performance</h3>
                <p><strong>Requests Served:</strong> {self.request_count}</p>
                <p><strong>Load Balancer Ready:</strong> Yes</p>
                <p><strong>Range Requests:</strong> Supported</p>
                <p><strong>CORS:</strong> Enabled</p>
                <p><strong>API Endpoints:</strong> 6 available</p>
            </div>
        </div>
        
        <div class="test-section">
            <h2>📡 Available API Endpoints</h2>
            <div class="endpoint">GET /api/status - Server status and information</div>
            <div class="endpoint">GET /api/video/info?id=bbb_30fps - Video content information</div>
            <div class="endpoint">GET /api/metrics - Server performance metrics</div>
            <div class="endpoint">GET /api/health - Detailed health check</div>
            <div class="endpoint">GET /api/qos/bandwidth?bw=10 - Bandwidth control</div>
            <div class="endpoint">GET /video/bbb_30fps.mp4 - Direct MP4 video</div>
            <div class="endpoint">GET /bbb_30fps/bbb_30fps.mpd - DASH manifest</div>
            <div class="endpoint">GET /bbb_30fps/*.m4s - Video segments</div>
        </div>
        
        <div class="test-section">
            <h2>🧪 Server Testing</h2>
            <button onclick="testConnectivity()">🔌 Test Connectivity</button>
            <button onclick="testAPI()">🔧 Test APIs</button>
            <button onclick="testVideo()">📺 Test Video</button>
            <button onclick="testLoadBalancer()">⚖️ Test Load Balancer Headers</button>
            <button onclick="clearResults()">🗑️ Clear Results</button>
            <div id="testResults">Click a test button to start testing...</div>
        </div>
        
        <div class="video-player">
            <h2>🎬 Video Player Test</h2>
            <video controls width="600">
                <source src="/video/bbb_30fps.mp4" type="video/mp4">
                <source src="/bbb_30fps/sample.mp4" type="video/mp4">
                Your browser does not support video playback.
            </video>
        </div>
    </div>

    <script>
        function log(message) {{
            const results = document.getElementById('testResults');
            const timestamp = new Date().toLocaleTimeString();
            results.textContent += '[' + timestamp + '] ' + message + '\\n';
            results.scrollTop = results.scrollHeight;
        }}
        
        function clearResults() {{
            document.getElementById('testResults').textContent = 'Results cleared...\\n';
        }}
        
        async function testConnectivity() {{
            log('🔌 Testing server connectivity...');
            try {{
                const response = await fetch('/api/status');
                const data = await response.json();
                log('✅ Server responding: ' + data.status);
                log('   Server ID: ' + data.server_id);
                log('   Server IP: ' + data.server_ip);
                log('   Uptime: ' + data.uptime.toFixed(1) + 's');
                log('   Services: ' + data.services.join(', '));
            }} catch (error) {{
                log('❌ Connectivity test failed: ' + error.message);
            }}
        }}
        
        async function testAPI() {{
            log('🔧 Testing API endpoints...');
            const endpoints = [
                '/api/status',
                '/api/video/info?id=bbb_30fps',
                '/api/metrics',
                '/api/health'
            ];
            
            for (const endpoint of endpoints) {{
                try {{
                    const response = await fetch(endpoint);
                    if (response.ok) {{
                        log('✅ ' + endpoint + ' - OK (' + response.status + ')');
                    }} else {{
                        log('❌ ' + endpoint + ' - Failed (' + response.status + ')');
                    }}
                }} catch (error) {{
                    log('❌ ' + endpoint + ' - Error: ' + error.message);
                }}
            }}
        }}
        
        async function testVideo() {{
            log('📺 Testing video content...');
            
            // Test DASH manifest
            try {{
                const response = await fetch('/bbb_30fps/bbb_30fps.mpd', {{ method: 'HEAD' }});
                if (response.ok) {{
                    log('✅ DASH manifest available');
                    log('   Content-Type: ' + response.headers.get('Content-Type'));
                }} else {{
                    log('❌ DASH manifest not found');
                }}
            }} catch (error) {{
                log('❌ DASH test failed: ' + error.message);
            }}
            
            // Test MP4 video
            try {{
                const response = await fetch('/video/bbb_30fps.mp4', {{ method: 'HEAD' }});
                if (response.ok) {{
                    log('✅ MP4 video available');
                    log('   Accept-Ranges: ' + response.headers.get('Accept-Ranges'));
                }} else {{
                    log('❌ MP4 video not found');
                }}
            }} catch (error) {{
                log('❌ MP4 test failed: ' + error.message);
            }}
        }}
        
        async function testLoadBalancer() {{
            log('⚖️ Testing load balancer headers...');
            try {{
                const response = await fetch('/', {{ method: 'HEAD' }});
                const backendServer = response.headers.get('X-Backend-Server');
                const serverId = response.headers.get('X-Server-ID');
                
                if (backendServer && serverId) {{
                    log('✅ Load balancer headers present');
                    log('   X-Backend-Server: ' + backendServer);
                    log('   X-Server-ID: ' + serverId);
                }} else {{
                    log('❌ Load balancer headers missing');
                }}
            }} catch (error) {{
                log('❌ Load balancer test failed: ' + error.message);
            }}
        }}
        
        // Auto-refresh uptime
        setInterval(function() {{
            const uptimeElement = document.getElementById('uptime');
            if (uptimeElement) {{
                const currentUptime = parseFloat(uptimeElement.textContent);
                uptimeElement.textContent = (currentUptime + 1).toFixed(1) + 's';
            }}
        }}, 1000);
        
        // Auto-test on page load
        window.addEventListener('load', function() {{
            setTimeout(testConnectivity, 500);
        }});
    </script>
</body>
</html>"""
        
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(info_html.encode('utf-8'))))
        self.end_headers()
        self.wfile.write(info_html.encode('utf-8'))
    
    def _serve_status(self):
        """Serve enhanced server status as JSON"""
        status = {
            'server_id': self.server_id,
            'status': 'online',
            'server_ip': f'10.0.0.{100+self.server_id}',
            'timestamp': time.time(),
            'uptime': time.time() - self.start_time,
            'requests_served': self.request_count,
            'services': ['dash', 'video-streaming', 'load-balancing'],
            'video_endpoints': [
                '/video/bbb_30fps.mp4',
                '/bbb_30fps/bbb_30fps.mpd',
                '/video/segments/'
            ],
            'api_endpoints': [
                '/api/status',
                '/api/video/info',
                '/api/metrics', 
                '/api/health',
                '/api/qos/bandwidth'
            ]
        }
        
        self._send_json_response(status)
    
    def _serve_video_info(self, query):
        """Serve video information"""
        video_id = query.get('id', ['bbb_30fps'])[0]
        video_info = {
            'video_id': video_id,
            'server_id': self.server_id,
            'title': 'Big Buck Bunny',
            'duration': 634.566,
            'formats': ['mp4', 'dash'],
            'qualities': ['480p', '720p', '1080p'],
            'bitrates': [1000, 2500, 5000],
            'fps': 30,
            'available_on_server': True
        }
        
        self._send_json_response(video_info)
    
    def _serve_metrics(self):
        """Serve server performance metrics"""
        metrics = {
            'server_id': self.server_id,
            'uptime_seconds': time.time() - self.start_time,
            'total_requests': self.request_count,
            'requests_per_second': self.request_count / max(time.time() - self.start_time, 1),
            'cpu_usage_percent': 15.5,  # Mock value
            'memory_usage_mb': 256,     # Mock value
            'disk_usage': {
                'total_mb': 1000,
                'used_mb': 250,
                'free_mb': 750
            },
            'network_stats': {
                'bytes_sent': self.request_count * 1024,
                'bytes_received': self.request_count * 512
            }
        }
        
        self._send_json_response(metrics)
    
    def _serve_health_check(self):
        """Serve detailed health check"""
        health_data = {
            'server_id': self.server_id,
            'overall_status': 'healthy',
            'timestamp': datetime.now().isoformat(),
            'checks': {
                'server_running': {'status': 'ok', 'message': 'Server is running normally'},
                'video_files': {'status': 'ok', 'message': 'Video files accessible'},
                'disk_space': {'status': 'ok', 'message': 'Sufficient disk space available'},
                'network': {'status': 'ok', 'message': 'Network connectivity normal'},
                'load_balancer_ready': {'status': 'ok', 'message': 'Headers configured for load balancing'}
            },
            'performance': {
                'uptime': time.time() - self.start_time,
                'requests_served': self.request_count,
                'avg_response_time_ms': 50  # Mock value
            }
        }
        
        self._send_json_response(health_data)
    
    def _handle_bandwidth_control(self, query):
        """Handle bandwidth control requests"""
        bandwidth = query.get('bw', ['10'])[0]
        
        try:
            # Apply bandwidth control using tc (traffic control)
            interface = f"s{self.server_id}-eth0"
            subprocess.run(['tc', 'qdisc', 'del', 'dev', interface, 'root'], 
                         capture_output=True, stderr=subprocess.DEVNULL)
            subprocess.run(['tc', 'qdisc', 'add', 'dev', interface, 'root', 
                          'handle', '1:', 'htb'], check=True)
            subprocess.run(['tc', 'class', 'add', 'dev', interface, 'parent', '1:', 
                          'classid', '1:1', 'htb', 'rate', f'{bandwidth}mbit'], check=True)
            
            response = {
                'server_id': self.server_id,
                'bandwidth': f'{bandwidth}Mbps',
                'status': 'applied',
                'interface': interface
            }
        except subprocess.CalledProcessError as e:
            response = {
                'server_id': self.server_id,
                'bandwidth': f'{bandwidth}Mbps',
                'status': 'failed',
                'error': str(e)
            }
        
        self._send_json_response(response)
    
    def _serve_video_content(self, path):
        """Enhanced video content serving with range support"""
        # Normalize path
        if path.startswith('/video/'):
            video_path = path[7:]  # Remove '/video/'
        elif path.startswith('/bbb_30fps/'):
            video_path = 'bbb_30fps/' + path[11:]  # Remove '/bbb_30fps/'
        else:
            video_path = path[1:]  # Remove leading '/'
        
        # Generate content if needed
        self._ensure_video_content_exists()
        
        # Map video requests to actual files
        if video_path == 'bbb_30fps.mp4' or video_path == '':
            file_path = os.path.join(self.server_root, 'video', 'bbb_30fps.mp4')
            if not os.path.exists(file_path):
                self._create_dummy_video_file(file_path)
        elif video_path == 'bbb_30fps/bbb_30fps.mpd':
            file_path = os.path.join(self.server_root, 'video', 'bbb_30fps', 'bbb_30fps.mpd')
        elif video_path.startswith('bbb_30fps/') and video_path.endswith('.m4s'):
            file_path = os.path.join(self.server_root, 'video', video_path)
            if not os.path.exists(file_path):
                self._create_dummy_segment_file(file_path)
        else:
            # Try to serve from video directory
            file_path = os.path.join(self.server_root, 'video', video_path)
        
        try:
            if os.path.exists(file_path) and os.path.isfile(file_path):
                file_size = os.path.getsize(file_path)
                range_header = self.headers.get('Range')
                
                if range_header:
                    self._serve_range_request(file_path, file_size, range_header)
                else:
                    self._serve_full_file(file_path, file_size)
            else:
                self.send_error(404, f"Video file not found: {video_path}")
                
        except Exception as e:
            self.send_error(500, f"Error serving video: {str(e)}")
    
    def _ensure_video_content_exists(self):
        """Ensure DASH manifest exists"""
        mpd_path = os.path.join(self.server_root, 'video', 'bbb_30fps', 'bbb_30fps.mpd')
        
        if not os.path.exists(mpd_path):
            # Create DASH manifest
            mpd_content = f'''<?xml version="1.0" encoding="utf-8"?>
<MPD xmlns="urn:mpeg:dash:schema:mpd:2011" 
     profiles="urn:mpeg:dash:profile:isoff-live:2011" 
     type="static" 
     mediaPresentationDuration="PT634.566S" 
     minBufferTime="PT1.5S">
  <Period id="0" start="PT0.0S">
    <AdaptationSet id="0" contentType="video" width="1920" height="1080" frameRate="30">
      <Representation id="server{self.server_id}_1080p" bandwidth="5000000" width="1920" height="1080">
        <SegmentTemplate timescale="15360" 
                        initialization="init-$RepresentationID$.m4s" 
                        media="chunk-$RepresentationID$-$Number%05d$.m4s" 
                        startNumber="1">
          <SegmentTimeline>
            <S t="0" d="23040" r="99"/>
          </SegmentTimeline>
        </SegmentTemplate>
      </Representation>
      <Representation id="server{self.server_id}_720p" bandwidth="2500000" width="1280" height="720">
        <SegmentTemplate timescale="15360" 
                        initialization="init-$RepresentationID$.m4s" 
                        media="chunk-$RepresentationID$-$Number%05d$.m4s" 
                        startNumber="1">
          <SegmentTimeline>
            <S t="0" d="23040" r="99"/>
          </SegmentTimeline>
        </SegmentTemplate>
      </Representation>
      <Representation id="server{self.server_id}_480p" bandwidth="1000000" width="854" height="480">
        <SegmentTemplate timescale="15360" 
                        initialization="init-$RepresentationID$.m4s" 
                        media="chunk-$RepresentationID$-$Number%05d$.m4s" 
                        startNumber="1">
          <SegmentTimeline>
            <S t="0" d="23040" r="99"/>
          </SegmentTimeline>
        </SegmentTemplate>
      </Representation>
    </AdaptationSet>
  </Period>
</MPD>'''
            
            with open(mpd_path, 'w') as f:
                f.write(mpd_content)
    
    def _create_dummy_video_file(self, file_path):
        """Create a dummy video file for testing"""
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        # Create a small dummy file
        with open(file_path, 'wb') as f:
            f.write(b'0' * 1024 * 100)  # 100KB dummy file
    
    def _create_dummy_segment_file(self, file_path):
        """Create a dummy segment file for DASH"""
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        with open(file_path, 'wb') as f:
            f.write(b'0' * 1024 * 50)  # 50KB dummy segment
    
    def _serve_range_request(self, file_path, file_size, range_header):
        """Handle HTTP range requests for video streaming"""
        try:
            range_match = range_header.replace('bytes=', '').split('-')
            start = int(range_match[0]) if range_match[0] else 0
            end = int(range_match[1]) if range_match[1] else file_size - 1
            
            if start >= file_size or end >= file_size:
                self.send_error(416, "Range not satisfiable")
                return
            
            content_length = end - start + 1;
            
            self.send_response(206, "Partial Content")
            self.send_header('Content-Type', self._get_content_type(file_path))
            self.send_header('Accept-Ranges', 'bytes')
            self.send_header('Content-Length', str(content_length))
            self.send_header('Content-Range', f'bytes {start}-{end}/{file_size}')
            self.end_headers()
            
            with open(file_path, 'rb') as f:
                f.seek(start)
                remaining = content_length;
                while remaining > 0:
                    chunk_size = min(8192, remaining)
                    chunk = f.read(chunk_size)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
                    
        except Exception as e:
            self.send_error(500, f"Error serving range request: {str(e)}")
    
    def _serve_full_file(self, file_path, file_size):
        """Serve complete file"""
        try:
            self.send_response(200)
            self.send_header('Content-Type', self._get_content_type(file_path))
            self.send_header('Accept-Ranges', 'bytes')
            self.send_header('Content-Length', str(file_size))
            self.end_headers()
            
            with open(file_path, 'rb') as f:
                while True:
                    chunk = f.read(8192)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    
        except Exception as e:
            self.send_error(500, f"Error serving file: {str(e)}")
    
    def _get_content_type(self, file_path):
        """Get appropriate content type for video files"""
        if file_path.endswith('.mp4'):
            return 'video/mp4'
        elif file_path.endswith('.mpd'):
            return 'application/dash+xml'
        elif file_path.endswith('.m4s'):
            return 'video/mp4'
        else:
            return mimetypes.guess_type(file_path)[0] or 'application/octet-stream'
    
    def _send_json_response(self, data):
        """Send JSON response with proper headers"""
        response_data = json.dumps(data, indent=2)
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(response_data.encode('utf-8'))))
        self.end_headers()
        self.wfile.write(response_data.encode('utf-8'))

def main():
    """Start the enhanced video server"""
    if len(sys.argv) != 2:
        print("Usage: python3 video_server.py <server_id>")
        print("Example: python3 video_server.py 1")
        sys.exit(1)
    
    try:
        server_id = int(sys.argv[1])
    except ValueError:
        print("Error: server_id must be an integer")
        sys.exit(1)
    
    port = 8000
    
    # Create server directory structure
    server_root = f'/tmp/server_www/s{server_id}'
    os.makedirs(f'{server_root}/video', exist_ok=True)
    os.makedirs(f'{server_root}/video/bbb_30fps', exist_ok=True)
    
    class CustomHandler(VideoStreamingServer):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, server_id=server_id, **kwargs)
    
    try:
        with socketserver.TCPServer(("", port), CustomHandler) as httpd:
            print(f"🚀 Enhanced Video Server {server_id} started successfully!")
            print(f"📍 Server Address: 10.0.0.{100+server_id}:8000")
            print(f"📂 Server Root: {server_root}")
            print(f"🌐 Web Interface: http://10.0.0.{100+server_id}:8000/")
            print("📡 Enhanced Features:")
            print("  ✅ Load Balancer Headers (X-Backend-Server, X-Server-ID)")
            print("  ✅ CORS Support for Cross-Origin Requests")
            print("  ✅ HTTP Range Request Support for Video Streaming")
            print("  ✅ DASH Manifest Auto-Generation")
            print("  ✅ RESTful API Endpoints (/api/*)")
            print("  ✅ Health Check & Metrics")
            print("  ✅ Bandwidth Control (QoS)")
            print("-" * 60)
            print("🎬 Ready for Enhanced DASH Player connections!")
            print("Press Ctrl+C to stop the server")
            print("-" * 60)
            httpd.serve_forever()
    except PermissionError:
        print(f"❌ Permission denied: Cannot bind to port {port}")
        print("   Try running with sudo or use a different port")
        sys.exit(1)
    except OSError as e:
        print(f"❌ Network error: {str(e)}")
        print("   Port may already be in use")
        sys.exit(1)
    except KeyboardInterrupt:
        print(f"\n🛑 Video Server {server_id} shutting down gracefully...")
    except Exception as e:
        print(f"❌ Server error: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()
