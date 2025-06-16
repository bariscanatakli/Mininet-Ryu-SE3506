#!/usr/bin/env python3
from datetime import datetime
from collections import defaultdict
import http.server
import socketserver
import threading
import queue
import urllib.request
import time
import os
import json
import socket
import urllib.parse
import queue
import statistics

class WeightedRoundRobin:
    """Weighted Round Robin load balancing algorithm for 8 servers"""
    
    def __init__(self, config_file=None):
        # Default server weights for 8 servers (higher = more requests)
        default_servers = {
            'http://10.0.0.101:8000': 4,  # Primary server - highest load
            'http://10.0.0.102:8000': 3,  # Secondary servers
            'http://10.0.0.103:8000': 3,
            'http://10.0.0.104:8000': 3,
            'http://10.0.0.105:8000': 2,  # Tertiary servers
            'http://10.0.0.106:8000': 2,
            'http://10.0.0.107:8000': 2,
            'http://10.0.0.108:8000': 1   # Backup server - lowest load
        }
        
        # Load configuration from file if provided
        if config_file and os.path.exists(config_file):
            try:
                with open(config_file, 'r') as f:
                    config = json.load(f)
                    self.server_weights = {}
                    for i, server in enumerate(config.get('servers', [])):
                        address = server.get('address', f'10.0.0.{101+i}')
                        port = server.get('port', 8000)
                        weight = server.get('weight', 2)
                        self.server_weights[f'http://{address}:{port}'] = weight
                    print(f"Loaded {len(self.server_weights)} servers from config")
            except Exception as e:
                print(f"Error loading config: {e}, using defaults")
                self.server_weights = default_servers
        else:
            self.server_weights = default_servers
        
        # Current weights for algorithm - start with base weights
        self.current_weights = {server: weight for server, weight in self.server_weights.items()}
        self.lock = threading.Lock()
        
        # Server health tracking
        self.server_health = {server: {'healthy': True, 'last_check': 0, 'failures': 0} 
                             for server in self.server_weights}
        
        print(f"Initialized WRR with servers: {list(self.server_weights.keys())}")
        print(f"Server weights: {self.server_weights}")

    def get_next_server(self):
        """Get next server using weighted round-robin algorithm"""
        with self.lock:
            # Find healthy servers
            healthy_servers = [s for s in self.server_weights if self.server_health[s]['healthy']]
            
            if not healthy_servers:
                print("No healthy servers available!")
                return None
            
            # Find server with highest current weight among healthy servers
            max_weight = -1
            selected_server = None
            
            for server in healthy_servers:
                if self.current_weights[server] > max_weight:
                    max_weight = self.current_weights[server]
                    selected_server = server
            
            if selected_server is None:
                print("No server selected, resetting weights")
                # Reset all current weights to base weights for healthy servers
                for server in healthy_servers:
                    self.current_weights[server] = self.server_weights[server]
                # Select the first healthy server with highest weight
                selected_server = max(healthy_servers, key=lambda s: self.server_weights[s])
            
            # Decrease selected server's current weight by 1
            self.current_weights[selected_server] -= 1
            
            # If all current weights are 0 or negative, reset them
            if all(self.current_weights[s] <= 0 for s in healthy_servers):
                for server in healthy_servers:
                    self.current_weights[server] = self.server_weights[server]
            
            return selected_server
    
    def mark_server_failure(self, server):
        """Mark server as failed and potentially unhealthy"""
        with self.lock:
            if server in self.server_health:
                self.server_health[server]['failures'] += 1
                self.server_health[server]['last_check'] = time.time()
                # Mark unhealthy after 3 failures
                if self.server_health[server]['failures'] >= 3:
                    self.server_health[server]['healthy'] = False
    
    def mark_server_success(self, server):
        """Mark server as successful"""
        with self.lock:
            if server in self.server_health:
                self.server_health[server]['failures'] = max(0, self.server_health[server]['failures'] - 1)
                self.server_health[server]['healthy'] = True
                self.server_health[server]['last_check'] = time.time()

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
    
    # Class-level shared metrics
    request_count = 0
    total_response_time = 0
    last_metrics_reset = time.time()
    metrics_lock = threading.Lock()
    wrr = None
    connection_pool = None
    
    def __init__(self, *args, **kwargs):
        if LoadBalancerHandler.wrr is None:
            # Try to load from config file
            config_file = '/tmp/lb_config.json'
            LoadBalancerHandler.wrr = WeightedRoundRobin(config_file)
        if LoadBalancerHandler.connection_pool is None:
            LoadBalancerHandler.connection_pool = ConnectionPool()
        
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
        """Return load balancer metrics with proper error handling"""
        try:
            with LoadBalancerHandler.metrics_lock:
                uptime = time.time() - LoadBalancerHandler.last_metrics_reset
                # Prevent division by zero
                safe_request_count = max(LoadBalancerHandler.request_count, 1)
                safe_uptime = max(uptime, 1)
                
                avg_response_time = LoadBalancerHandler.total_response_time / safe_request_count
                
                # Ensure server health data is available
                server_health = {}
                if LoadBalancerHandler.wrr and hasattr(LoadBalancerHandler.wrr, 'server_health'):
                    server_health = dict(LoadBalancerHandler.wrr.server_health)
                
                # Ensure server weights data is available  
                server_weights = {}
                if LoadBalancerHandler.wrr and hasattr(LoadBalancerHandler.wrr, 'server_weights'):
                    server_weights = dict(LoadBalancerHandler.wrr.server_weights)
                
                # Count healthy servers safely
                active_servers = 0
                if server_health:
                    active_servers = sum(1 for s in server_health.values() if s.get('healthy', False))
                
                metrics = {
                    'total_requests': LoadBalancerHandler.request_count,
                    'uptime_seconds': round(uptime, 2),
                    'requests_per_second': round(LoadBalancerHandler.request_count / safe_uptime, 2),
                    'avg_response_time_ms': round(avg_response_time, 2),
                    'server_health': server_health,
                    'server_weights': server_weights,
                    'active_servers': active_servers,
                    'total_servers': len(server_weights),
                    'timestamp': time.time(),
                    'status': 'operational'
                }
            
            response = json.dumps(metrics, indent=2).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(response)))
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
            self.end_headers()
            self.wfile.write(response)
            
        except Exception as e:
            # Handle any errors in metrics generation
            error_response = {
                'error': 'Metrics generation failed',
                'message': str(e),
                'timestamp': time.time(),
                'status': 'error'
            }
            
            response = json.dumps(error_response, indent=2).encode('utf-8')
            self.send_response(500)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(response)))
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(response)
    
    def _handle_health_check(self):
        """Health check endpoint"""
        healthy_servers = [s for s, h in LoadBalancerHandler.wrr.server_health.items() if h['healthy']]
        health_status = {
            'status': 'healthy' if len(healthy_servers) > 0 else 'unhealthy',
            'healthy_servers': len(healthy_servers),
            'total_servers': len(LoadBalancerHandler.wrr.server_health),
            'load_balancer': 'operational',
            'timestamp': time.time()
        }
        
        response = json.dumps(health_status, indent=2).encode()
        status_code = 200 if len(healthy_servers) > 0 else 503
        
        self.send_response(status_code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(response)))
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(response)
    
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
            #todo: ESKİ HALİ! elif self.path in ['/', '/dashplayer.html']:
            elif self.path in ['/dashplayer.html']:
                self._serve_static_file('dashplayer.html')
                return
            elif self.path == '/favicon.ico':
                self._serve_static_file('favicon.ico')
                return
            elif self.path.startswith('/api/qos/'):
                self._handle_qos_request()
                return
            elif self.path == '/api/test/servers':
                self._handle_test_servers()
                return
            
            # Get next server using weighted round-robin
            target_server = LoadBalancerHandler.wrr.get_next_server()
            
            if not target_server:
                self._send_error_response(503, 'No healthy servers available')
                return
            
            # Build target URL - preserve the exact path
            target_url = f"{target_server}{self.path}"
            
            # Create and send request
            req = urllib.request.Request(target_url, method=method)
            
            # Copy headers (excluding problematic ones)
            for header, value in self.headers.items():
                if header.lower() not in ['host', 'connection', 'content-length']:
                    req.add_header(header, value)
            
            # Handle POST data
            content_length = self.headers.get('Content-Length')
            if content_length and method in ['POST', 'PUT']:
                data = self.rfile.read(int(content_length))
                req.data = data
            
            # Make request to backend server
            with urllib.request.urlopen(req, timeout=10) as response:
                # Send response status
                self.send_response(response.getcode())
                
                # Copy response headers
                for header, value in response.headers.items():
                    if header.lower() not in ['connection', 'transfer-encoding']:
                        self.send_header(header, value)
                
                # Add load balancer headers
                self.send_header('X-Load-Balancer', '10.0.0.100:8000')
                self.send_header('X-Backend-Server', target_server)
                self.end_headers()
                
                # Copy response body
                self.wfile.write(response.read())
                
                # Mark server as successful
                LoadBalancerHandler.wrr.mark_server_success(target_server)
                
                # Update metrics
                response_time = (time.time() - start_time) * 1000
                self._update_metrics(response_time)
                
        except Exception as e:
            if 'target_server' in locals():
                LoadBalancerHandler.wrr.mark_server_failure(target_server)
            self._send_error_response(502, f'Backend error: {str(e)}')
    
    def _handle_test_servers(self):
        """Handle server testing requests from the dashboard"""
        try:
            # Test all servers and return their status
            server_results = []
            
            for server_url in LoadBalancerHandler.wrr.server_weights.keys():
                try:
                    # Test server connectivity
                    test_url = f"{server_url}/api/status"
                    response = urllib.request.urlopen(test_url, timeout=3)
                    
                    if response.getcode() == 200:
                        data = json.loads(response.read().decode('utf-8'))
                        server_results.append({
                            'server': server_url,
                            'status': 'online',
                            'server_id': data.get('server_id', 'unknown'),
                            'uptime': data.get('uptime', 0),
                            'requests_served': data.get('requests_served', 0)
                        })
                    else:
                        server_results.append({
                            'server': server_url,
                            'status': 'error',
                            'error': f'HTTP {response.getcode()}'
                        })
                        
                except Exception as e:
                    server_results.append({
                        'server': server_url,
                        'status': 'offline',
                        'error': str(e)
                    })
            
            result = {
                'total_servers': len(server_results),
                'online_servers': len([s for s in server_results if s['status'] == 'online']),
                'servers': server_results,
                'timestamp': time.time()
            }
            
            response_data = json.dumps(result, indent=2).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(response_data)))
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(response_data)
            
        except Exception as e:
            self._send_error_response(500, f'Server test error: {str(e)}')

    # ...existing code...
    
    def _update_metrics(self, response_time_ms):
        """Update performance metrics"""
        with LoadBalancerHandler.metrics_lock:
            LoadBalancerHandler.request_count += 1
            LoadBalancerHandler.total_response_time += response_time_ms
    
    def _send_error_response(self, code, message):
        """Send error response"""
        try:
            self.send_response(code)
            self.send_header('Content-Type', 'text/plain')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(message.encode())
        except:
            pass
    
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
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(content)
            
        except Exception as e:
            self._send_error_response(500, f'Error serving file: {str(e)}')
            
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
    import argparse
    
    parser = argparse.ArgumentParser(description='Enhanced Load Balancer')
    parser.add_argument('-c', '--config', help='Configuration file path')
    args, unknown = parser.parse_known_args()
    
    PORT = 8000
    
    print(f"🚀 Starting High-Performance Load Balancer on port {PORT}")
    print(f"📊 Algorithm: Weighted Round Robin (8 Servers)")
    print(f"🎯 Target: 100+ requests/second with low latency")
    
    # Initialize with config if provided
    if args.config:
        print(f"📄 Loading configuration from: {args.config}")
        LoadBalancerHandler.wrr = WeightedRoundRobin(args.config)
    
    print(f"⚖️  Server weights configured")
    print(f"📈 Metrics endpoint: http://10.0.0.100:8000/metrics")
    print(f"💚 Health check: http://10.0.0.100:8000/health")
    print(f"🎬 Video player: http://10.0.0.100:8000/dashplayer.html")
    print("-" * 70)
    
    try:
        with HighPerformanceTCPServer(("", PORT), LoadBalancerHandler) as httpd:
            print(f"✅ Load balancer serving servers at port {PORT}")
            if LoadBalancerHandler.wrr:
                servers = list(LoadBalancerHandler.wrr.server_weights.keys())
                print(f"🔗 Server pool: {', '.join([s.split('//')[1] for s in servers])}")
            print(f"⏰ Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            httpd.serve_forever()
            
    except KeyboardInterrupt:
        print(f"\n🛑 Load balancer stopped at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    except Exception as e:
        print(f"❌ Load balancer error: {e}")

if __name__ == "__main__":
    main()