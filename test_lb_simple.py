#!/usr/bin/env python3

import os
import time

def main():
    print("=== Testing Load Balancer Distribution ===")
    
    # Make 10 requests to the load balancer
    for i in range(10):
        print(f"\nRequest {i+1}:")
        os.system(f'wget -q -O - http://10.0.0.100:8000/?req={i} | grep server-id')
        time.sleep(0.5)
    
    print("\nTest completed. If you see different server IDs above, load balancing is working.")

if __name__ == "__main__":
    main()
