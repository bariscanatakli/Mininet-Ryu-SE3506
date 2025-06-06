#!/usr/bin/env python3

import subprocess
import re
import time
import sys

# Colors for terminal output
GREEN = '\033[92m'
YELLOW = '\033[93m'
RED = '\033[91m'
BLUE = '\033[94m'
RESET = '\033[0m'

def run_command(cmd):
    """Run command and return output"""
    try:
        result = subprocess.run(cmd, shell=True, check=True, text=True, capture_output=True)
        return result.stdout.strip()
    except subprocess.CalledProcessError as e:
        return f"ERROR: {e.stderr}"

def test_server_direct(server_num, port):
    """Test direct connection to a server"""
    print(f"{YELLOW}Testing direct connection to Server {server_num} (port {port})...{RESET}")
    output = run_command(f"wget -q -O - http://10.0.0.10{server_num}:{port}/")
    
    # Check if response contains correct server ID
    if f"Server {server_num}" in output:
        print(f"{GREEN}✓ Server {server_num} identifies correctly{RESET}")
        return True
    else:
        print(f"{RED}✗ Server {server_num} returned incorrect identification{RESET}")
        return False

def test_load_balancer(num_requests=15):
    """Test the load balancer distribution"""
    print(f"\n{BLUE}=== Testing Load Balancer Distribution (Round Robin) ==={RESET}")
    
    # Track requests to each server
    server_counts = {1: 0, 2: 0, 3: 0, 'unknown': 0}
    server_pattern = re.compile(r'<div class="server-id">Server (\d+)</div>')
    
    # Send multiple requests to load balancer
    for i in range(1, num_requests + 1):
        print(f"{YELLOW}Request {i}:{RESET}", end=" ")
        output = run_command(f"wget -q -O - http://10.0.0.100:8000/?req={i}")
        
        # Find server ID in the response
        match = server_pattern.search(output)
        if match:
            server_id = int(match.group(1))
            server_counts[server_id] += 1
            print(f"{GREEN}Served by Server {server_id}{RESET}")
        else:
            server_counts['unknown'] += 1
            print(f"{RED}Unknown server response{RESET}")
        
        # Small delay to avoid overwhelming the load balancer
        time.sleep(0.2)
    
    # Show distribution summary
    print(f"\n{BLUE}=== Load Balancing Results ==={RESET}")
    for server_id in [1, 2, 3]:
        percentage = (server_counts[server_id] / num_requests) * 100
        print(f"Server {server_id}: {server_counts[server_id]} requests ({percentage:.1f}%)")
    
    if server_counts['unknown'] > 0:
        percentage = (server_counts['unknown'] / num_requests) * 100
        print(f"{RED}Unknown: {server_counts['unknown']} requests ({percentage:.1f}%){RESET}")
    
    # Check if requests were properly distributed
    if server_counts[1] > 0 and server_counts[2] > 0 and server_counts[3] > 0:
        print(f"\n{GREEN}✓ Success! Load balancer distributed requests across all three servers.{RESET}")
        
        # Check how even the distribution is
        max_diff = max(server_counts[1], server_counts[2], server_counts[3]) - min(server_counts[1], server_counts[2], server_counts[3])
        if max_diff <= 1:
            print(f"{GREEN}✓ Perfect distribution! Maximum difference between servers: {max_diff}{RESET}")
        else:
            print(f"{YELLOW}⚠ Distribution is not perfectly even. Maximum difference: {max_diff}{RESET}")
    else:
        servers_used = sum(1 for sid in [1, 2, 3] if server_counts[sid] > 0)
        print(f"{RED}✗ Load balancer only distributed to {servers_used} servers.{RESET}")

if __name__ == "__main__":
    print(f"{BLUE}=== DASH Network Load Balancer Test ==={RESET}")
    
    # First, test direct connection to each server
    server1_ok = test_server_direct(1, 8001)
    server2_ok = test_server_direct(2, 8002)
    server3_ok = test_server_direct(3, 8003)
    
    if not (server1_ok and server2_ok and server3_ok):
        print(f"{RED}\n✗ Some servers are not working correctly. Fix them before testing the load balancer.{RESET}")
        sys.exit(1)
    
    # Now test the load balancer
    test_load_balancer()
