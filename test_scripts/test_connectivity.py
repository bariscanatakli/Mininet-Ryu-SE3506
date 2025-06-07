#!/usr/bin/env python3

import subprocess
import time

# Define hosts to test
# These IPs should match your Mininet setup
HOSTS_TO_PING = {
    "h2": "10.0.0.2",
    "h3": "10.0.0.3",
    "lb": "10.0.0.100",
    "server1": "10.0.0.101",
    "server2": "10.0.0.102",
    "server3": "10.0.0.103",
    "nat_gw": "10.0.0.254" # Default gateway
}

# Define HTTP endpoints to test (from h1)
HTTP_ENDPOINTS = {
    "Load Balancer": "http://10.0.0.100:8000/",
    "Server 1": "http://10.0.0.101:8000/",
    "Server 2": "http://10.0.0.102:8000/",
    "Server 3": "http://10.0.0.103:8000/"
}

def check_ping(host_ip, host_name):
    """Pings a host and returns True if successful, False otherwise."""
    print(f"Pinging {host_name} ({host_ip})... ", end="")
    try:
        # Ping with 2 packets, timeout of 1 second for each
        command = ["ping", "-c", "2", "-W", "1", host_ip]
        result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=5)
        if result.returncode == 0:
            print("✓ Success")
            return True
        else:
            print(f"✗ Failed (return code: {result.returncode})")
            # print(f"Stderr: {result.stderr.decode().strip()}")
            return False
    except subprocess.TimeoutExpired:
        print("✗ Failed (timeout)")
        return False
    except Exception as e:
        print(f"✗ Failed (Error: {e})")
        return False

def check_http(url, service_name):
    """Checks HTTP connectivity to a URL using wget and returns True if successful."""
    print(f"Checking HTTP for {service_name} ({url})... ", end="")
    try:
        # wget with quiet mode, output to /dev/null, timeout 5s, 1 retry
        command = ["wget", "-q", "-O", "/dev/null", "--timeout=5", "--tries=1", url]
        result = subprocess.run(command, timeout=10)
        if result.returncode == 0:
            print("✓ Success")
            return True
        else:
            print(f"✗ Failed (wget return code: {result.returncode})")
            return False
    except subprocess.TimeoutExpired:
        print("✗ Failed (timeout)")
        return False
    except Exception as e:
        print(f"✗ Failed (Error: {e})")
        return False

def main():
    print("=== Basic Network Connectivity Test ===")
    print("(Run this script from a Mininet host, e.g., h1: h1 python3 ./test_connectivity.py)\n")

    all_pings_ok = True
    print("\n--- PING Tests ---")
    for name, ip in HOSTS_TO_PING.items():
        if not check_ping(ip, name):
            all_pings_ok = False
        time.sleep(0.1) # Small delay

    if all_pings_ok:
        print("\n✓ All ping tests passed.")
    else:
        print("\n✗ Some ping tests failed.")

    all_http_ok = True
    print("\n--- HTTP Tests ---")
    for name, url in HTTP_ENDPOINTS.items():
        if not check_http(url, name):
            all_http_ok = False
        time.sleep(0.1) # Small delay
    
    if all_http_ok:
        print("\n✓ All HTTP tests passed.")
    else:
        print("\n✗ Some HTTP tests failed.")

    print("\n=== Connectivity Test Complete ===")
    if all_pings_ok and all_http_ok:
        print("✓ Overall network connectivity appears GOOD.")
    else:
        print("✗ Some connectivity issues detected.")

if __name__ == "__main__":
    main()