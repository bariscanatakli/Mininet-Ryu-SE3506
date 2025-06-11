#!/usr/bin/env python3

import subprocess
import time
import sys
import os
import requests
import threading
import json
import concurrent.futures
import statistics
from datetime import datetime
from collections import Counter

class HighPerformanceLoadBalancerTest:
    """Comprehensive test runner for high-performance weighted round-robin load balancer"""
    
    def __init__(self):
        self.load_balancer_url = 'http://10.0.0.100:8000'
        self.test_results = {}
        self.session = requests.Session()
        
    def run_all_tests(self):
        """Run complete high-performance test suite"""
        print("🚀 High-Performance Load Balancer Test Suite")
        print("🎯 Target: 100+ RPS with Weighted Round-Robin")
        print("=" * 70)
        
        tests = [
            ("Basic Connectivity", self.test_basic_connectivity),
            ("Weighted Round-Robin Distribution", self.test_weighted_round_robin),
            ("High Throughput (100 RPS)", self.test_high_throughput_100rps),
            ("Sustained Load (200 RPS)", self.test_sustained_high_load),
            ("Burst Load (300 concurrent)", self.test_burst_load),
            ("Low Latency Verification", self.test_low_latency),
            ("Metrics Endpoint", self.test_metrics_endpoint),
            ("Server Health Management", self.test_server_health),
            ("Concurrent Users Simulation", self.test_concurrent_users),
            ("Stress Test (500 RPS)", self.test_stress_load)
        ]
        
        for test_name, test_func in tests:
            print(f"\n🧪 Running {test_name}...")
            print("-" * 50)
            
            try:
                result = test_func()
                self.test_results[test_name] = result
                
                if result['passed']:
                    print(f"✅ {test_name}: PASSED")
                    if 'metrics' in result:
                        self._print_test_metrics(result['metrics'])
                else:
                    print(f"❌ {test_name}: FAILED - {result.get('error', 'Unknown error')}")
                    
            except Exception as e:
                print(f"❌ {test_name}: ERROR - {str(e)}")
                self.test_results[test_name] = {'passed': False, 'error': str(e)}
        
        # Print comprehensive summary
        self.print_comprehensive_summary()
        
        # Return overall success
        return all(result['passed'] for result in self.test_results.values())
    
    def test_basic_connectivity(self):
        """Test basic load balancer connectivity"""
        try:
            start_time = time.time()
            response = self.session.get(f"{self.load_balancer_url}/", timeout=5)
            response_time = (time.time() - start_time) * 1000
            
            if response.status_code == 200:
                print(f"   ✅ Response time: {response_time:.0f}ms")
                return {
                    'passed': True,
                    'metrics': {
                        'response_time_ms': response_time,
                        'status_code': response.status_code
                    }
                }
            else:
                return {
                    'passed': False,
                    'error': f"HTTP {response.status_code}"
                }
                
        except Exception as e:
            return {
                'passed': False,
                'error': str(e)
            }
    
    def test_weighted_round_robin(self):
        """Test weighted round-robin distribution with 100 requests"""
        try:
            print("   📊 Testing distribution with 100 requests...")
            
            server_counts = Counter()
            successful_requests = 0
            response_times = []
            
            for i in range(100):
                try:
                    start_time = time.time()
                    response = self.session.get(f"{self.load_balancer_url}/?wrr_test={i}&_={int(time.time()*1000)}", timeout=3)
                    end_time = time.time()
                    
                    response_time = (end_time - start_time) * 1000
                    response_times.append(response_time)
                    
                    if response.status_code == 200:
                        successful_requests += 1
                        backend_server = response.headers.get('X-Backend-Server', 'unknown')
                        server_counts[backend_server] += 1
                        
                        if i % 20 == 0:  # Print progress every 20 requests
                            print(f"     Progress: {i+1}/100 requests")
                    
                except Exception as e:
                    print(f"     Request {i+1} failed: {str(e)}")
                
                time.sleep(0.01)  # 10ms delay for controlled rate
            
            # Analyze distribution
            print(f"   📈 Distribution analysis:")
            total_successful = sum(server_counts.values())
            
            expected_weights = {
                '10.0.0.101:8000': 30,  # 30% (weight 3)
                '10.0.0.102:8000': 20,  # 20% (weight 2)
                '10.0.0.103:8000': 20,  # 20% (weight 2)
                '10.0.0.104:8000': 20,  # 20% (weight 2)
                '10.0.0.105:8000': 10   # 10% (weight 1)
            }
            
            distribution_ok = True
            distribution_details = {}
            
            for server, count in server_counts.items():
                percentage = (count / total_successful) * 100
                expected_percentage = expected_weights.get(server, 0)
                variance = abs(percentage - expected_percentage)
                
                distribution_details[server] = {
                    'count': count,
                    'percentage': percentage,
                    'expected': expected_percentage,
                    'variance': variance
                }
                
                print(f"     {server}: {count} requests ({percentage:.1f}%, expected {expected_percentage}%)")
                
                # Allow 8% variance for weighted round-robin
                if variance > 8:
                    distribution_ok = False
            
            avg_response_time = statistics.mean(response_times) if response_times else 0
            
            return {
                'passed': successful_requests >= 95 and distribution_ok,
                'metrics': {
                    'successful_requests': successful_requests,
                    'total_requests': 100,
                    'success_rate': successful_requests / 100,
                    'distribution_details': distribution_details,
                    'avg_response_time_ms': avg_response_time,
                    'distribution_ok': distribution_ok
                }
            }
            
        except Exception as e:
            return {
                'passed': False, 
                'error': str(e)
            }
    
    def test_high_throughput_100rps(self):
        """Test sustained 100 RPS for 30 seconds"""
        try:
            print("   ⚡ Testing 100 RPS for 30 seconds...")
            
            results = {'success': 0, 'error': 0, 'response_times': []}
            results_lock = threading.Lock()
            
            def make_request(request_id):
                try:
                    start_time = time.time()
                    response = requests.get(f"{self.load_balancer_url}/?rps100_test={request_id}&_={int(time.time()*1000)}", timeout=3)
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
            target_rps = 100
            duration = 30  # 30 seconds
            request_interval = 1.0 / target_rps
            request_id = 0
            
            with concurrent.futures.ThreadPoolExecutor(max_workers=50) as executor:
                futures = []
                
                while time.time() - start_time < duration:
                    future = executor.submit(make_request, request_id)
                    futures.append(future)
                    request_id += 1
                    
                    # Print progress
                    if request_id % 500 == 0:
                        elapsed = time.time() - start_time
                        current_rps = request_id / elapsed
                        print(f"     Progress: {request_id} requests, {current_rps:.1f} RPS")
                    
                    time.sleep(request_interval)
                
                # Wait for completion
                concurrent.futures.wait(futures, timeout=20)
            
            total_time = time.time() - start_time
            total_requests = results['success'] + results['error']
            actual_rps = total_requests / total_time
            success_rate = results['success'] / total_requests if total_requests > 0 else 0
            
            avg_response_time = statistics.mean(results['response_times']) if results['response_times'] else 0
            median_response_time = statistics.median(results['response_times']) if results['response_times'] else 0
            p95_response_time = statistics.quantiles(results['response_times'], n=20)[18] if len(results['response_times']) > 20 else 0
            
            print(f"   📊 Results:")
            print(f"     Total requests: {total_requests}")
            print(f"     Successful: {results['success']} ({success_rate*100:.1f}%)")
            print(f"     Actual RPS: {actual_rps:.1f}")
            print(f"     Avg response time: {avg_response_time:.0f}ms")
            print(f"     P95 response time: {p95_response_time:.0f}ms")
            
            # Success criteria: >95% success rate, >95 RPS, <50ms avg response time
            passed = success_rate > 0.95 and actual_rps > 95 and avg_response_time < 50
            
            return {
                'passed': passed,
                'metrics': {
                    'total_requests': total_requests,
                    'successful_requests': results['success'],
                    'success_rate': success_rate,
                    'actual_rps': actual_rps,
                    'avg_response_time_ms': avg_response_time,
                    'median_response_time_ms': median_response_time,
                    'p95_response_time_ms': p95_response_time,
                    'duration_seconds': total_time
                }
            }
            
        except Exception as e:
            return {
                'passed': False,
                'error': str(e)
            }
    
    def test_sustained_high_load(self):
        """Test sustained 200 RPS for 15 seconds"""
        try:
            print("   🔥 Testing sustained 200 RPS for 15 seconds...")
            
            results = {'success': 0, 'error': 0, 'response_times': []}
            results_lock = threading.Lock()
            
            def make_request(request_id):
                try:
                    start_time = time.time()
                    response = requests.get(f"{self.load_balancer_url}/?rps200_test={request_id}&_={int(time.time()*1000)}", timeout=2)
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
            target_rps = 200
            duration = 15
            request_interval = 1.0 / target_rps
            request_id = 0
            
            with concurrent.futures.ThreadPoolExecutor(max_workers=100) as executor:
                futures = []
                
                while time.time() - start_time < duration:
                    future = executor.submit(make_request, request_id)
                    futures.append(future)
                    request_id += 1
                    
                    if request_id % 1000 == 0:
                        elapsed = time.time() - start_time
                        current_rps = request_id / elapsed
                        print(f"     Progress: {request_id} requests, {current_rps:.1f} RPS")
                    
                    time.sleep(request_interval)
                
                concurrent.futures.wait(futures, timeout=30)
            
            total_time = time.time() - start_time
            total_requests = results['success'] + results['error']
            actual_rps = total_requests / total_time
            success_rate = results['success'] / total_requests if total_requests > 0 else 0
            
            avg_response_time = statistics.mean(results['response_times']) if results['response_times'] else 0
            
            print(f"   📊 Sustained load results:")
            print(f"     Actual RPS: {actual_rps:.1f}")
            print(f"     Success rate: {success_rate*100:.1f}%")
            print(f"     Avg response time: {avg_response_time:.0f}ms")
            
            # Success criteria: >85% success rate, >180 RPS
            passed = success_rate > 0.85 and actual_rps > 180
            
            return {
                'passed': passed,
                'metrics': {
                    'actual_rps': actual_rps,
                    'success_rate': success_rate,
                    'avg_response_time_ms': avg_response_time,
                    'total_requests': total_requests
                }
            }
            
        except Exception as e:
            return {
                'passed': False,
                'error': str(e)
            }
    
    def test_burst_load(self):
        """Test burst load with 300 concurrent requests"""
        try:
            print("   💥 Testing burst load (300 concurrent requests)...")
            
            results = {'success': 0, 'error': 0, 'response_times': []}
            results_lock = threading.Lock()
            
            def make_burst_request(request_id):
                try:
                    start_time = time.time()
                    response = requests.get(f"{self.load_balancer_url}/?burst_test={request_id}&_={int(time.time()*1000)}", timeout=10)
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
            burst_size = 300
            
            with concurrent.futures.ThreadPoolExecutor(max_workers=burst_size) as executor:
                futures = [executor.submit(make_burst_request, i) for i in range(burst_size)]
                concurrent.futures.wait(futures, timeout=60)
            
            total_time = time.time() - start_time
            total_requests = results['success'] + results['error']
            success_rate = results['success'] / total_requests if total_requests > 0 else 0
            
            avg_response_time = statistics.mean(results['response_times']) if results['response_times'] else 0
            max_response_time = max(results['response_times']) if results['response_times'] else 0
            
            print(f"   📊 Burst load results:")
            print(f"     Total time: {total_time:.1f}s")
            print(f"     Success rate: {success_rate*100:.1f}%")
            print(f"     Avg response time: {avg_response_time:.0f}ms")
            print(f"     Max response time: {max_response_time:.0f}ms")
            
            # Success criteria: >80% success rate, <500ms avg response time
            passed = success_rate > 0.80 and avg_response_time < 500
            
            return {
                'passed': passed,
                'metrics': {
                    'success_rate': success_rate,
                    'avg_response_time_ms': avg_response_time,
                    'max_response_time_ms': max_response_time,
                    'total_time_seconds': total_time
                }
            }
            
        except Exception as e:
            return {
                'passed': False,
                'error': str(e)
            }
    
    def test_low_latency(self):
        """Test low latency with 50 sequential requests"""
        try:
            print("   ⚡ Testing low latency performance...")
            
            response_times = []
            successful_requests = 0
            
            for i in range(50):
                try:
                    start_time = time.time()
                    response = self.session.get(f"{self.load_balancer_url}/?latency_test={i}&_={int(time.time()*1000)}", timeout=2)
                    end_time = time.time()
                    
                    response_time = (end_time - start_time) * 1000
                    response_times.append(response_time)
                    
                    if response.status_code == 200:
                        successful_requests += 1
                        
                except Exception:
                    pass
                
                time.sleep(0.02)  # 20ms between requests
            
            if response_times:
                avg_time = statistics.mean(response_times)
                min_time = min(response_times)
                max_time = max(response_times)
                median_time = statistics.median(response_times)
                
                print(f"   📊 Latency results:")
                print(f"     Avg: {avg_time:.0f}ms")
                print(f"     Min: {min_time:.0f}ms")
                print(f"     Max: {max_time:.0f}ms")
                print(f"     Median: {median_time:.0f}ms")
                
                # Success criteria: <20ms average latency
                passed = avg_time < 20 and successful_requests >= 45
                
                return {
                    'passed': passed,
                    'metrics': {
                        'avg_latency_ms': avg_time,
                        'min_latency_ms': min_time,
                        'max_latency_ms': max_time,
                        'median_latency_ms': median_time,
                        'successful_requests': successful_requests
                    }
                }
            else:
                return {'passed': False, 'error': 'No successful requests'}
            
        except Exception as e:
            return {
                'passed': False,
                'error': str(e)
            }
    
    def test_metrics_endpoint(self):
        """Test metrics endpoint functionality"""
        try:
            print("   📊 Testing metrics endpoint...")
            
            response = self.session.get(f"{self.load_balancer_url}/metrics", timeout=5)
            
            if response.status_code == 200:
                metrics = response.json()
                
                required_fields = ['requests_per_second', 'avg_response_time_ms', 'server_health', 'server_weights']
                missing_fields = [field for field in required_fields if field not in metrics]
                
                if not missing_fields:
                    print(f"     ✅ All required fields present")
                    print(f"     RPS: {metrics.get('requests_per_second', 'N/A')}")
                    print(f"     Avg Response Time: {metrics.get('avg_response_time_ms', 'N/A')}ms")
                    
                    return {
                        'passed': True,
                        'metrics': {
                            'response_code': response.status_code,
                            'metrics_data': metrics
                        }
                    }
                else:
                    return {
                        'passed': False,
                        'error': f"Missing fields: {missing_fields}"
                    }
            else:
                return {
                    'passed': False,
                    'error': f"HTTP {response.status_code}"
                }
                
        except Exception as e:
            return {
                'passed': False,
                'error': str(e)
            }
    
    def test_server_health(self):
        """Test server health management"""
        try:
            print("   🏥 Testing server health management...")
            
            # Make some requests to populate health data
            for i in range(20):
                try:
                    self.session.get(f"{self.load_balancer_url}/?health_test={i}", timeout=2)
                except:
                    pass
            
            # Check metrics for health data
            response = self.session.get(f"{self.load_balancer_url}/metrics", timeout=5)
            
            if response.status_code == 200:
                metrics = response.json()
                server_health = metrics.get('server_health', {})
                
                if server_health:
                    healthy_servers = sum(1 for health in server_health.values() if health.get('healthy', False))
                    print(f"     Healthy servers: {healthy_servers}/{len(server_health)}")
                    
                    return {
                        'passed': healthy_servers > 0,
                        'metrics': {
                            'total_servers': len(server_health),
                            'healthy_servers': healthy_servers,
                            'server_health': server_health
                        }
                    }
                else:
                    return {
                        'passed': False,
                        'error': 'No server health data available'
                    }
            else:
                return {
                    'passed': False,
                    'error': f"Metrics endpoint failed: HTTP {response.status_code}"
                }
                
        except Exception as e:
            return {
                'passed': False,
                'error': str(e)
            }
    
    def test_concurrent_users(self):
        """Simulate concurrent users accessing the load balancer"""
        try:
            print("   👥 Testing concurrent users simulation...")
            
            results = {'success': 0, 'error': 0, 'response_times': []}
            results_lock = threading.Lock()
            
            def simulate_user(user_id):
                user_session = requests.Session()
                user_results = {'success': 0, 'error': 0, 'times': []}
                
                # Each user makes 10 requests over 30 seconds
                for i in range(10):
                    try:
                        start_time = time.time()
                        response = user_session.get(f"{self.load_balancer_url}/?user={user_id}&req={i}&_={int(time.time()*1000)}", timeout=5)
                        end_time = time.time()
                        
                        response_time = (end_time - start_time) * 1000
                        user_results['times'].append(response_time)
                        
                        if response.status_code == 200:
                            user_results['success'] += 1
                        else:
                            user_results['error'] += 1
                            
                    except Exception:
                        user_results['error'] += 1
                    
                    time.sleep(3)  # 3 seconds between requests per user
                
                with results_lock:
                    results['success'] += user_results['success']
                    results['error'] += user_results['error']
                    results['response_times'].extend(user_results['times'])
                
                user_session.close()
            
            # Simulate 20 concurrent users
            num_users = 20
            with concurrent.futures.ThreadPoolExecutor(max_workers=num_users) as executor:
                futures = [executor.submit(simulate_user, user_id) for user_id in range(num_users)]
                concurrent.futures.wait(futures, timeout=120)
            
            total_requests = results['success'] + results['error']
            success_rate = results['success'] / total_requests if total_requests > 0 else 0
            avg_response_time = statistics.mean(results['response_times']) if results['response_times'] else 0
            
            print(f"   📊 Concurrent users results:")
            print(f"     Users: {num_users}")
            print(f"     Total requests: {total_requests}")
            print(f"     Success rate: {success_rate*100:.1f}%")
            print(f"     Avg response time: {avg_response_time:.0f}ms")
            
            # Success criteria: >90% success rate
            passed = success_rate > 0.90
            
            return {
                'passed': passed,
                'metrics': {
                    'num_users': num_users,
                    'total_requests': total_requests,
                    'success_rate': success_rate,
                    'avg_response_time_ms': avg_response_time
                }
            }
            
        except Exception as e:
            return {
                'passed': False,
                'error': str(e)
            }
    
    def test_stress_load(self):
        """Stress test with 500 RPS for 10 seconds"""
        try:
            print("   🔥 Stress testing with 500 RPS for 10 seconds...")
            
            results = {'success': 0, 'error': 0, 'response_times': []}
            results_lock = threading.Lock()
            
            def make_request(request_id):
                try:
                    start_time = time.time()
                    response = requests.get(f"{self.load_balancer_url}/?stress_test={request_id}&_={int(time.time()*1000)}", timeout=1)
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
            target_rps = 500
            duration = 10
            request_interval = 1.0 / target_rps
            request_id = 0
            
            with concurrent.futures.ThreadPoolExecutor(max_workers=200) as executor:
                futures = []
                
                while time.time() - start_time < duration:
                    future = executor.submit(make_request, request_id)
                    futures.append(future)
                    request_id += 1
                    
                    if request_id % 1000 == 0:
                        elapsed = time.time() - start_time
                        current_rps = request_id / elapsed
                        print(f"     Progress: {request_id} requests, {current_rps:.1f} RPS")
                    
                    time.sleep(request_interval)
                
                concurrent.futures.wait(futures, timeout=30)
            
            total_time = time.time() - start_time
            total_requests = results['success'] + results['error']
            actual_rps = total_requests / total_time
            success_rate = results['success'] / total_requests if total_requests > 0 else 0
            
            avg_response_time = statistics.mean(results['response_times']) if results['response_times'] else 0
            
            print(f"   📊 Stress test results:")
            print(f"     Actual RPS: {actual_rps:.1f}")
            print(f"     Success rate: {success_rate*100:.1f}%")
            print(f"     Avg response time: {avg_response_time:.0f}ms")
            
            # Success criteria: >50% success rate (stress test, so more lenient)
            passed = success_rate > 0.50
            
            return {
                'passed': passed,
                'metrics': {
                    'actual_rps': actual_rps,
                    'success_rate': success_rate,
                    'avg_response_time_ms': avg_response_time,
                    'total_requests': total_requests
                }
            }
            
        except Exception as e:
            return {
                'passed': False,
                'error': str(e)
            }
    
    def _print_test_metrics(self, metrics):
        """Print formatted test metrics"""
        for key, value in metrics.items():
            if isinstance(value, float):
                if 'time' in key.lower() or 'latency' in key.lower():
                    print(f"     {key}: {value:.1f}ms")
                elif 'rate' in key.lower() or 'percentage' in key.lower():
                    print(f"     {key}: {value:.1%}")
                else:
                    print(f"     {key}: {value:.2f}")
            elif isinstance(value, dict):
                print(f"     {key}: (detailed data available)")
            else:
                print(f"     {key}: {value}")
    
    def print_comprehensive_summary(self):
        """Print comprehensive test summary"""
        print("\n" + "=" * 70)
        print("🏆 COMPREHENSIVE TEST SUMMARY")
        print("=" * 70)
        
        passed_tests = sum(1 for result in self.test_results.values() if result['passed'])
        total_tests = len(self.test_results)
        
        print(f"Overall Result: {passed_tests}/{total_tests} tests passed")
        
        if passed_tests == total_tests:
            print("🎉 ALL TESTS PASSED! Load balancer is performing excellently!")
        elif passed_tests >= total_tests * 0.8:
            print("✅ GOOD PERFORMANCE! Most tests passed.")
        elif passed_tests >= total_tests * 0.6:
            print("⚠️  ACCEPTABLE PERFORMANCE! Some issues detected.")
        else:
            print("❌ POOR PERFORMANCE! Significant issues detected.")
        
        print("\nDetailed Results:")
        for test_name, result in self.test_results.items():
            status = "✅ PASSED" if result['passed'] else "❌ FAILED"
            print(f"  {status}: {test_name}")
            if not result['passed'] and 'error' in result:
                print(f"    Error: {result['error']}")
        
        # Performance summary
        print(f"\n🚀 Performance Highlights:")
        
        # Extract key metrics
        high_throughput = self.test_results.get('High Throughput (100 RPS)', {})
        if high_throughput.get('passed') and 'metrics' in high_throughput:
            metrics = high_throughput['metrics']
            print(f"  • Sustained 100 RPS: {metrics.get('actual_rps', 0):.1f} actual RPS")
            print(f"  • Success rate: {metrics.get('success_rate', 0):.1%}")
            print(f"  • Avg response time: {metrics.get('avg_response_time_ms', 0):.0f}ms")
        
        latency_test = self.test_results.get('Low Latency Verification', {})
        if latency_test.get('passed') and 'metrics' in latency_test:
            metrics = latency_test['metrics']
            print(f"  • Low latency: {metrics.get('avg_latency_ms', 0):.0f}ms average")
        
        wrr_test = self.test_results.get('Weighted Round-Robin Distribution', {})
        if wrr_test.get('passed'):
            print(f"  • Weighted Round-Robin: ✅ Distribution working correctly")
        
        print(f"\n📊 Recommendation:")
        if passed_tests == total_tests:
            print("   The load balancer is ready for production use!")
        elif passed_tests >= total_tests * 0.8:
            print("   The load balancer performs well but monitor the failed tests.")
        else:
            print("   The load balancer needs optimization before production use.")

def main():
    """Main function to run performance tests"""
    print("Starting High-Performance Load Balancer Test Suite...")
    print("This will test the weighted round-robin algorithm at 100+ RPS")
    
    tester = HighPerformanceLoadBalancerTest()
    
    try:
        success = tester.run_all_tests()
        
        if success:
            print("\n🎉 All tests completed successfully!")
            sys.exit(0)
        else:
            print("\n❌ Some tests failed. Check the results above.")
            sys.exit(1)
            
    except KeyboardInterrupt:
        print("\n⏹️  Tests interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n💥 Test suite error: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()
