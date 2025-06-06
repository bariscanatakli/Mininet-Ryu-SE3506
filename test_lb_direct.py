#!/usr/bin/env python3

import subprocess
import time

def run_command(cmd):
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        return result.stdout.strip()
    except Exception as e:
        return f"Error: {str(e)}"

def main():
    print("=== Testing Load Balancer Distribution ===\n")
    
    # Send 15 requests to the load balancer
    for i in range(1, 16):
        # Add a request parameter to avoid caching
        result = run_command(f"wget -q -O - 'http://10.0.0.100:8000/?req={i}' | grep -A 1 'server-id'")
        print(f"Request {i}:\n{result}\n")
        time.sleep(0.3)  # Small delay between requests
    
    print("=== Testing Complete ===")
    print("If you see different server IDs above, your load balancer is working correctly!")

if __name__ == "__main__":
    main()
