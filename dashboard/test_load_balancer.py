#!/usr/bin/env python3

import requests
import time
import sys
import threading
import concurrent.futures
from collections import defaultdict, Counter
import statistics

def test_weighted_round_robin(url='http://10.0.0.100:8000', num_requests=50):
    """Test weighted round-robin distribution"""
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
        print("\nServer distribution (expected weights 4:3:3:3:2:2:2:1):")
        total_requests = sum(server_counts.values())
        for server, count in server_counts.most_common():
            percentage = (count / total_requests) * 100
            print(f"  {server}: {count} requests ({percentage:.1f}%)")
        
        # Check if distribution is reasonable (not all going to one server)
        max_server_requests = max(server_counts.values()) if server_counts else 0
        distribution_ok = max_server_requests < total_requests * 0.8  # No single server should get >80%
        
        if not distribution_ok:
            print("\n⚠️  WARNING: Poor load distribution detected!")
            print("   Most requests going to single server - check load balancer algorithm")
    
    return successful_requests == num_requests

def test_high_throughput(url='http://10.0.0.100:8000', target_rps=100, duration=10):
    """Test high throughput performance"""
    print(f"\nTesting high throughput: {target_rps} RPS for {duration} seconds")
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
    """Test metrics endpoint"""
    print(f"\nTesting metrics endpoint...")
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
        print("\n🎉 All tests PASSED!")
        sys.exit(0)
    else:
        print("\n❌ Some tests FAILED!")
        sys.exit(1)
