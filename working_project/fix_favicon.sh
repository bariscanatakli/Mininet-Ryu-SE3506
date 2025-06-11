#!/bin/bash

# Create empty favicon file
touch favicon.ico

# Create directory if it doesn't exist
mkdir -p /tmp/lb_static_www/

# Copy favicon to the static directory
cp favicon.ico /tmp/lb_static_www/

echo "Favicon created and copied to /tmp/lb_static_www/"
