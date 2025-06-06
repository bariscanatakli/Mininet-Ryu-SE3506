#!/usr/bin/env python3

import subprocess
import time
import sys
import re

def run_cmd(cmd):
    """Run a command and return the output and return code"""
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=10)
        return result.stdout.strip(), result.returncode
    except subprocess.TimeoutExpired:
        return "Error: Command timed out", -1 # Using -1 for timeout
    except Exception as e:
        return f"Error: {str(e)}", -2 # Using -2 for other exceptions


def test_load_balancer():
    print("=== Testing Load Balancer Distribution ===")
    
    # Test direct connection to each server first
    print("\nTesting direct server connections:")
    servers_working = True
    
    for i in range(1, 4): # Assuming 3 servers for this test script
        # Check for the specific server ID string
        output, rc = run_cmd(f"wget -q -O - http://10.0.0.10{i}:8000/ | grep 'You are connected to Server {i}'")
        if rc == 0 and output: # Grep returns 0 if match found
            print(f"✓ Server {i} (10.0.0.10{i}) correctly identified.")
        else:
            full_output, _ = run_cmd(f"wget -q -O - http://10.0.0.10{i}:8000/")
            print(f"✗ Server {i} (10.0.0.10{i}) not correctly identified or unreachable. RC: {rc}. Grep Output: '{output}'. Full Output (first 100 chars): '{full_output[:100]}'")
            servers_working = False
    
    if not servers_working:
        print("\n✗ Some backend servers are not working correctly. Load balancer test might fail or be misleading.")
        # Optionally, exit here if strict testing is required:
        # print("Exiting due to backend server issues.")
        # return

    # Track server distribution
    server_counts = {1: 0, 2: 0, 3: 0, 'Unknown': 0}
    
    print("\nTesting load balancer (15 requests):")
    # Make requests to the load balancer
    for i in range(1, 16):
        # print(f"\nRequest {i}:") # Verbose, can be enabled for debugging
        output, rc = run_cmd(f"wget -q -O - http://10.0.0.100:8000/?req={i}")
        
        if rc != 0:
            print(f"Request {i}: Error connecting to load balancer (10.0.0.100:8000). RC: {rc}. Output: {output}")
            server_counts['Unknown'] += 1
            time.sleep(0.3)
            continue

        # Determine which server responded
        match_server1 = re.search(r'You are connected to Server 1', output)
        match_server2 = re.search(r'You are connected to Server 2', output)
        match_server3 = re.search(r'You are connected to Server 3', output)

        if match_server1:
            # print("Request {i}: Served by Server 1")
            server_counts[1] += 1
        elif match_server2:
            # print("Request {i}: Served by Server 2")
            server_counts[2] += 1
        elif match_server3:
            # print("Request {i}: Served by Server 3")
            server_counts[3] += 1
        else:
            print(f"Request {i}: Unknown server response. Output (first 100 chars): '{output[:100]}...'")
            server_counts['Unknown'] += 1
        
        # Small delay between requests
        time.sleep(0.3)
    
    # Print distribution summary
    print("\n=== Load Balancer Distribution Summary ===")
    total_requests = 15
    for server_id_key in [1, 2, 3, 'Unknown']:
        count = server_counts[server_id_key]
        percentage = (count / total_requests) * 100 if total_requests > 0 else 0
        print(f"Server {server_id_key}: {count} requests ({percentage:.1f}%)")
    
    # Check distribution quality
    active_servers = sum(1 for sid in [1, 2, 3] if server_counts[sid] > 0)
    
    # Define SERVERS for the evenness check, matching the typical setup
    SERVERS_CONFIG_FOR_TEST = ["http://10.0.0.101:8000", "http://10.0.0.102:8000", "http://10.0.0.103:8000"]

    if server_counts['Unknown'] == total_requests:
         print("\n⚠️ ERROR: All requests to LB resulted in Unknown responses or errors!")
    elif active_servers == 0 and server_counts['Unknown'] < total_requests :
        print("\n⚠️ ERROR: Load balancer is not working - no successful requests to known servers!")
    elif active_servers < 3 and active_servers > 0:
        print(f"\n⚠️ WARNING: Load balancer only distributed requests to {active_servers} server(s). Expected 3.")
    elif active_servers == 3:
        print("\n✓ SUCCESS: Load balancer distributed requests across all 3 servers!")
        
        min_reqs = min(server_counts[1], server_counts[2], server_counts[3])
        max_reqs = max(server_counts[1], server_counts[2], server_counts[3])
        # A simple check for evenness: difference should not be too large.
        # For 15 requests and 3 servers, ideal is 5 each. Max diff of 1 is perfect.
        # Max diff of total_requests / num_servers could be a threshold for "reasonably even".
        if max_reqs - min_reqs <= (total_requests // len(SERVERS_CONFIG_FOR_TEST)) + 1 : 
             print("✓ Distribution is reasonably even.")
        else:
            print(f"⚠️ Distribution might be uneven (min: {min_reqs}, max: {max_reqs})")
    else: # Should not happen if logic is correct
        print("\nLoad balancer status unclear. Review counts.")

if __name__ == "__main__":
    test_load_balancer()
