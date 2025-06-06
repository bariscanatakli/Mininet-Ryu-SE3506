#!/usr/bin/env python3

import subprocess
import time
import re

def test_load_balancer():
    print("\n=== Testing Load Balancer Distribution ===\n")
    
    # Track server counts
    server_counts = {'Server 1': 0, 'Server 2': 0, 'Server 3': 0, 'Unknown': 0}
    
    # Send 15 requests to the load balancer
    for i in range(15):
        try:
            # Send request using wget with unique query param to avoid caching
            cmd = f"wget -q -O - 'http://10.0.0.100:8000/?req={i}'"
            result = subprocess.check_output(cmd, shell=True, text=True)
            
            # Find server ID using regex
            match = re.search(r'<div class="server-id">([^<]+)</div>', result)
            
            if match:
                server_name = match.group(1)
                if server_name in server_counts:
                    server_counts[server_name] += 1
                    print(f"Request {i+1}: {server_name}")
                else:
                    server_counts['Unknown'] += 1
                    print(f"Request {i+1}: Unknown server: {server_name}")
            else:
                server_counts['Unknown'] += 1
                print(f"Request {i+1}: No server information found")
                
        except subprocess.CalledProcessError as e:
            server_counts['Unknown'] += 1
            print(f"Request {i+1}: Error - {e}")
        
        # Small delay between requests
        time.sleep(0.3)
    
    # Print summary
    print("\n=== Load Balancer Distribution Summary ===")
    total_requests = sum(server_counts.values())
    for server, count in sorted(server_counts.items()):
        percentage = (count / total_requests) * 100
        print(f"{server}: {count} requests ({percentage:.1f}%)")
    
    # Check if properly distributed
    active_servers = sum(1 for count in [
        server_counts['Server 1'],
        server_counts['Server 2'],
        server_counts['Server 3']
    ] if count > 0)
    
    print("\n=== Load Balancer Status ===")
    if server_counts['Unknown'] == total_requests:
        print("FAILURE: Load balancer is not working at all")
    elif active_servers == 1:
        print("WARNING: All requests went to one server - not properly load balanced")
    elif active_servers > 1:
        print(f"SUCCESS: Load balancer is working! Distributed across {active_servers} servers")

if __name__ == "__main__":
    test_load_balancer()
