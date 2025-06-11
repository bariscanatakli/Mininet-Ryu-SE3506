#!/usr/bin/env python3

import http.server
import socketserver
import urllib.parse
import urllib.request
import json
import time
import random
import threading
import sys
import os
from datetime import datetime
import concurrent.futures
from collections import defaultdict
import queue

class WeightedRoundRobin:
    """Weighted Round Robin load balancing algorithm"""
    
    def __init__(self):
        # Server weights (higher = more requests)
        self.server_weights = {
            'http://10.0.0.101:8000': 3,  # High performance server
            'http://10.0.0.102:8000': 2,  # Medium performance 
            'http://10.0.0.103:8000': 2,  # Medium performance
            'http://10.0.0.104:8000': 2,  # Medium performance
            'http://10.0.0.105:8000': 1   # Lower performance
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
            # Filter healthy servers
            healthy_servers = [server for server in self.server_weights 
                             if self.server_health[server]['healthy']]
            
            if not healthy_servers:
                # If all servers are unhealthy, reset and try all
                for server in self.server_health:
                    self.server_health[server]['healthy'] = True
                    self.server_health[server]['failures'] = 0
                healthy_servers = list(self.server_weights.keys())
            
            # Update current weights
            for server in healthy_servers:
                self.current_weights[server] += self.server_weights[server]
            
            # Find server with highest current weight
            selected_server = max(healthy_servers, 
                                key=lambda s: self.current_weights[s])
            
            # Reduce selected server's current weight
            self.current_weights[selected_server] -= sum(
                self.server_weights[s] for s in healthy_servers
            )
            
            return selected_server
    
    def mark_server_failure(self, server):
        """Mark server as failed and potentially unhealthy"""
        with self.lock:
            self.server_health[server]['failures'] += 1
            
            # Mark unhealthy after 3 consecutive failures
            if self.server_health[server]['failures'] >= 3:
                self.server_health[server]['healthy'] = False
                print(f"Server {server} marked as unhealthy")
    
    def mark_server_success(self, server):
        """Mark server as successful"""
        with self.lock:
            self.server_health[server]['failures'] = 0
            self.server_health[server]['healthy'] = True

class ConnectionPool:
    """Simple connection pool for reduced latency"""
    
    def __init__(self, max_connections=20):
        self.max_connections = max_connections
        self.pools = defaultdict(queue.Queue)
        self.active_connections = defaultdict(int)
        self.lock = threading.Lock()
    
    def get_opener(self, server):
        """Get or create URL opener for server"""
        # For simplicity, we'll use a new opener each time
        # In production, you'd want to implement actual connection pooling
        return urllib.request.build_opener()

class LoadBalancerHandler(http.server.BaseHTTPRequestHandler):
    """High-performance Load Balancer Handler with weighted round-robin"""
    
    def __init__(self, *args, **kwargs):
        # Initialize load balancer components
        self.wrr = WeightedRoundRobin()
        self.connection_pool = ConnectionPool()
        
        # Performance metrics
        self.request_count = 0
        self.total_response_time = 0
        self.last_metrics_reset = time.time()
        self.metrics_lock = threading.Lock()
        
        # Static file serving
        self.static_root = '/tmp/lb_static_www'
        
        super().__init__(*args, **kwargs)
    
    def log_message(self, format, *args):
        """Optimized logging - minimal overhead"""
        if hasattr(self.server, 'verbose_logging') and self.server.verbose_logging:
            timestamp = datetime.now().strftime('%H:%M:%S')
            print(f"[{timestamp}] {format % args}")
    
    def do_GET(self):
        """Handle GET requests with optimized routing"""
        try:
            parsed_path = urllib.parse.urlparse(self.path)
            path = parsed_path.path
            
            # Quick routing for performance
            if path == '/favicon.ico':
                self.send_response(204)
                self.end_headers()
                return
            
            if path == '/metrics' or parsed_path.query.startswith('metrics'):
                self._handle_metrics()
                return
            
            if path == '/health' or parsed_path.query.startswith('health'):
                self._handle_health_check()
                return
            
            if path == '/' or path == '/index.html':
                self._serve_static_file('index.html')
                return
            
            if path.startswith('/static/') or path.endswith('.html') or path.endswith('.py'):
                filename = path.lstrip('/')
                self._serve_static_file(filename)
                return
            
            # High-performance proxy for backend requests
            self._fast_proxy_request()
            
        except Exception as e:
            self._send_error_response(500, f"Internal server error: {str(e)}")
    
    def do_HEAD(self):
        """Optimized HEAD request handling"""
        try:
            parsed_path = urllib.parse.urlparse(self.path)
            path = parsed_path.path
            
            if path == '/favicon.ico':
                self.send_response(204)
                self.end_headers()
                return
            
            if path == '/health' or path == '/metrics':
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                return
            
            self._fast_proxy_request(method='HEAD')
            
        except Exception as e:
            self._send_error_response(500, f"Internal server error: {str(e)}")
    
    def do_POST(self):
        """Handle POST requests"""
        try:
            self._fast_proxy_request(method='POST')
        except Exception as e:
            self._send_error_response(500, f"Internal server error: {str(e)}")
    
    def _handle_metrics(self):
        """Handle metrics requests with performance data"""
        try:
            with self.metrics_lock:
                current_time = time.time()
                time_window = current_time - self.last_metrics_reset
                
                # Calculate RPS
                rps = self.request_count / time_window if time_window > 0 else 0
                
                # Calculate average response time
                avg_response_time = (self.total_response_time / self.request_count 
                                   if self.request_count > 0 else 0)
                
                # Create a serializable copy of server health
                server_health_copy = {}
                for server, health in self.wrr.server_health.items():
                    server_health_copy[server] = {
                        'healthy': health['healthy'],
                        'failures': health['failures'],
                        'last_check': health['last_check']
                    }
                
                metrics = {
                    "timestamp": current_time,
                    "requests_per_second": round(rps, 2),
                    "avg_response_time_ms": round(avg_response_time, 2),
                    "total_requests": self.request_count,
                    "time_window_seconds": round(time_window, 1),
                    "server_weights": self.wrr.server_weights,
                    "server_health": server_health_copy,
                    "current_weights": dict(self.wrr.current_weights)  # Convert to regular dict for serialization
                }
            
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Cache-Control', 'no-cache')
            self.end_headers()
            
            response_data = json.dumps(metrics)
            self.wfile.write(response_data.encode())
            
        except Exception as e:
            print(f"Metrics error: {str(e)}")
            self._send_error_response(500, f"Metrics error: {str(e)}")
    
    def _handle_health_check(self):
        """Fast health check response"""
        try:
            health_status = {
                "status": "healthy",
                "timestamp": time.time(),
                "load_balancer": "running",
                "algorithm": "weighted_round_robin",
                "target_rps": 100,
                "servers": len(self.wrr.server_weights)
            }
            
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Cache-Control', 'no-cache')
            self.end_headers()
            
            response_data = json.dumps(health_status)
            self.wfile.write(response_data.encode())
            
        except Exception as e:
            self._send_error_response(500, f"Health check error: {str(e)}")
    
    def _serve_static_file(self, filename):
        """Optimized static file serving"""
        try:
            file_path = os.path.join(self.static_root, filename)
            
            if not os.path.exists(file_path):
                self._send_error_response(404, f"File not found: {filename}")
                return
            
            # Determine content type quickly
            content_type = 'text/html'
            if filename.endswith('.py'):
                content_type = 'text/plain'
            elif filename.endswith('.js'):
                content_type = 'application/javascript'
            elif filename.endswith('.css'):
                content_type = 'text/css'
            elif filename.endswith('.json'):
                content_type = 'application/json'
            
            # Read and serve file
            with open(file_path, 'rb') as f:
                content = f.read()
            
            self.send_response(200)
            self.send_header('Content-Type', content_type)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Cache-Control', 'public, max-age=300')  # 5 min cache
            self.send_header('Content-Length', str(len(content)))
            self.end_headers()
            
            self.wfile.write(content)
            
        except Exception as e:
            self._send_error_response(500, f"Error serving file: {str(e)}")
    
    def _fast_proxy_request(self, method='GET'):
        """High-performance proxy with weighted round-robin"""
        start_time = time.time()
        
        try:
            # Get server using weighted round-robin
            server_url = self.wrr.get_next_server()
            target_url = server_url + self.path
            
            # Create optimized request
            req_data = None
            if method == 'POST':
                content_length = int(self.headers.get('Content-Length', 0))
                if content_length > 0:
                    req_data = self.rfile.read(content_length)
            
            req = urllib.request.Request(target_url, data=req_data, method=method)
            
            # Copy essential headers only (for performance)
            essential_headers = ['content-type', 'authorization', 'user-agent']
            for header, value in self.headers.items():
                if header.lower() in essential_headers:
                    req.add_header(header, value)
            
            # Make request with shorter timeout for high throughput
            try:
                with urllib.request.urlopen(req, timeout=5) as response:
                    # Mark server as successful
                    self.wrr.mark_server_success(server_url)
                    
                    # Send response headers
                    self.send_response(response.status)
                    
                    # Copy essential response headers
                    for header, value in response.headers.items():
                        if header.lower() not in ['connection', 'transfer-encoding']:
                            self.send_header(header, value)
                    
                    # Add performance headers - ensure server name is properly extracted
                    self.send_header('Access-Control-Allow-Origin', '*')
                    self.send_header('X-Load-Balancer', 'weighted-round-robin')
                    
                    # Extract server hostname from URL correctly
                    server_host = server_url.split('//')[1] if '//' in server_url else server_url
                    self.send_header('X-Backend-Server', server_host)
                    
                    self.end_headers()
                    
                    # Stream response body for better performance
                    if method != 'HEAD':
                        while True:
                            chunk = response.read(8192)  # 8KB chunks
                            if not chunk:
                                break
                            self.wfile.write(chunk)
                    
                    # Update metrics
                    response_time = (time.time() - start_time) * 1000
                    self._update_metrics(response_time)
                    
            except urllib.error.HTTPError as e:
                # Mark server failure but still forward response
                self.wrr.mark_server_failure(server_url)
                
                self.send_response(e.code)
                self.send_header('Content-Type', 'text/plain')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                
                if method != 'HEAD':
                    error_msg = f"Backend server error: {e.code} {e.reason}"
                    self.wfile.write(error_msg.encode())
                    
            except Exception as e:
                # Network error - mark server failure
                self.wrr.mark_server_failure(server_url)
                self._send_error_response(502, f"Backend server unavailable: {str(e)}")
                
        except Exception as e:
            self._send_error_response(500, f"Load balancer error: {str(e)}")
    
    def _update_metrics(self, response_time_ms):
        """Update performance metrics"""
        with self.metrics_lock:
            self.request_count += 1
            self.total_response_time += response_time_ms
            
            # Reset metrics every 60 seconds for current window
            current_time = time.time()
            if current_time - self.last_metrics_reset > 60:
                self.request_count = 1
                self.total_response_time = response_time_ms
                self.last_metrics_reset = current_time
    
    def _send_error_response(self, code, message):
        """Fast error response"""
        try:
            self.send_response(code)
            self.send_header('Content-Type', 'text/plain')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Content-Length', str(len(message.encode())))
            self.end_headers()
            self.wfile.write(message.encode())
        except:
            pass

class HighPerformanceTCPServer(socketserver.ThreadingTCPServer):
    """High-performance TCP Server optimized for 100+ RPS"""
    
    allow_reuse_address = True
    daemon_threads = True  # Don't wait for threads to finish on shutdown
    
    def __init__(self, *args, **kwargs):
        self.start_time = time.time()
        self.verbose_logging = False  # Disable verbose logging for performance
        
        # Optimize for high concurrency
        self.request_queue_size = 100  # Increase queue size
        
        super().__init__(*args, **kwargs)
    
    def server_bind(self):
        """Optimize socket for high performance"""
        import socket
        
        # Set socket options for better performance
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
        
        # Optimize for low latency
        self.socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        
        super().server_bind()

def main():
    """Main function optimized for high throughput"""
    PORT = 8000
    
    print(f"Starting High-Performance Load Balancer on port {PORT}")
    print(f"Algorithm: Weighted Round Robin")
    print(f"Target: 100+ requests/second with low latency")
    print(f"Server weights: S1=3, S2=2, S3=2, S4=2, S5=1")
    print(f"Metrics endpoint: /metrics")
    print(f"Health check: /health")
    print("-" * 60)
    
    try:
        with HighPerformanceTCPServer(("", PORT), LoadBalancerHandler) as httpd:
            print(f"✅ Load balancer started successfully on port {PORT}")
            print("🚀 Ready for high-throughput traffic")
            httpd.serve_forever()
            
    except KeyboardInterrupt:
        print("\n🛑 Shutting down load balancer...")
    except Exception as e:
        print(f"❌ Error starting load balancer: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()
