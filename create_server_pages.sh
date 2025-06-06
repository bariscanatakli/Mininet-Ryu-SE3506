#!/bin/bash

# Create server-specific index pages
for i in {1..3}; do
  cat > server${i}_index.html << EOF
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>DASH Video Server ${i}</title>
    <style>
        body {
            font-family: Arial, sans-serif;
            margin: 40px auto;
            max-width: 800px;
            padding: 0 20px;
        }
        .server-info {
            background-color: #f8f9fa;
            border-radius: 5px;
            padding: 20px;
            margin-bottom: 20px;
            border-left: 5px solid #007bff;
        }
        .server-id {
            font-size: 24px;
            color: #007bff;
            margin-bottom: 10px;
        }
        .links a {
            display: inline-block;
            margin-right: 10px;
            padding: 8px 16px;
            background-color: #007bff;
            color: white;
            text-decoration: none;
            border-radius: 4px;
        }
        .links a:hover {
            background-color: #0056b3;
        }
    </style>
</head>
<body>
    <div class="server-info">
        <div class="server-id">Server ${i}</div>
        <p>You are being served by <strong>server${i}</strong> at IP 10.0.0.10${i}</p>
    </div>
    
    <h2>DASH Video Resources</h2>
    <div class="links">
        <a href="/simple_player.html">Simple Player</a>
        <a href="/enhanced_player.html">Enhanced Player</a>
        <a href="/bbb_30fps/bbb_30fps.mpd">Big Buck Bunny MPD</a>
    </div>
    
    <h2>Network Information</h2>
    <ul>
        <li>Hostname: server${i}</li>
        <li>IP Address: 10.0.0.10${i}</li>
        <li>Port: 8000</li>
        <li>Load Balancer: 10.0.0.100:8000</li>
    </ul>
</body>
</html>
EOF

  echo "Created server${i}_index.html"
done

echo "Now you can copy these files to each server's web directory"
