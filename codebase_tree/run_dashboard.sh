#!/bin/bash

# Memory Palace Dashboard Launcher
# Launches both FastAPI service and Streamlit dashboard

set -e

echo "🧠 MEMORY PALACE - Swarm Dashboard Launcher"
echo "=========================================="
echo ""

# Colors for output
GREEN='\033[0;32m'
CYAN='\033[0;36m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Configuration
API_PORT=8000
DASHBOARD_PORT=8501
REDIS_PORT=6379

# Check if Redis is running
echo -e "${CYAN}🔍 Checking Redis...${NC}"
if ! redis-cli ping > /dev/null 2>&1; then
    echo -e "${YELLOW}⚠️  Redis not running. Starting Redis...${NC}"
    redis-server --daemonize yes
    sleep 2
    if redis-cli ping > /dev/null 2>&1; then
        echo -e "${GREEN}✅ Redis started on port $REDIS_PORT${NC}"
    else
        echo -e "${YELLOW}❌ Failed to start Redis. Please start it manually:${NC}"
        echo "   redis-server"
        exit 1
    fi
else
    echo -e "${GREEN}✅ Redis is running${NC}"
fi

echo ""

# Activate virtual environment if it exists
if [ -d "venv" ]; then
    echo -e "${CYAN}🔌 Activating virtual environment...${NC}"
    source venv/bin/activate
fi

# Check if dependencies are installed
echo -e "${CYAN}📦 Checking dependencies...${NC}"
pip install -q -r requirements.txt
echo -e "${GREEN}✅ Dependencies installed${NC}"

echo ""

# Function to cleanup processes on exit
cleanup() {
    echo ""
    echo -e "${YELLOW}🛑 Shutting down services...${NC}"
    if [ -n "$API_PID" ]; then
        kill $API_PID 2>/dev/null || true
        echo "   API service stopped"
    fi
    if [ -n "$DASHBOARD_PID" ]; then
        kill $DASHBOARD_PID 2>/dev/null || true
        echo "   Dashboard stopped"
    fi
    exit 0
}

# Set trap to cleanup on exit
trap cleanup INT TERM EXIT

echo -e "${CYAN}🚀 Starting services...${NC}"
echo ""

# Start FastAPI service in background
echo -e "${CYAN}▶️  Starting FastAPI service on port $API_PORT...${NC}"
uvicorn main:app --host 0.0.0.0 --port $API_PORT --reload > api.log 2>&1 &
API_PID=$!
sleep 3

# Check if API started successfully
if ! curl -s http://localhost:$API_PORT/health > /dev/null; then
    echo -e "${YELLOW}⚠️  Waiting for API to start...${NC}"
    sleep 3
fi

if curl -s http://localhost:$API_PORT/health > /dev/null; then
    echo -e "${GREEN}✅ FastAPI service running on http://localhost:$API_PORT${NC}"
    echo -e "   API Docs: http://localhost:$API_PORT/docs"
else
    echo -e "${YELLOW}⚠️  API may still be starting. Check api.log for details.${NC}"
fi

echo ""

# Start Streamlit dashboard in background
echo -e "${CYAN}▶️  Starting Streamlit dashboard on port $DASHBOARD_PORT...${NC}"
streamlit run dashboard.py --server.port $DASHBOARD_PORT --server.address 0.0.0.0 > dashboard.log 2>&1 &
DASHBOARD_PID=$!
sleep 5

# Check if dashboard started
echo -e "${GREEN}✅ Dashboard running on http://localhost:$DASHBOARD_PORT${NC}"

echo ""
echo "=========================================="
echo -e "${GREEN}🎉 Memory Palace is online!${NC}"
echo ""
echo -e "📊 Dashboard: ${CYAN}http://localhost:$DASHBOARD_PORT${NC}"
echo -e "🔌 API:      ${CYAN}http://localhost:$API_PORT${NC}"
echo -e "📖 API Docs: ${CYAN}http://localhost:$API_PORT/docs${NC}"
echo ""
echo -e "${YELLOW}📱 Mobile Access:${NC}"
echo "   For mobile access, run: ./tunnel_mobile.sh"
echo ""
echo -e "${YELLOW}Press Ctrl+C to stop all services${NC}"
echo "=========================================="
echo ""

# Monitor both processes
wait $API_PID $DASHBOARD_PID
