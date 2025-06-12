#!/usr/bin/env python3
import http.server
import socketserver
import urllib.request
import urllib.parse
import threading
import time
import json
import socket
import queue
import os
from datetime import datetime
from collections import defaultdict

class WeightedRoundRobin:
    """Weighted Round Robin load balancing algorithm for 8 servers"""
    
    def __init__(self):
        # Server weights optimized for 8 servers (higher = more requests)
        self.server_weights = {
            'http://10.0.0.101:8000': 4,  # Primary server - highest load
            'http://10.0.0.102:8000': 3,  # Secondary servers
            'http://10.0.0.103:8000': 3,
            'http://10.0.0.104:8000': 3,
            'http://10.0.0.105:8000': 2,  # Tertiary servers
            'http://10.0.0.106:8000': 2,
            'http://10.0.0.107:8000': 2,
            'http://10.0.0.108:8000': 1   # Backup server - lowest load
        }
        
        # Current weights for algorithm
        self.current_weights = {server: 0 for server in self.server_weights}
        self.lock = threading.Lock()
        
        # Server health tracking
        self.server_health = {server: {'healthy': True, 'last_check': 0, 'failures': 0} 
                             for server in self.server_weights}
    
    def get_next_server(self):
        """Get next server using weighted round-robin algorithm"""
        with self.lock:
            # Find server with highest current weight
            max_weight = -1
            selected_server = None
            
            for server, weight in self.current_weights.items():
                if (self.server_health[server]['healthy'] and 
                    weight > max_weight):
                    max_weight = weight
                    selected_server = server
            
            if selected_server is None:
                # Fallback to first healthy server
                for server in self.server_weights:
                    if self.server_health[server]['healthy']:
                        selected_server = server
                        break
            
            if selected_server:
                # Update weights
                self.current_weights[selected_server] -= max(self.current_weights.values())
                for server in self.current_weights:
                    self.current_weights[server] += self.server_weights[server]
            
            return selected_server
    
    def mark_server_failure(self, server):
        """Mark server as failed and potentially unhealthy"""
        with self.lock:
            if server in self.server_health:
                self.server_health[server]['failures'] += 1
                if self.server_health[server]['failures'] >= 3:
                    self.server_health[server]['healthy'] = False
                    print(f"Server {server} marked as unhealthy")
    
    def mark_server_success(self, server):
        """Mark server as successful"""
        with self.lock:
            if server in self.server_health:
                self.server_health[server]['failures'] = 0
                self.server_health[server]['healthy'] = True

class ConnectionPool:
    """Simple connection pool for reduced latency"""
    
    def __init__(self, max_connections=30):  # Increased for 8 servers
        self.max_connections = max_connections
        self.pools = defaultdict(queue.Queue)
        self.active_connections = defaultdict(int)
        self.lock = threading.Lock()
    
    def get_opener(self, server):
        """Get or create URL opener for server"""
        return urllib.request.build_opener()

class LoadBalancerHandler(http.server.BaseHTTPRequestHandler):
    """High-performance Load Balancer Handler with 8-server weighted round-robin"""
    
    def __init__(self, *args, **kwargs):
        self.wrr = WeightedRoundRobin()
        self.connection_pool = ConnectionPool()
        
        # Performance metrics
        self.request_count = 0
        self.total_response_time = 0
        self.last_metrics_reset = time.time()
        self.metrics_lock = threading.Lock()
        
        # Static file serving
        self.static_dir = '/tmp/lb_static_www'
        os.makedirs(self.static_dir, exist_ok=True)
        
        super().__init__(*args, **kwargs)
    
    def log_message(self, format, *args):
        # Disable default logging for performance
        pass
    
    def do_GET(self):
        self._fast_proxy_request('GET')
    
    def do_HEAD(self):
        self._fast_proxy_request('HEAD')
    
    def do_POST(self):
        self._fast_proxy_request('POST')
    
    def _handle_metrics(self):
        """Return load balancer metrics"""
        with self.metrics_lock:
            uptime = time.time() - self.last_metrics_reset
            avg_response_time = (self.total_response_time / max(self.request_count, 1))
            
            metrics = {
                'total_requests': self.request_count,
                'uptime_seconds': uptime,
                'requests_per_second': self.request_count / max(uptime, 1),
                'average_response_time_ms': avg_response_time,
                'server_health': dict(self.wrr.server_health),
                'server_weights': dict(self.wrr.server_weights),
                'active_servers': sum(1 for s in self.wrr.server_health.values() if s['healthy'])
            }
        
        response = json.dumps(metrics, indent=2).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(response)))
        self.end_headers()
        self.wfile.write(response)
    
    def _handle_health_check(self):
        """Health check endpoint"""
        healthy_servers = [s for s, h in self.wrr.server_health.items() if h['healthy']]
        health_status = {
            'status': 'healthy' if len(healthy_servers) > 0 else 'unhealthy',
            'healthy_servers': len(healthy_servers),
            'total_servers': len(self.wrr.server_health),
            'load_balancer': 'operational'
        }
        
        response = json.dumps(health_status, indent=2).encode()
        status_code = 200 if len(healthy_servers) > 0 else 503
        
        self.send_response(status_code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(response)))
        self.end_headers()
        self.wfile.write(response)
    
    def _serve_static_file(self, filename):
        """Serve static files"""
        filepath = os.path.join(self.static_dir, filename)
        
        if not os.path.exists(filepath):
            self._send_error_response(404, 'File not found')
            return
        
        try:
            with open(filepath, 'rb') as f:
                content = f.read()
            
            # Determine content type
            if filename.endswith('.html'):
                content_type = 'text/html'
            elif filename.endswith('.js'):
                content_type = 'application/javascript'
            elif filename.endswith('.css'):
                content_type = 'text/css'
            elif filename.endswith('.ico'):
                content_type = 'image/x-icon'
            else:
                content_type = 'application/octet-stream'
            
            self.send_response(200)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(content)))
            self.send_header('Cache-Control', 'no-cache')
            self.end_headers()
            self.wfile.write(content)
            
        except Exception as e:
            self._send_error_response(500, f'Error serving file: {str(e)}')
    
    def _fast_proxy_request(self, method='GET'):
        """High-performance proxy with 8-server load balancing"""
        start_time = time.time()
        
        try:
            # Handle special endpoints
            if self.path == '/metrics':
                self._handle_metrics()
                return
            elif self.path == '/health':
                self._handle_health_check()
                return
            elif self.path in ['/', '/dashplayer.html']:
                self._serve_static_file('dashplayer.html')
                return
            elif self.path == '/favicon.ico':
                self._serve_static_file('favicon.ico')
                return
            
            # Get next server using weighted round-robin
            target_server = self.wrr.get_next_server()
            
            if not target_server:
                self._send_error_response(503, 'No healthy servers available')
                return
            
            # Build target URL
            target_url = f"{target_server}{self.path}"
            if self.path.startswith('/?'):
                target_url = f"{target_server}/{self.path[2:]}"
            
            # Create request
            req = urllib.request.Request(target_url, method=method)
            
            # Copy headers (excluding host)
            for header, value in self.headers.items():
                if header.lower() not in ['host', 'connection']:
                    req.add_header(header, value)
            
            # Add POST data if present
            content_length = self.headers.get('Content-Length')
            if content_length and method == 'POST':
                post_data = self.rfile.read(int(content_length))
                req.data = post_data
            
            # Make request with timeout
            opener = self.connection_pool.get_opener(target_server)
            
            try:
                with opener.open(req, timeout=10) as response:
                    # Send response status
                    self.send_response(response.getcode())
                    
                    # Copy response headers and add backend server info
                    for header, value in response.headers.items():
                        if header.lower() not in ['connection', 'transfer-encoding']:
                            self.send_header(header, value)
                    
                    self.send_header('X-Backend-Server', target_server.split('//')[1])
                    self.send_header('X-Load-Balancer', 'Enhanced-8-Server')
                    self.end_headers()
                    
                    # Stream response data
                    if method != 'HEAD':
                        while True:
                            chunk = response.read(8192)
                            if not chunk:
                                break
                            self.wfile.write(chunk)
                
                # Mark server as successful
                self.wrr.mark_server_success(target_server)
                
            except Exception as e:
                print(f"Error with server {target_server}: {e}")
                self.wrr.mark_server_failure(target_server)
                self._send_error_response(502, f'Backend server error: {str(e)}')
                return
            
            # Update performance metrics
            response_time = (time.time() - start_time) * 1000
            self._update_metrics(response_time)
            
        except Exception as e:
            print(f"Load balancer error: {e}")
            self._send_error_response(500, f'Load balancer error: {str(e)}')
    
    def _update_metrics(self, response_time_ms):
        """Update performance metrics"""
        with self.metrics_lock:
            self.request_count += 1
            self.total_response_time += response_time_ms
    
    def _send_error_response(self, code, message):
        """Send error response"""
        try:
            self.send_response(code)
            self.send_header('Content-Type', 'text/plain')
            self.end_headers()
            self.wfile.write(message.encode())
        except:
            pass

class HighPerformanceTCPServer(socketserver.ThreadingTCPServer):
    """High-performance TCP Server optimized for 8-server 100+ RPS"""
    
    allow_reuse_address = True
    daemon_threads = True
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.request_queue_size = 50  # Increased for higher load
    
    def server_bind(self):
        # Set socket options for better performance
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        super().server_bind()

def main():
    """Main function optimized for 8-server high throughput"""
    PORT = 8000
    
    print(f"🚀 Starting High-Performance Load Balancer on port {PORT}")
    print(f"📊 Algorithm: Weighted Round Robin (8 Servers)")
    print(f"🎯 Target: 100+ requests/second with low latency")
    print(f"⚖️  Server weights: S1=4, S2-S4=3, S5-S7=2, S8=1")
    print(f"📈 Metrics endpoint: http://10.0.0.100:8000/metrics")
    print(f"💚 Health check: http://10.0.0.100:8000/health")
    print(f"🎬 Video player: http://10.0.0.100:8000/dashplayer.html")
    print("-" * 70)
    
    try:
        with HighPerformanceTCPServer(("", PORT), LoadBalancerHandler) as httpd:
            print(f"✅ Load balancer serving 8 servers at port {PORT}")
            print(f"🔗 Server pool: 10.0.0.101-108:8000")
            print(f"⏰ Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            httpd.serve_forever()
            
    except KeyboardInterrupt:
        print(f"\n🛑 Load balancer stopped at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    except Exception as e:
        print(f"❌ Load balancer error: {e}")

if __name__ == "__main__":
    main()