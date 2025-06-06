#!/usr/bin/env python3

import subprocess
import time
import re

def test_load_balancer():
    print("=== Testing Load Balancer Distribution ===")
    
    # Track server counts
    server_counts = {'Server 1': 0, 'Server 2': 0, 'Server 3': 0, 'Unknown': 0}
    
    # Send 15 requests to the load balancer
    for i in range(15):
        try:
            # Send request using wget
            result = subprocess.run(
                ['wget', '-q', '-O', '-', f'http://10.0.0.100:8000/?req={i}'],
                capture_output=True, 
                text=True, 
                timeout=5
            )
            
            if result.returncode == 0:
                content = result.stdout
                # Use regex to find server ID
                match = re.search(r'<div class="server-id">([^<]+)</div>', content)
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
                    print(f"Request {i+1}: No server ID found in response")
            else:
                server_counts['Unknown'] += 1
                print(f"Request {i+1}: Error - {result.stderr}")
                
        except Exception as e:
            server_counts['Unknown'] += 1
            print(f"Request {i+1}: Exception - {str(e)}")
        
        # Small delay between requests
        time.sleep(0.5)
    
    # Print distribution summary
    print("\n=== Load Balancer Distribution Summary ===")
    total_requests = 15
    for server, count in sorted(server_counts.items()):
        percentage = (count / total_requests) * 100
        print(f"{server}: {count} requests ({percentage:.1f}%)")
    
    # Check if properly distributed
    active_servers = sum(1 for count in [
        server_counts['Server 1'],
        server_counts['Server 2'],
        server_counts['Server 3']
    ] if count > 0)
    
    if active_servers == 0:
        print("\n⚠️ ERROR: Load balancer is not working - no successful requests")
    elif active_servers == 1:
        print("\n⚠️ WARNING: All requests went to one server - load balancing is not working properly")
    elif active_servers > 1:
        print(f"\n✅ SUCCESS: Load balancer distributed requests across {active_servers} servers!")
        
        if active_servers == 3:
            max_count = max(server_counts['Server 1'], server_counts['Server 2'], server_counts['Server 3'])
            min_count = min(server_counts['Server 1'], server_counts['Server 2'], server_counts['Server 3'])
            if max_count - min_count <= 1:
                print("✅ PERFECT: Load distribution is even across all servers")
            else:
                print("⚠️ Distribution is uneven. Check load balancer algorithm.")

if __name__ == "__main__":
    test_load_balancer()
