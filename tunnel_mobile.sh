#!/bin/bash

# Mobile Tunneling Script for Memory Palace Dashboard
# Creates a public tunnel to access dashboard from mobile devices

set -e

echo "📱 MOBILE TUNNEL SETUP"
echo "======================"
echo ""

# Colors
GREEN='\033[0;32m'
CYAN='\033[0;36m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

# Check which tunneling service is available
echo -e "${CYAN}🔍 Checking tunneling options...${NC}"

# Option 1: ngrok (most popular)
if command -v ngrok &> /dev/null; then
    echo -e "${GREEN}✅ ngrok found${NC}"
    TUNNEL_SERVICE="ngrok"
    
# Option 2: cloudflared (Cloudflare)
elif command -v cloudflared &> /dev/null; then
    echo -e "${GREEN}✅ cloudflared found${NC}"
    TUNNEL_SERVICE="cloudflared"
    
# Option 3: localtunnel (npm-based)
elif command -v lt &> /dev/null; then
    echo -e "${GREEN}✅ localtunnel found${NC}"
    TUNNEL_SERVICE="localtunnel"
    
else
    echo -e "${YELLOW}⚠️  No tunneling service found${NC}"
    echo ""
    echo "Please install one of the following:"
    echo ""
    echo "1. ngrok (Recommended):"
    echo "   brew install ngrok/ngrok/ngrok"
    echo "   # OR download from: https://ngrok.com/download"
    echo "   # Then configure: ngrok authtoken <YOUR_TOKEN>"
    echo ""
    echo "2. cloudflared (Cloudflare):"
    echo "   brew install cloudflared"
    echo "   # OR: https://developers.cloudflare.com/cloudflare-one/connections/connect-apps/install-and-setup/installation"
    echo ""
    echo "3. localtunnel (npm):"
    echo "   npm install -g localtunnel"
    echo ""
    exit 1
fi

echo ""
echo -e "${CYAN}🚀 Creating tunnel to your dashboard...${NC}"
echo ""

# Create tunnel based on service
case $TUNNEL_SERVICE in
    ngrok)
        echo -e "${CYAN}Using ngrok to create tunnel...${NC}"
        echo -e "${YELLOW}Note: Free tier tunnels expire after 2 hours${NC}"
        echo ""
        echo -e "${GREEN}Dashboard will be available at a public URL shortly...${NC}"
        echo ""
        ngrok http 8501
        ;;
        
    cloudflared)
        echo -e "${CYAN}Using Cloudflare Tunnel...${NC}"
        echo -e "${GREEN}Dashboard will be available at a public URL shortly...${NC}"
        echo ""
        cloudflared tunnel --url http://localhost:8501
        ;;
        
    localtunnel)
        echo -e "${CYAN}Using LocalTunnel...${NC}"
        echo -e "${YELLOW}Note: You'll need to click a link to authorize the tunnel${NC}"
        echo ""
        echo -e "${GREEN}Dashboard will be available at:${NC}"
        lt --port 8501
        ;;
esac
