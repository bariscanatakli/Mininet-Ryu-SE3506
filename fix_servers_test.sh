#!/bin/bash

# Fix server 1
mininet> server1 bash -c 'cat > /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard/index.html << EOF
<!DOCTYPE html>
<html><head><title>Server 1</title></head>
<body><h1>DASH Streaming Server</h1><div class="server-id">You are connected to Server 1</div></body>
</html>
EOF'

# Fix server 2
mininet> server2 bash -c 'cat > /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard/index.html << EOF
<!DOCTYPE html>
<html><head><title>Server 2</title></head>
<body><h1>DASH Streaming Server</h1><div class="server-id">You are connected to Server 2</div></body>
</html>
EOF'

# Fix server 3
mininet> server3 bash -c 'cat > /home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/dashboard/index.html << EOF
<!DOCTYPE html>
<html><head><title>Server 3</title></head>
<body><h1>DASH Streaming Server</h1><div class="server-id">You are connected to Server 3</div></body>
</html>
EOF'
