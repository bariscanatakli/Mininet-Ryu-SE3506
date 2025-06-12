#!/bin/bash

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}=== DASH Video Files Setup Check ===${NC}"

# Define paths
BBB_DIR="/home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/bbb_30fps"
DASH_PLAYER_PATH="/home/mininet/flowMeMaybe/dash_network_project/Mininet-Ryu-SE3506/working_project/dashplayer.html"

# Check if BBB directory exists
echo -e "${YELLOW}Checking for Big Buck Bunny DASH files...${NC}"
if [ ! -d "$BBB_DIR" ]; then
    echo -e "${RED}Error: bbb_30fps directory not found at ${BBB_DIR}${NC}"
    echo -e "${YELLOW}Would you like to create directory structure? (y/n)${NC}"
    read -r create_dir
    
    if [[ $create_dir == "y" || $create_dir == "Y" ]]; then
        echo -e "${YELLOW}Creating directory structure...${NC}"
        mkdir -p "$BBB_DIR"
        echo -e "${GREEN}Directory created: ${BBB_DIR}${NC}"
        
        # Create sample MPD file if it doesn't exist
        echo -e "${YELLOW}Creating sample MPD file...${NC}"
        cat > "${BBB_DIR}/bbb_30fps.mpd" << EOF
<?xml version="1.0" encoding="utf-8"?>
<MPD xmlns="urn:mpeg:dash:schema:mpd:2011" minBufferTime="PT1.500S" type="static" mediaPresentationDuration="PT634.566S" maxSegmentDuration="PT5.000S" profiles="urn:mpeg:dash:profile:isoff-live:2011,http://dashif.org/guidelines/dash264">
  <Period duration="PT634.566S">
    <AdaptationSet segmentAlignment="true" maxWidth="1920" maxHeight="1080" maxFrameRate="30" par="16:9">
      <Representation id="1" mimeType="video/mp4" codecs="avc1.64001f" width="480" height="270" frameRate="30" sar="1:1" bandwidth="500000">
        <SegmentTemplate timescale="30000" media="bbb_30fps_480x270_500k_$Number$.m4s" initialization="bbb_30fps_480x270_500k_init.mp4" startNumber="1" duration="150000"/>
      </Representation>
      <Representation id="2" mimeType="video/mp4" codecs="avc1.64001f" width="640" height="360" frameRate="30" sar="1:1" bandwidth="1000000">
        <SegmentTemplate timescale="30000" media="bbb_30fps_640x360_1000k_$Number$.m4s" initialization="bbb_30fps_640x360_1000k_init.mp4" startNumber="1" duration="150000"/>
      </Representation>
      <Representation id="3" mimeType="video/mp4" codecs="avc1.64001f" width="1280" height="720" frameRate="30" sar="1:1" bandwidth="2000000">
        <SegmentTemplate timescale="30000" media="bbb_30fps_1280x720_2000k_$Number$.m4s" initialization="bbb_30fps_1280x720_2000k_init.mp4" startNumber="1" duration="150000"/>
      </Representation>
    </AdaptationSet>
  </Period>
</MPD>
EOF
        echo -e "${GREEN}Created sample MPD file${NC}"
    else
        echo -e "${RED}Please create the directory and download DASH video files${NC}"
        exit 1
    fi
else
    echo -e "${GREEN}Found bbb_30fps directory${NC}"
    
    # Check for MPD file
    if [ ! -f "${BBB_DIR}/bbb_30fps.mpd" ]; then
        echo -e "${RED}Error: MPD file not found at ${BBB_DIR}/bbb_30fps.mpd${NC}"
        echo -e "${YELLOW}Please ensure you have proper DASH video files${NC}"
    else
        echo -e "${GREEN}Found MPD file: ${BBB_DIR}/bbb_30fps.mpd${NC}"
        
        # Count video segments
        segment_count=$(find "$BBB_DIR" -name "*.m4s" | wc -l)
        init_count=$(find "$BBB_DIR" -name "*init.mp4" | wc -l)
        
        echo -e "${GREEN}Found $segment_count video segments and $init_count initialization files${NC}"
    fi
fi

# Check if player file exists
echo -e "${YELLOW}Checking for DASH player...${NC}"
if [ -f "$DASH_PLAYER_PATH" ]; then
    echo -e "${GREEN}Found DASH player at $DASH_PLAYER_PATH${NC}"
else
    echo -e "${RED}DASH player not found at $DASH_PLAYER_PATH${NC}"
    echo -e "${YELLOW}Please ensure you've created the dashplayer.html file${NC}"
fi

# Copy DASH player to load balancer static directory
echo -e "${YELLOW}Copying DASH player to load balancer static directory...${NC}"
mkdir -p /tmp/lb_static_www
cp "$DASH_PLAYER_PATH" /tmp/lb_static_www/
echo -e "${GREEN}Player copied to /tmp/lb_static_www/dashplayer.html${NC}"

echo -e "${YELLOW}Testing load balancer access...${NC}"
if nc -z -w1 10.0.0.100 8000 &>/dev/null; then
    echo -e "${GREEN}Load balancer is running at 10.0.0.100:8000${NC}"
    echo -e "${GREEN}Access the player at: http://10.0.0.100:8000/dashplayer.html${NC}"
else
    echo -e "${YELLOW}Load balancer not detected. Is your network running?${NC}"
    echo -e "${YELLOW}Please start the network with: sudo python3 enhanced_network.py${NC}"
fi

echo -e "${BLUE}=== Setup Check Complete ===${NC}"
