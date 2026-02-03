#!/bin/bash
#
# OpenRouter API Setup Script for Phoenix Notes Service
# Helps you configure your OpenRouter API key for testing
#

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m'

echo ""
echo -e "${CYAN}════════════════════════════════════════════════════════════════${NC}"
echo -e "${CYAN}  🔑 OPENROUTER API SETUP FOR PHOENIX NOTES${NC}"
echo -e "${CYAN}════════════════════════════════════════════════════════════════${NC}"
echo ""

# Check if .env exists
if [ -f ".env" ]; then
    echo -e "${YELLOW}⚠️  .env file already exists${NC}"
    CURRENT_KEY=$(grep "OPENROUTER_API_KEY" .env 2>/dev/null | cut -d'=' -f2 || echo "")
    if [ -n "$CURRENT_KEY" ] && [ "$CURRENT_KEY" != "sk-or-v1-your-openrouter-key" ]; then
        echo -e "${GREEN}✅ OpenRouter API key already configured${NC}"
        echo -e "   Key: ${CURRENT_KEY:0:20}...${CURRENT_KEY: -4}"
        echo ""
        read -p "Do you want to update it? (y/N): " UPDATE
        if [[ ! $UPDATE =~ ^[Yy]$ ]]; then
            echo -e "${GREEN}✅ Keeping existing configuration${NC}"
            exit 0
        fi
    fi
fi

echo -e "${BLUE}Step 1: Get Your OpenRouter API Key${NC}"
echo ""
echo "If you don't have an API key yet:"
echo "  1. Visit: https://openrouter.ai/settings/keys"
echo "  2. Sign up or log in (can use Google/GitHub)"
echo "  3. Click 'Create Key'"
echo "  4. Copy the key (starts with 'sk-or-v1-')"
echo ""
echo -e "${YELLOW}Note: OpenRouter offers FREE tier models!${NC}"
echo "  • google/gemini-2.5-pro-exp-03-25:free"
echo "  • meta-llama/llama-3.3-70b-instruct:free"
echo "  • mistralai/devstral-2512:free"
echo "  • 20 requests per minute limit"
echo ""

# Prompt for API key
read -s -p "Enter your OpenRouter API Key (starts with sk-or-v1-): " API_KEY
echo ""

# Validate key format
if [[ ! $API_KEY =~ ^sk-or-v1-[a-zA-Z0-9]+$ ]]; then
    echo -e "${RED}❌ Invalid API key format${NC}"
    echo "   Expected format: sk-or-v1-XXXXXXXXXXXX"
    exit 1
fi

echo -e "${GREEN}✅ API key format valid${NC}"
echo -e "   Key: ${API_KEY:0:20}...${API_KEY: -4}"
echo ""

# Create .env file
echo -e "${BLUE}Step 2: Creating .env configuration file...${NC}"

cat > .env << EOF
# ============================================
# Phoenix Encrypted Notes Environment
# ============================================

# API Security
API_KEY=dev-key-change-in-production

# Redis Configuration
REDIS_URL=redis://localhost:6379/0

# OpenRouter API (Required for LLM routing)
OPENROUTER_API_KEY=$API_KEY

# Application Settings
APP_URL=http://localhost:8000
APP_NAME=Phoenix Encrypted Notes

# Heartbeat Worker Schedule
REFLECTION_HOUR=2
REFLECTION_MINUTE=0

# Optional: GitHub Integration (for heartbeat archival)
# GITHUB_TOKEN=ghp_your_github_token
# GITHUB_REPO=yourusername/phoenix-notes

# ============================================
# DEVELOPMENT / TESTING
# ============================================

# Set to 'true' for development mode
DEBUG=false

# Log level (DEBUG, INFO, WARNING, ERROR)
LOG_LEVEL=INFO
EOF

echo -e "${GREEN}✅ .env file created successfully${NC}"
echo ""

# Set proper permissions
chmod 600 .env
echo -e "${GREEN}✅ File permissions set (600 - owner only)${NC}"
echo ""

# Test the API key
echo -e "${BLUE}Step 3: Testing API key...${NC}"
echo ""

TEST_RESPONSE=$(curl -s https://openrouter.ai/api/v1/auth/key \
    -H "Authorization: Bearer $API_KEY" \
    -w "\nHTTP_CODE:%{http_code}")

HTTP_CODE=$(echo "$TEST_RESPONSE" | grep "HTTP_CODE:" | cut -d: -f2)

if [ "$HTTP_CODE" == "200" ]; then
    echo -e "${GREEN}✅ API key is valid and active${NC}"
    
    # Parse response for details
    if command -v python3 &> /dev/null; then
        KEY_DATA=$(echo "$TEST_RESPONSE" | grep -v "HTTP_CODE:" | python3 -c "import sys,json; d=json.load(sys.stdin); print(f\"Label: {d.get('data',{}).get('label','N/A')}\")" 2>/dev/null || echo "")
        if [ -n "$KEY_DATA" ]; then
            echo "   $KEY_DATA"
        fi
    fi
    
    echo ""
    echo -e "${CYAN}════════════════════════════════════════════════════════════════${NC}"
    echo -e "${GREEN}  ✅ SETUP COMPLETE${NC}"
    echo -e "${CYAN}════════════════════════════════════════════════════════════════${NC}"
    echo ""
    echo -e "${YELLOW}Next steps:${NC}"
    echo "  1. Start the service: ./deploy_phoenix.sh"
    echo "  2. Test the API: ./test_burn_after_reading.sh"
    echo "  3. Access docs: http://localhost:8000/docs"
    echo ""
    echo -e "${CYAN}Your .env file is ready!${NC}"
    
elif [ "$HTTP_CODE" == "401" ]; then
    echo -e "${RED}❌ API key is invalid or expired${NC}"
    echo ""
    echo -e "${YELLOW}Please check your key and try again:${NC}"
    echo "  1. Visit: https://openrouter.ai/settings/keys"
    echo "  2. Verify the key exists and is active"
    echo "  3. Generate a new key if needed"
    echo ""
    rm -f .env
    exit 1
    
elif [ "$HTTP_CODE" == "000" ]; then
    echo -e "${YELLOW}⚠️  Could not connect to OpenRouter${NC}"
    echo "   This might be a network issue."
    echo ""
    echo -e "${GREEN}✅ .env file was still created${NC}"
    echo -e "   You can test the key later when online."
    echo ""
else
    echo -e "${YELLOW}⚠️  Unexpected response (HTTP $HTTP_CODE)${NC}"
    echo "   The API key was saved, but couldn't be verified."
    echo ""
fi

echo ""
echo -e "${CYAN}Configuration Summary:${NC}"
echo "  API Key: ${API_KEY:0:15}...${API_KEY: -4}"
echo "  Config File: .env (600 permissions)"
echo "  Free Tier: 20 RPM limit"
echo ""
