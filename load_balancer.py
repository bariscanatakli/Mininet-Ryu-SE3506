#!/usr/bin/env python3

import http.server
import random
import socketserver
import urllib.request
import urllib.parse
import threading
import heapq
from collections import deque, defaultdict
import sys
import os
import json

# Bu değişkenler komut satırı argümanları olarak veya ortam değişkenleri olarak ayarlanacak
# Varsayılan değerler, hata durumunda çalışabilmek için eklendi.


# DEBUG_FILE, programın çıktısını yazacağı dosya.
# Genellikle /tmp/loadbalancer_debug.log olarak ayarlanır.
# Dosya açma işlemi main içinde yapılacak, böylece argümanlar hazır olur.
DEBUG_FILE = None

STATIC_FILES_MAP = {
    "/": "index.html",
    "/dashboard": "index.html",
    "/dashboard/": "index.html",
    "/simple_player.html": "simple_player.html",
    "/enhanced_player.html": "enhanced_player.html",
    "/network_stats.html": "network_stats.html",
    "/dash.all.debug.js": "dash.all.debug.js"
}

# Correct MIME types for DASH streaming
CONTENT_TYPES = {
    ".html": "text/html",
    ".js": "application/javascript",
    ".mpd": "application/dash+xml",
    ".m4s": "video/iso.segment",
    ".m4v": "video/mp4",
    ".mp4": "video/mp4"
}

#? Options: "random", "round", "wrr", "shortest", "best"
LB_MODE = "round"
SERVERS = [] # Bu, dışarıdan JSON olarak gelecek
LB_STATIC_ROOT = "." # Bu da dışarıdan gelecek
current_server = 0
#todo: conf JSON'dan gelecek ve graph_data
weighted_server_list = []
GRAPH_DATA = []
wrr_index = 0  
server_lock = threading.Lock()

def get_file_extension(path):
    """Get file extension from path"""
    for ext in ['.mpd', '.m4s', '.m4v', '.mp4', '.html', '.js']:
        if path.lower().endswith(ext):
            return ext
    return None

class CORSLoadBalancer(http.server.BaseHTTPRequestHandler):
    
    #? <==Load Balancing algorithms ==>
    #* returns: int
    def randomLB(self, server_list):
        rand_index = random.randint(0, len(server_list) - 1)
        return rand_index
    
    #* returns: int
    def roundRobinLB(self, server_list):
        global current_server
        index = current_server
        current_server = (current_server + 1) % len(server_list)
        return index
        
    #* returns: int    
    def weightedRoundRobinLB(self):
        global wrr_index
        if not weighted_server_list:
            return 0  # fallback
        index = weighted_server_list[wrr_index]
        wrr_index = (wrr_index + 1) % len(weighted_server_list)
        return index

    #* returns: list[int]	
    def shortestPathMinHop(self, graph, source_id, target_id):
        adj = defaultdict(list)
        for edge in graph["edges"]:
            adj[edge["from"]].append(edge["to"])
            adj[edge["to"]].append(edge["from"])  # çift yönlü ise

        visited = set()
        queue = deque([(source_id, [source_id])])

        while queue:
            node, path = queue.popleft()
            if node == target_id:
                return path
            visited.add(node)
            for neighbor in adj[node]:
                if neighbor not in visited:
                    queue.append((neighbor, path + [neighbor]))

        return None  # ulaşamıyorsa

    #* returns: tuple(path: list[int], weight: int)
    def bestWayMinWeight(self, graph, source_id, target_id):
        adj = defaultdict(list)
        for edge in graph["edges"]:
            adj[edge["from"]].append((edge["to"], edge["weight"]))
            adj[edge["to"]].append((edge["from"], edge["weight"]))  # çift yönlü ise

        heap = [(0, source_id, [source_id])]  # (toplam_ağırlık, node, yol)
        visited = {}

        while heap:
            total_weight, node, path = heapq.heappop(heap)
            if node == target_id:
                return path, total_weight
            if node in visited and visited[node] <= total_weight:
                continue
            visited[node] = total_weight
            for neighbor, weight in adj[node]:
                heapq.heappush(heap, (total_weight + weight, neighbor, path + [neighbor]))

        return None, float('inf')  # ulaşamıyorsa

    #? <==============================>
    def log_message(self, format, *args):
        # Eğer DEBUG_FILE ayarlıysa oraya yaz, yoksa standart çıktıya.
        output_stream = DEBUG_FILE if DEBUG_FILE else sys.stdout
        print(f"LB Access: {self.client_address[0]} - {format % args}", file=output_stream, flush=True)

    def end_headers(self):
        # Add CORS headers to all responses
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS, HEAD')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization, Range, X-Requested-With')
        self.send_header('Access-Control-Expose-Headers', 'Content-Range, Accept-Ranges, Content-Length')
        super().end_headers()
    
    def do_OPTIONS(self):
        """Handle CORS preflight requests"""
        self.send_response(200)
        self.end_headers()
    
    def do_HEAD(self):
        """Handle HEAD requests - same as GET but without body"""
        self._handle_request(include_body=False)
    
    def do_GET(self):
        """Handle GET requests"""
        self._handle_request(include_body=True)
    
    def _handle_request(self, include_body=True):
        global current_server
        path = self.path
        parsed_url = urllib.parse.urlparse(path)
        base_path = parsed_url.path
        
        # DEBUG_FILE'ın varlığından emin olun
        output_stream = DEBUG_FILE if DEBUG_FILE else sys.stdout
        print(f"LB: Received {self.command} request for {path}", file=output_stream, flush=True)
        
        # Serve dashboard files locally
        if base_path in STATIC_FILES_MAP:
            self._serve_static_file(base_path, include_body)
            return
        
        # Proxy to backend servers with load balancing
        with server_lock:
            # SERVERS listesinin boş olup olmadığını kontrol edin
            if not SERVERS:
                print("LB Error: SERVERS list is empty. Cannot proxy.", file=output_stream, flush=True)
                self._serve_error_page("Load Balancer is not configured with backend servers.", include_body)
                return

            #! eski hali
            # index = current_server
            # server_url = SERVERS[index]
            # current_server = (current_server + 1) % len(SERVERS)
            # print(f"LB: Proxying {path} to {server_url} (Server {index + 1})")


            #todo: burası yeni algoritmalarla şekillenecek
            if LB_MODE == "random":
                index = self.randomLB(SERVERS)
            elif LB_MODE == "round":
                index = self.roundRobinLB(SERVERS)
            elif LB_MODE == "wrr":
                index = self.weightedRoundRobinLB()
            elif LB_MODE == "shortest":
                # Örneğin source: 0, target: 2 (ya da dinamik)
                graph_path = self.shortestPathMinHop(GRAPH_DATA, source_id=0, target_id=2)
                index = graph_path[-1] if graph_path else 0
            elif LB_MODE == "best":
                graph_path, _ = self.bestWayMinWeight(GRAPH_DATA, source_id=0, target_id=2)
                index = graph_path[-1] if graph_path else 0
            else:
                index = self.randomLB(SERVERS)  # fallback

            # todo: Günün sonunda server seçiliyor. Yolların da seçilmesi ve ona uygun davranılması lazım
            server_url = SERVERS[index]
            print(f"LB: Proxying {path} to {server_url} (Server {index + 1})")

                

        try:
            req_url = f"{server_url}{path}"
            
            # For HEAD requests, we'll do a GET to backend but only send headers to client
            req = urllib.request.Request(req_url)
            
            # Copy headers from original request
            for header_name in ["User-Agent", "Accept", "Accept-Language", "Accept-Encoding", "Range"]:
                if header_name in self.headers:
                    req.add_header(header_name, self.headers[header_name])
            
            response = urllib.request.urlopen(req, timeout=10)
            
            # Send response status
            self.send_response(response.getcode())
            
            # Determine correct content type based on file extension
            file_ext = get_file_extension(path)
            correct_content_type = None
            if file_ext:
                correct_content_type = CONTENT_TYPES.get(file_ext)
            
            # Copy response headers from backend, but filter and override as needed
            for header, value in response.getheaders():
                header_lower = header.lower()
                
                # Skip CORS headers (we'll add our own)
                if header_lower in ['access-control-allow-origin', 'access-control-allow-methods', 
                                    'access-control-allow-headers', 'access-control-expose-headers']:
                    continue
                    
                # Skip connection headers
                if header_lower in ['connection', 'transfer-encoding']:
                    continue
                
                # Override content-type if we have a better one
                if header_lower == 'content-type' and correct_content_type:
                    self.send_header('Content-Type', correct_content_type)
                    print(f"LB: Overriding Content-Type from '{value}' to '{correct_content_type}' for {path}", file=output_stream, flush=True)
                else:
                    self.send_header(header, value)
            
            # If content-type wasn't in response headers and we know the correct type, add it
            if correct_content_type and not any(h[0].lower() == 'content-type' for h in response.getheaders()):
                self.send_header('Content-Type', correct_content_type)
                print(f"LB: Adding Content-Type '{correct_content_type}' for {path}", file=output_stream, flush=True)
            
            # End headers (CORS headers will be added automatically)
            self.end_headers()
            
            # Send body only for GET requests
            if include_body:
                response_data = response.read()
                self.wfile.write(response_data)
            
            print(f"LB: Successfully proxied {self.command} {path} to {server_url} with correct headers", file=output_stream, flush=True)
            
        except Exception as e:
            print(f"LB Error proxying to {server_url}: {e}", file=output_stream, flush=True)
            self._serve_error_page(str(e), include_body)
    
    def _serve_static_file(self, base_path, include_body=True):
        output_stream = DEBUG_FILE if DEBUG_FILE else sys.stdout
        try:
            file_name = STATIC_FILES_MAP[base_path]
            file_path = os.path.join(LB_STATIC_ROOT, file_name)
            
            if os.path.exists(file_path):
                file_ext = os.path.splitext(file_name)[1]
                content_type = CONTENT_TYPES.get(file_ext, "text/plain")
                
                self.send_response(200)
                self.send_header('Content-type', content_type)
                
                if include_body:
                    with open(file_path, 'rb') as file:
                        content = file.read()
                    self.send_header('Content-length', str(len(content)))
                    self.end_headers()
                    self.wfile.write(content)
                else:
                    # For HEAD requests, we need to calculate content length
                    file_size = os.path.getsize(file_path)
                    self.send_header('Content-length', str(file_size))
                    self.end_headers()
                    
                print(f"LB: Served static file {file_name} ({self.command})", file=output_stream, flush=True)
            else:
                print(f"LB: Static file not found: {file_path}", file=output_stream, flush=True)
                self._serve_error_page(f"File not found: {file_name}", include_body)
                
        except Exception as e:
            print(f"Error serving static file: {e}", file=output_stream, flush=True)
            self._serve_error_page(str(e), include_body)
    
    def _serve_error_page(self, error_msg, include_body=True):
        self.send_response(500)
        self.send_header('Content-type', 'text/html')
        
        error_html = f"""
        <html><body>
        <h1>Load Balancer Error</h1>
        <p>{error_msg}</p>
        <p><a href="/">Return to Dashboard</a></p>
        </body></html>
        """
        
        if include_body:
            self.send_header('Content-length', str(len(error_html)))
            self.end_headers()
            self.wfile.write(error_html.encode())
        else:
            self.send_header('Content-length', str(len(error_html)))
            self.end_headers()

# Ana betik olarak çalıştırıldığında burası devreye girer
if __name__ == '__main__':
    # Komut satırı argümanlarını ayrıştır
    # sys.argv[0] betiğin adıdır
    # sys.argv[1] SERVERS (JSON string)
    # sys.argv[2] LB_STATIC_ROOT
    # sys.argv[3] DEBUG_FILE_PATH (opsiyonel)

    if len(sys.argv) < 3:
        print("Kullanım: python3 load_balancer.py <SERVERS_JSON> <LB_STATIC_ROOT> [DEBUG_FILE_PATH]", file=sys.stderr)
        sys.exit(1)

    try:
        SERVERS = json.loads(sys.argv[1])
    except json.JSONDecodeError:
        print("Hata: SERVERS argümanı geçerli bir JSON listesi değil.", file=sys.stderr)
        sys.exit(1)

    LB_STATIC_ROOT = sys.argv[2]

    # Debug dosyasını açma
    debug_file_path = "/tmp/loadbalancer_debug.log" # Varsayılan
    if len(sys.argv) > 3:
        debug_file_path = sys.argv[3]
    
    try:
        DEBUG_FILE = open(debug_file_path, "a")
    except IOError as e:
        print(f"Hata: Debug dosyası açılamadı {debug_file_path}: {e}", file=sys.stderr)
        sys.exit(1)

    # Başlangıç log mesajı
    print(f"CORS Load balancer başlatılıyor. Sunucular: {SERVERS}, Statik Kök: {LB_STATIC_ROOT}", file=DEBUG_FILE, flush=True)

    try:
        # Load balancer'ı başlat
        server = socketserver.ThreadingTCPServer(("", 8000), CORSLoadBalancer)
        print("CORS Load balancer started on port 8000 with HEAD support and DASH Content-Types", file=DEBUG_FILE, flush=True)
        server.serve_forever()
    except Exception as e:
        print(f"Failed to start load balancer: {e}", file=DEBUG_FILE, flush=True)
        sys.exit(1)
    finally:
        if DEBUG_FILE:
            DEBUG_FILE.close()