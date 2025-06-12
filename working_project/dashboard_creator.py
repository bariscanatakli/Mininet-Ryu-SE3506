#!/usr/bin/env python3

import os
import requests
import time
import threading
import concurrent.futures
from collections import defaultdict, Counter
import statistics

class DashboardCreator:
    """High-performance load balancer test module with HTML dashboard"""
    
    def __init__(self, project_root):
        self.project_root = project_root
        self.dashboard_dir = os.path.join(project_root, 'dashboard')
        self.load_balancer_url = 'http://10.0.0.100:8000'
    
    def create_all_dashboard_files(self):
        """Create test files and HTML dashboard for high-performance testing"""
        os.makedirs(self.dashboard_dir, exist_ok=True)
        
        # Create high-performance test script
        self._create_high_performance_test_script()
        
        # Create HTML dashboard with performance testing
        self._create_performance_dashboard()
        
        print(f"High-performance dashboard and test files created in: {self.dashboard_dir}")
        return self.dashboard_dir
    
    def _create_high_performance_test_script(self):
        """Create high-performance load balancer test script"""
        test_script = """#!/usr/bin/env python3

import requests
import time
import sys
import threading
import concurrent.futures
from collections import defaultdict, Counter
import statistics

def test_weighted_round_robin(url='http://10.0.0.100:8000', num_requests=50):
    \"\"\"Test weighted round-robin distribution\"\"\"
    print(f"Testing weighted round-robin at {url}")
    print(f"Making {num_requests} requests to analyze distribution...")
    print("-" * 70)
    
    server_counts = Counter()
    response_times = []
    successful_requests = 0
    
    session = requests.Session()
    
    for i in range(num_requests):
        try:
            start_time = time.time()
            response = session.get(f"{url}/?test={i}&_={int(time.time()*1000)}", 
                                 timeout=3, 
                                 headers={'Connection': 'keep-alive'})
            end_time = time.time()
            
            response_time = (end_time - start_time) * 1000
            response_times.append(response_time)
            
            if response.status_code == 200:
                successful_requests += 1
                
                # Extract backend server from response headers
                backend_server = response.headers.get('X-Backend-Server', 'unknown')
                # Clean up the server string to just show IP:port
                if backend_server and backend_server != 'unknown':
                    if backend_server.startswith('http://'):
                        backend_server = backend_server[7:]  # Remove 'http://'
                    server_counts[backend_server] += 1
                else:
                    server_counts['unknown'] += 1
                
                print(f"Request {i+1:2d}: ✅ {response.status_code} ({response_time:.0f}ms) -> {backend_server}")
            else:
                print(f"Request {i+1:2d}: ❌ {response.status_code} ({response_time:.0f}ms)")
                
        except requests.exceptions.RequestException as e:
            print(f"Request {i+1:2d}: ❌ Error: {str(e)}")
        
        time.sleep(0.02)  # 20ms delay between requests
    
    session.close()
    
    print("-" * 70)
    print(f"Results: {successful_requests}/{num_requests} successful")
    
    if response_times:
        print(f"Response times - Avg: {statistics.mean(response_times):.0f}ms, "
              f"Min: {min(response_times):.0f}ms, Max: {max(response_times):.0f}ms")
        print(f"Median: {statistics.median(response_times):.0f}ms")
    
    if server_counts:
        print("\\nServer distribution (expected weights 4:3:3:3:2:2:2:1):")
        total_requests = sum(server_counts.values())
        for server, count in server_counts.most_common():
            percentage = (count / total_requests) * 100
            print(f"  {server}: {count} requests ({percentage:.1f}%)")
        
        # Check if distribution is reasonable (not all going to one server)
        max_server_requests = max(server_counts.values()) if server_counts else 0
        distribution_ok = max_server_requests < total_requests * 0.8  # No single server should get >80%
        
        if not distribution_ok:
            print("\\n⚠️  WARNING: Poor load distribution detected!")
            print("   Most requests going to single server - check load balancer algorithm")
    
    return successful_requests == num_requests

def test_high_throughput(url='http://10.0.0.100:8000', target_rps=100, duration=10):
    \"\"\"Test high throughput performance\"\"\"
    print(f"\\nTesting high throughput: {target_rps} RPS for {duration} seconds")
    print("-" * 70)
    
    results = {'success': 0, 'error': 0, 'response_times': []}
    results_lock = threading.Lock()
    
    def make_request(request_id):
        try:
            start_time = time.time()
            response = requests.get(f"{url}/?load_test={request_id}&_={int(time.time()*1000)}", 
                                  timeout=2,
                                  headers={'Connection': 'keep-alive'})
            end_time = time.time()
            
            response_time = (end_time - start_time) * 1000
            
            with results_lock:
                if response.status_code == 200:
                    results['success'] += 1
                else:
                    results['error'] += 1
                results['response_times'].append(response_time)
                
        except Exception:
            with results_lock:
                results['error'] += 1
    
    start_time = time.time()
    request_interval = 1.0 / target_rps
    request_id = 0
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=50) as executor:
        futures = []
        
        while time.time() - start_time < duration:
            future = executor.submit(make_request, request_id)
            futures.append(future)
            request_id += 1
            
            # Control request rate
            time.sleep(request_interval)
        
        # Wait for remaining requests to complete
        concurrent.futures.wait(futures, timeout=5)
    
    total_time = time.time() - start_time
    total_requests = results['success'] + results['error']
    actual_rps = total_requests / total_time
    
    print(f"Total requests: {total_requests}")
    print(f"Successful: {results['success']} ({results['success']/total_requests*100:.1f}%)")
    print(f"Failed: {results['error']} ({results['error']/total_requests*100:.1f}%)")
    print(f"Actual RPS: {actual_rps:.1f}")
    
    if results['response_times']:
        avg_time = statistics.mean(results['response_times'])
        median_time = statistics.median(results['response_times'])
        print(f"Response times - Avg: {avg_time:.0f}ms, Median: {median_time:.0f}ms")
        print(f"Min: {min(results['response_times']):.0f}ms, Max: {max(results['response_times']):.0f}ms")
    
    return results['success'] > 0

def test_metrics_endpoint(url='http://10.0.0.100:8000'):
    \"\"\"Test metrics endpoint\"\"\"
    print(f"\\nTesting metrics endpoint...")
    print("-" * 70)
    
    try:
        response = requests.get(f"{url}/metrics", timeout=5)
        if response.status_code == 200:
            metrics = response.json()
            print("✅ Metrics endpoint working")
            print(f"   RPS: {metrics.get('requests_per_second', 'N/A')}")
            print(f"   Avg Response Time: {metrics.get('avg_response_time_ms', 'N/A')}ms")
            print(f"   Total Requests: {metrics.get('total_requests', 'N/A')}")
            
            server_health = metrics.get('server_health', {})
            print("   Server Health:")
            for server, health in server_health.items():
                status = "✅ Healthy" if health.get('healthy') else "❌ Unhealthy"
                failures = health.get('failures', 0)
                print(f"     {server.split('//')[1]}: {status} ({failures} failures)")
            
            return True
        else:
            print(f"❌ Metrics endpoint failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Metrics endpoint error: {str(e)}")
        return False

if __name__ == "__main__":
    print("High-Performance Load Balancer Test Suite")
    print("=" * 70)
    
    # Test weighted round-robin distribution
    wrr_success = test_weighted_round_robin()
    
    # Test high throughput
    throughput_success = test_high_throughput()
    
    # Test metrics
    metrics_success = test_metrics_endpoint()
    
    print()
    print("=" * 70)
    print("SUMMARY:")
    print(f"Weighted Round-Robin: {'✅ PASSED' if wrr_success else '❌ FAILED'}")
    print(f"High Throughput Test: {'✅ PASSED' if throughput_success else '❌ FAILED'}")
    print(f"Metrics Endpoint: {'✅ PASSED' if metrics_success else '❌ FAILED'}")
    
    if all([wrr_success, throughput_success, metrics_success]):
        print("\\n🎉 All tests PASSED!")
        sys.exit(0)
    else:
        print("\\n❌ Some tests FAILED!")
        sys.exit(1)
"""
        
        test_path = os.path.join(self.dashboard_dir, 'test_load_balancer.py')
        with open(test_path, 'w', encoding='utf-8') as f:
            f.write(test_script)
        
        os.chmod(test_path, 0o755)
        return test_path
    
    def _create_performance_dashboard(self):
        """Create high-performance HTML dashboard"""
        dashboard_html = """<!DOCTYPE html>
<html>
<head>
    <title>High-Performance Load Balancer Dashboard</title>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        body { 
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; 
            margin: 0; 
            padding: 20px; 
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
        }
        .container { 
            max-width: 1200px; 
            margin: 0 auto;
            background: white;
            border-radius: 15px;
            padding: 30px;
            box-shadow: 0 20px 40px rgba(0,0,0,0.1);
        }
        h1 { 
            color: #2c3e50; 
            text-align: center;
            margin-bottom: 10px;
            font-size: 2.5em;
        }
        .subtitle {
            text-align: center;
            color: #7f8c8d;
            margin-bottom: 30px;
            font-size: 1.2em;
        }
        .metrics-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }
        .metric-card {
            background: #f8f9fa;
            border: 2px solid #e9ecef;
            border-radius: 10px;
            padding: 20px;
            text-align: center;
            transition: all 0.3s ease;
        }
        .metric-card:hover {
            transform: translateY(-5px);
            box-shadow: 0 10px 25px rgba(0,0,0,0.1);
        }
        .metric-value {
            font-size: 2em;
            font-weight: bold;
            color: #3498db;
            margin-bottom: 5px;
        }
        .metric-label {
            color: #7f8c8d;
            font-size: 0.9em;
        }
        .test-section { 
            border: 2px solid #3498db; 
            padding: 25px; 
            margin-bottom: 20px; 
            border-radius: 12px;
            background: linear-gradient(135deg, #f8f9fa 0%, #e9ecef 100%);
        }
        .test-section h2 {
            color: #2c3e50;
            margin-top: 0;
            display: flex;
            align-items: center;
            gap: 10px;
        }
        button { 
            background: linear-gradient(135deg, #3498db 0%, #2980b9 100%); 
            color: white; 
            border: none; 
            padding: 15px 25px; 
            cursor: pointer; 
            border-radius: 8px;
            font-size: 16px;
            font-weight: 600;
            margin-right: 10px;
            margin-bottom: 10px;
            transition: all 0.3s ease;
            box-shadow: 0 4px 15px rgba(52, 152, 219, 0.3);
        }
        button:hover { 
            transform: translateY(-2px);
            box-shadow: 0 6px 20px rgba(52, 152, 219, 0.4);
        }
        button:active {
            transform: translateY(0);
        }
        .results { 
            background: #2c3e50; 
            color: white; 
            padding: 20px; 
            border-radius: 8px; 
            font-family: 'Courier New', monospace;
            margin-top: 15px;
            white-space: pre-wrap;
            max-height: 400px;
            overflow-y: auto;
            box-shadow: inset 0 2px 10px rgba(0,0,0,0.2);
        }
        .status-ok { color: #27ae60; font-weight: bold; }
        .status-error { color: #e74c3c; font-weight: bold; }
        .status-info { color: #3498db; }
        .status-warning { color: #f39c12; }
        .network-info {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
            gap: 20px;
            margin-top: 20px;
        }
        .info-card {
            background: linear-gradient(135deg, #ffffff 0%, #f8f9fa 100%);
            border: 2px solid #e9ecef;
            border-radius: 10px;
            padding: 20px;
            box-shadow: 0 4px 15px rgba(0,0,0,0.1);
        }
        .info-card h3 {
            margin-top: 0;
            color: #2c3e50;
            font-size: 1.3em;
            border-bottom: 2px solid #3498db;
            padding-bottom: 10px;
        }
        .server-weights {
            display: flex;
            flex-direction: column;
            gap: 8px;
        }
        .weight-bar {
            display: flex;
            align-items: center;
            gap: 10px;
        }
        .weight-visual {
            height: 20px;
            background: linear-gradient(90deg, #3498db, #2980b9);
            border-radius: 10px;
            transition: width 0.3s ease;
        }
        .weight-label {
            min-width: 80px;
            font-weight: 600;
        }
        .video-player-link {
            display: block;
            margin: 20px 0;
            padding: 15px;
            background: linear-gradient(135deg, #ff7675 0%, #d63031 100%);
            color: white;
            text-align: center;
            text-decoration: none;
            font-weight: bold;
            border-radius: 8px;
            transition: all 0.3s ease;
            box-shadow: 0 4px 15px rgba(255, 118, 117, 0.4);
        }
        .video-player-link:hover {
            transform: translateY(-3px);
            box-shadow: 0 6px 20px rgba(255, 118, 117, 0.6);
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>🚀 High-Performance Load Balancer</h1>
        <div class="subtitle">Weighted Round-Robin | 100+ RPS | Low Latency</div>
        
        <a href="/dashplayer.html" class="video-player-link">
            🎬 Open DASH Video Player with Load Distribution
        </a>
        
        <div class="metrics-grid">
            <div class="metric-card">
                <div class="metric-value" id="currentRPS">0</div>
                <div class="metric-label">Requests/Second</div>
            </div>
            <div class="metric-card">
                <div class="metric-value" id="avgResponseTime">0ms</div>
                <div class="metric-label">Avg Response Time</div>
            </div>
            <div class="metric-card">
                <div class="metric-value" id="totalRequests">0</div>
                <div class="metric-label">Total Requests</div>
            </div>
            <div class="metric-card">
                <div class="metric-value" id="healthyServers">5</div>
                <div class="metric-label">Healthy Servers</div>
            </div>
        </div>
        
        <div class="test-section">
            <h2>🧪 Performance Tests</h2>
            <p>Test weighted round-robin algorithm and high-throughput performance:</p>
            <button onclick="testWeightedRoundRobinFn()">🔄 Weighted Round-Robin Test</button>
            <button onclick="testHighThroughputFn()">⚡ High Throughput Test (100 RPS)</button>
            <button onclick="testBurstLoadFn()">💥 Burst Load Test</button>
            <button onclick="testMetricsFn()">📊 Metrics Test</button>
            <button onclick="clearResults()">🗑️ Clear Results</button>
            <div id="testResults" class="results">🚀 Ready for high-performance testing...</div>
        </div>
        
        <div class="test-section">
            <h2>📊 Live Metrics</h2>
            <button onclick="startMetricsMonitoringFn()">▶️ Start Live Monitoring</button>
            <button onclick="stopMetricsMonitoringFn()">⏹️ Stop Monitoring</button>
            <button onclick="updateMetricsFn()">🔄 Update Once</button>
            <div id="metricsResults" class="results">Click 'Start Live Monitoring' to see real-time metrics...</div>
        </div>
        
        <div class="test-section">
            <h2>🌐 Network Information</h2>
            <div class="network-info">
                <div class="info-card">
                    <h3>Load Balancer</h3>
                    <p><strong>IP:</strong> 10.0.0.100:8000</p>
                    <p><strong>Algorithm:</strong> Weighted Round-Robin</p>
                    <p><strong>Status:</strong> <span id="lbStatus">Checking...</span></p>
                    <p><strong>Target RPS:</strong> 100+</p>
                </div>
                <div class="info-card">
                    <h3>Server Weights</h3>
                    <div class="server-weights">
                        <div class="weight-bar">
                            <div class="weight-label">Server 1:</div>
                            <div class="weight-visual" style="width: 60px;"></div>
                            <span>Weight: 3</span>
                        </div>
                        <div class="weight-bar">
                            <div class="weight-label">Server 2:</div>
                            <div class="weight-visual" style="width: 40px;"></div>
                            <span>Weight: 2</span>
                        </div>
                        <div class="weight-bar">
                            <div class="weight-label">Server 3:</div>
                            <div class="weight-visual" style="width: 40px;"></div>
                            <span>Weight: 2</span>
                        </div>
                        <div class="weight-bar">
                            <div class="weight-label">Server 4:</div>
                            <div class="weight-visual" style="width: 40px;"></div>
                            <span>Weight: 2</span>
                        </div>
                        <div class="weight-bar">
                            <div class="weight-label">Server 5:</div>
                            <div class="weight-visual" style="width: 20px;"></div>
                            <span>Weight: 1</span>
                        </div>
                    </div>
                </div>
                <div class="info-card">
                    <h3>Backend Servers</h3>
                    <p><strong>Server 1:</strong> 10.0.0.101:8000</p>
                    <p><strong>Server 2:</strong> 10.0.0.102:8000</p>
                    <p><strong>Server 3:</strong> 10.0.0.103:8000</p>
                    <p><strong>Server 4:</strong> 10.0.0.104:8000</p>
                    <p><strong>Server 5:</strong> 10.0.0.105:8000</p>
                </div>
            </div>
        </div>
    </div>

    <script>
        let metricsInterval = null;
        
        function log(message, type) {
            type = type || 'info';
            const results = document.getElementById('testResults');
            const timestamp = new Date().toLocaleTimeString();
            const className = 'status-' + type;
            results.innerHTML += '[' + timestamp + '] <span class="' + className + '">' + message + '</span>\\n';
            results.scrollTop = results.scrollHeight;
        }
        
        function logMetrics(message, type) {
            type = type || 'info';
            const results = document.getElementById('metricsResults');
            const timestamp = new Date().toLocaleTimeString();
            const className = 'status-' + type;
            results.innerHTML += '[' + timestamp + '] <span class="' + className + '">' + message + '</span>\\n';
            results.scrollTop = results.scrollHeight;
        }
        
        function clearResults() {
            document.getElementById('testResults').innerHTML = '🚀 Results cleared...\\n';
        }
        
        async function testWeightedRoundRobinFn() {
            log('🔄 Starting weighted round-robin test (30 requests)...', 'info');
            
            let serverCounts = {};
            let successCount = 0;
            let totalTime = 0;
            let requestsCompleted = 0;
            const totalRequests = 30;
            
            for (let i = 1; i <= totalRequests; i++) {
                const startTime = performance.now();
                
                try {
                    const response = await fetch('/?wrr_test=' + i + '&_=' + Date.now(), {
                        cache: 'no-cache'
                    });
                    
                    const endTime = performance.now();
                    const responseTime = Math.round(endTime - startTime);
                    totalTime += responseTime;
                    requestsCompleted++;
                    
                    if (response.ok) {
                        successCount++;
                        const backendServer = response.headers.get('X-Backend-Server') || 'unknown';
                        serverCounts[backendServer] = (serverCounts[backendServer] || 0) + 1;
                        
                        log('   Request ' + i.toString().padStart(2, '0') + ': ✅ ' + response.status + ' (' + responseTime + 'ms) -> ' + backendServer, 'ok');
                    } else {
                        log('   Request ' + i.toString().padStart(2, '0') + ': ❌ ' + response.status + ' (' + responseTime + 'ms)', 'error');
                    }
                } catch (error) {
                    requestsCompleted++;
                    log('   Request ' + i.toString().padStart(2, '0') + ': ❌ Error: ' + error.message, 'error');
                }
                
                // Small delay to avoid overwhelming
                if (i < totalRequests) {
                    await new Promise(resolve => setTimeout(resolve, 20));
                }
            }
            
            const avgTime = successCount > 0 ? Math.round(totalTime / successCount) : 0;
            log('📊 Results: ' + successCount + '/' + totalRequests + ' successful, avg: ' + avgTime + 'ms', 'info');
            
            // Show distribution
            log('🎯 Server distribution (expected weights 3:2:2:2:1):', 'info');
            Object.entries(serverCounts).forEach(([server, count]) => {
                const percentage = ((count / successCount) * 100).toFixed(1);
                log('   ' + server + ': ' + count + ' requests (' + percentage + '%)', 'info');
            });
            
            if (successCount === totalRequests) {
                log('✅ Weighted Round-Robin test: PASSED', 'ok');
            } else {
                log('❌ Weighted Round-Robin test: FAILED', 'error');
            }
        }
        
        async function testHighThroughputFn() {
            log('⚡ Starting high throughput test (100 RPS for 10 seconds)...', 'info');
            
            let successCount = 0;
            let errorCount = 0;
            let responseTimes = [];
            const duration = 10000; // 10 seconds
            const targetRPS = 100;
            const interval = 1000 / targetRPS; // 10ms between requests
            
            const startTime = Date.now();
            let requestId = 0;
            
            const makeRequest = async () => {
                const reqStartTime = performance.now();
                try {
                    const response = await fetch('/?throughput_test=' + requestId + '&_=' + Date.now(), {
                        cache: 'no-cache'
                    });
                    
                    const reqEndTime = performance.now();
                    const responseTime = reqEndTime - reqStartTime;
                    responseTimes.push(responseTime);
                    
                    if (response.ok) {
                        successCount++;
                    } else {
                        errorCount++;
                    }
                } catch (error) {
                    errorCount++;
                }
            };
            
            // Generate requests at target rate
            const requestPromises = [];
            while (Date.now() - startTime < duration) {
                requestPromises.push(makeRequest());
                requestId++;
                await new Promise(resolve => setTimeout(resolve, interval));
            }
            
            // Wait for all requests to complete
            await Promise.all(requestPromises);
            
            const totalRequests = successCount + errorCount;
            const actualDuration = (Date.now() - startTime) / 1000;
            const actualRPS = totalRequests / actualDuration;
            
            log('📊 High Throughput Results:', 'info');
            log('   Total requests: ' + totalRequests, 'info');
            log('   Successful: ' + successCount + ' (' + ((successCount/totalRequests)*100).toFixed(1) + '%)', successCount > 0 ? 'ok' : 'error');
            log('   Failed: ' + errorCount + ' (' + ((errorCount/totalRequests)*100).toFixed(1) + '%)', errorCount === 0 ? 'ok' : 'warning');
            log('   Actual RPS: ' + actualRPS.toFixed(1), actualRPS >= 90 ? 'ok' : 'warning');
            
            if (responseTimes.length > 0) {
                const avgTime = responseTimes.reduce((a, b) => a + b, 0) / responseTimes.length;
                const minTime = Math.min(...responseTimes);
                const maxTime = Math.max(...responseTimes);
                log('   Avg response time: ' + avgTime.toFixed(0) + 'ms', avgTime < 100 ? 'ok' : 'warning');
                log('   Min/Max: ' + minTime.toFixed(0) + 'ms / ' + maxTime.toFixed(0) + 'ms', 'info');
            }
            
            if (successCount > totalRequests * 0.95 && actualRPS >= 90) {
                log('✅ High throughput test: PASSED', 'ok');
            } else {
                log('❌ High throughput test: FAILED', 'error');
            }
        }
        
        function testBurstLoadFn() {
            log('💥 Starting burst load test (50 concurrent requests)...', 'info');
            
            let successCount = 0;
            let errorCount = 0;
            let responseTimes = [];
            const burstSize = 50;
            let completedRequests = 0;
            
            const startTime = performance.now();
            
            for (let i = 1; i <= burstSize; i++) {
                const reqStartTime = performance.now();
                
                fetch('/?burst_test=' + i + '&_=' + Date.now(), {
                    cache: 'no-cache'
                })
                .then(function(response) {
                    const reqEndTime = performance.now();
                    const responseTime = reqEndTime - reqStartTime;
                    responseTimes.push(responseTime);
                    completedRequests++;
                    
                    if (response.ok) {
                        successCount++;
                    } else {
                        errorCount++;
                    }
                    
                    if (completedRequests === burstSize) {
                        const totalTime = performance.now() - startTime;
                        const avgResponseTime = responseTimes.reduce((a, b) => a + b, 0) / responseTimes.length;
                        
                        log('📊 Burst Load Results:', 'info');
                        log('   Total time: ' + totalTime.toFixed(0) + 'ms', 'info');
                        log('   Successful: ' + successCount + '/' + burstSize, successCount > burstSize * 0.9 ? 'ok' : 'error');
                        log('   Failed: ' + errorCount, errorCount < burstSize * 0.1 ? 'ok' : 'warning');
                        log('   Avg response time: ' + avgResponseTime.toFixed(0) + 'ms', avgResponseTime < 200 ? 'ok' : 'warning');
                        
                        if (successCount >= burstSize * 0.9) {
                            log('✅ Burst load test: PASSED', 'ok');
                        } else {
                            log('❌ Burst load test: FAILED', 'error');
                        }
                    }
                })
                .catch(function(error) {
                    errorCount++;
                    completedRequests++;
                    
                    if (completedRequests === burstSize) {
                        log('❌ Burst load test: FAILED', 'error');
                    }
                });
            }
        }
        
        function testMetricsFn() {
            log('📊 Testing metrics endpoint...', 'info');
            
            fetch('/metrics', { 
                method: 'GET',
                cache: 'no-cache'
            })
            .then(function(response) {
                if (response.ok) {
                    return response.json();
                } else {
                    throw new Error('HTTP ' + response.status);
                }
            })
            .then(function(metrics) {
                log('✅ Metrics endpoint: OK', 'ok');
                log('   RPS: ' + (metrics.requests_per_second || 'N/A'), 'info');
                log('   Avg Response Time: ' + (metrics.avg_response_time_ms || 'N/A') + 'ms', 'info');
                log('   Total Requests: ' + (metrics.total_requests || 'N/A'), 'info');
                
                if (metrics.server_health) {
                    log('   Server Health:', 'info');
                    Object.entries(metrics.server_health).forEach(([server, health]) => {
                        const status = health.healthy ? '✅ Healthy' : '❌ Unhealthy';
                        const failures = health.failures || 0;
                        log('     ' + server.split('//')[1] + ': ' + status + ' (' + failures + ' failures)', health.healthy ? 'ok' : 'error');
                    });
                }
                
                // Update metric cards
                updateMetricCards(metrics);
            })
            .catch(function(error) {
                log('❌ Metrics endpoint error: ' + error.message, 'error');
            });
        }
        
        function updateMetricsFn() {
            fetch('/metrics', { 
                method: 'GET',
                cache: 'no-cache'
            })
            .then(function(response) {
                if (response.ok) {
                    return response.json();
                } else {
                    throw new Error('HTTP ' + response.status);
                }
            })
            .then(function(metrics) {
                logMetrics('📊 Metrics updated', 'ok');
                logMetrics('   RPS: ' + (metrics.requests_per_second || 0), 'info');
                logMetrics('   Avg Response Time: ' + (metrics.avg_response_time_ms || 0) + 'ms', 'info');
                logMetrics('   Total Requests: ' + (metrics.total_requests || 0), 'info');
                
                updateMetricCards(metrics);
            })
            .catch(function(error) {
                logMetrics('❌ Failed to update metrics: ' + error.message, 'error');
            });
        }
        
        function updateMetricCards(metrics) {
            document.getElementById('currentRPS').textContent = (metrics.requests_per_second || 0).toFixed(1);
            document.getElementById('avgResponseTime').textContent = (metrics.avg_response_time_ms || 0).toFixed(0) + 'ms';
            document.getElementById('totalRequests').textContent = metrics.total_requests || 0;
            
            let healthyCount = 0;
            if (metrics.server_health) {
                healthyCount = Object.values(metrics.server_health).filter(health => health.healthy).length;
            }
            document.getElementById('healthyServers').textContent = healthyCount;
        }
        
        function startMetricsMonitoringFn() {
            if (metricsInterval) {
                clearInterval(metricsInterval);
            }
            
            logMetrics('▶️ Started live metrics monitoring', 'ok');
            updateMetricsFn();
            
            metricsInterval = setInterval(updateMetricsFn, 2000); // Update every 2 seconds
        }
        
        function stopMetricsMonitoringFn() {
            if (metricsInterval) {
                clearInterval(metricsInterval);
                metricsInterval = null;
                logMetrics('⏹️ Stopped live metrics monitoring', 'warning');
            }
        }
        
        function checkLoadBalancerStatus() {
            const statusElement = document.getElementById('lbStatus');
            
            fetch('/', { method: 'HEAD' })
            .then(function(response) {
                if (response.ok) {
                    statusElement.innerHTML = '<span style="color: green">✅ Online</span>';
                } else {
                    statusElement.innerHTML = '<span style="color: red">❌ Error</span>';
                }
            })
            .catch(function(error) {
                statusElement.innerHTML = '<span style="color: red">❌ Offline</span>';
            });
        }
        
        // Initialize on page load
        window.addEventListener('load', function() {
            checkLoadBalancerStatus();
            updateMetricsFn();
        });
        
        // Clean up on page unload
        window.addEventListener('beforeunload', function() {
            stopMetricsMonitoringFn();
        });
    </script>
</body>
</html>"""
        
        dashboard_path = os.path.join(self.dashboard_dir, 'index.html')
        with open(dashboard_path, 'w', encoding='utf-8') as f:
            f.write(dashboard_html)
        
        return dashboard_path

    def get_dashboard_files(self):
        """Get list of test files including HTML dashboard"""
        return ['test_load_balancer.py', 'index.html']
    
    def run_load_balancer_test(self, num_requests=10):
        """Run load balancer test programmatically"""
        print(f"Running load balancer test with {num_requests} requests...")
        
        successful_requests = 0
        total_time = 0
        
        for i in range(num_requests):
            try:
                start_time = time.time()
                response = requests.get(f"{self.load_balancer_url}/?test={i}&_={int(time.time())}", timeout=5)
                end_time = time.time()
                
                response_time = (end_time - start_time) * 1000
                total_time += response_time
                
                if response.status_code == 200:
                    successful_requests += 1
                    print(f"Request {i+1:2d}: ✅ {response.status_code} ({response_time:.0f}ms)")
                else:
                    print(f"Request {i+1:2d}: ❌ {response.status_code} ({response_time:.0f}ms)")
                    
            except requests.exceptions.RequestException as e:
                print(f"Request {i+1:2d}: ❌ Error: {str(e)}")
            
            time.sleep(0.1)
        
        print(f"Results: {successful_requests}/{num_requests} successful")
        if successful_requests > 0:
            avg_time = total_time / successful_requests
            print(f"Average response time: {avg_time:.0f}ms")
        
        return successful_requests == num_requests
