# 🧠 Memory Palace Dashboard

A real-time Streamlit dashboard for visualizing and managing the Multi-Agent Swarm with cyberpunk aesthetics.

![Dashboard Preview](https://img.shields.io/badge/Dashboard-Cyberpunk-00ff9f?style=for-the-badge)
![Streamlit](https://img.shields.io/badge/Built%20with-Streamlit-FF4B4B?style=for-the-badge)

## 🎯 Features

### 1. 🕸️ Knowledge Graph Visualization
- Interactive 2D graph using `streamlit-agraph`
- **Nodes**: Color-coded by category
  - 🟢 Technical (neon green)
  - 🩷 Personal (magenta)
  - 🔵 Project (cyan)
  - 🟡 General (yellow)
- **Edges**: Show predicate relationships with arrows
- **Interactions**: Click nodes to see importance score and timestamp
- **Physics**: Adjustable gravity and spring forces

### 2. 📡 War Room (Swarm Monitor)
- Real-time agent status board
- Shows: Agent Role, Current Task, Last Action
- **Token Efficiency Meter**: Visual progress bar showing 97% compression
- **Metrics**: Active agents, pending handoffs, system status
- **Collaboration Matrix**: Which agents can access whose memory

### 3. ⚡ Intervention Console
- **Manual Triple Injection**: Directly add facts to the knowledge graph
- **Handoff Override**: Manually trigger agent transitions
- **Swarm Broadcast**: Send messages to all agents
- Emergency controls when automation fails

### 4. 📜 Log Viewer
- **Archival Errors**: Recent Git/GitHub sync issues
- **Long-term Memory**: Archived weekly reflections
- **System Status**: API, Redis, Dashboard health checks
- Scrollable terminal-style display

### 5. 🎨 Cyberpunk Theme
- Dark mode with neon accents
- Terminal/monospace fonts
- Glowing text effects
- Animated cursor
- Retro-futuristic aesthetics

## 🚀 Quick Start

### Prerequisites

```bash
# Ensure you have the full system running:
# - Redis server
# - FastAPI service (main.py)
# - Dependencies installed
```

### Option 1: Automated Launch (Recommended)

```bash
# Launch both API and Dashboard simultaneously
./run_dashboard.sh
```

This script will:
1. ✅ Check if Redis is running (start if not)
2. ✅ Activate virtual environment
3. ✅ Install/update dependencies
4. ✅ Start FastAPI service (port 8000)
5. ✅ Start Streamlit dashboard (port 8501)
6. ✅ Monitor both services

**Output:**
```
🧠 MEMORY PALACE - Swarm Dashboard Launcher
==========================================
🔍 Checking Redis...
✅ Redis is running
🔌 Activating virtual environment...
📦 Checking dependencies...
✅ Dependencies installed

🚀 Starting services...
▶️  Starting FastAPI service on port 8000...
✅ FastAPI service running on http://localhost:8000
▶️  Starting Streamlit dashboard on port 8501...
✅ Dashboard running on http://localhost:8501

==========================================
🎉 Memory Palace is online!

📊 Dashboard: http://localhost:8501
🔌 API:      http://localhost:8000
📖 API Docs: http://localhost:8000/docs

Press Ctrl+C to stop all services
```

### Option 2: Manual Launch

**Terminal 1 - API Service:**
```bash
source venv/bin/activate
uvicorn main:app --reload --port 8000
```

**Terminal 2 - Dashboard:**
```bash
source venv/bin/activate
streamlit run dashboard.py --server.port 8501
```

**Terminal 3 - Redis (if not running):**
```bash
redis-server
```

## 📱 Mobile Access

To view the dashboard on your mobile device, you need to create a public tunnel.

### Option 1: Automated Tunnel (Recommended)

```bash
# First, ensure dashboard is running locally
./run_dashboard.sh

# Then in another terminal, create tunnel
./tunnel_mobile.sh
```

### Option 2: Manual Tunnel Setup

#### Using ngrok (Recommended)

```bash
# Install ngrok
brew install ngrok/ngrok/ngrok

# Configure with your authtoken (get from ngrok.com)
ngrok authtoken <YOUR_AUTHTOKEN>

# Create tunnel to dashboard
ngrok http 8501

# Output will show public URL:
# Forwarding: https://abc123.ngrok.io -> http://localhost:8501
```

#### Using Cloudflare Tunnel

```bash
# Install cloudflared
brew install cloudflared

# Create tunnel
cloudflared tunnel --url http://localhost:8501

# Output will show public URL
```

#### Using LocalTunnel (npm)

```bash
# Install localtunnel
npm install -g localtunnel

# Create tunnel
lt --port 8501

# You'll get a URL like: https://abc.loca.lt
# Note: Click the authorization link when prompted
```

### Mobile Access Steps

1. **Start the dashboard locally:**
   ```bash
   ./run_dashboard.sh
   ```

2. **Create tunnel:**
   ```bash
   ./tunnel_mobile.sh
   # Or manually: ngrok http 8501
   ```

3. **Get public URL:**
   - ngrok: Copy the `https://` URL from output
   - cloudflared: Copy the URL from output
   - localtunnel: Copy the URL and click auth link

4. **Open on mobile:**
   - Open your phone's browser
   - Navigate to the public URL
   - Bookmark for easy access!

### Security Notes for Mobile Access

⚠️ **Important:** Public tunnels expose your dashboard to the internet:

1. **Use API Key protection** (already implemented)
2. **Don't share the URL publicly**
3. **Disable tunnel when not needed**
4. **Consider ngrok's OAuth protection for team access:**
   ```bash
   ngrok http 8501 --oauth=google --oauth-allow-email=user@company.com
   ```

## 🎮 Dashboard Usage Guide

### Tab 1: Knowledge Graph 🕸️

**Visualizing Agent Memories:**
1. Select an agent from the dropdown (or "All Agents")
2. The graph will display recent triples as nodes and relationships
3. **Click nodes** to see:
   - Category (Technical/Personal/Project)
   - Importance score (1-10)
   - Timestamp
4. **Adjust physics**:
   - Enable/disable physics simulation
   - Modify gravity (node attraction)
   - Change spring length (edge tension)

**Example:**
```
System --requires--> PostgreSQL
  ↓                    ↓
[Technical]         [Technical]
Importance: 9      Importance: 8
```

### Tab 2: War Room 📡

**Monitoring Agent Status:**

**Header Metrics:**
- 🤖 Active Agents: How many are currently working
- 🤝 Pending Handoffs: Tasks waiting to be transferred
- 💾 Token Efficiency: Compression savings meter
- 🕐 Last Update: Auto-refresh timestamp

**Token Efficiency Meter:**
```
[████████████░░░░░░░░] 92.5%
RAW: ~2,500 tokens → COMPRESSED: ~187 tokens
SAVINGS: 92.5%
```

**Agent Cards:**
Each card shows:
- ◉ Agent Name with status indicator
- ID, Role, Current Task
- Recent triples (expandable)
- Last active timestamp

**Status Colors:**
- 🟢 **Thinking** (neon green)
- 🔵 **Writing** (cyan)
- 🩷 **Idle** (magenta)
- 🟡 **Handoff** (yellow)
- 🟠 **Waiting** (orange)
- ⚫ **Offline** (gray)

### Tab 3: Intervention Console ⚡

**Manual Triple Injection:**

Use when you need to directly add facts to an agent's memory:

```
🎯 Target Agent: agent-arch-001
📌 Subject: System
🔗 Predicate: requires
🎯 Object: OAuth2 integration
⭐ Importance: 9/10

🚀 INJECT TRIPLE
```

**Handoff Override:**

Manually transfer tasks between agents:

```
📤 From: agent-arch-001 (Architect)
📥 To: agent-dev-001 (Developer)
📝 Task: "Database schema design complete"
⏭️ Next Steps:
  1. Implement User model
  2. Create authentication service
  3. Add API endpoints
🚨 Priority: high

🔄 EXECUTE HANDOFF
```

**Swarm Broadcast:**

Send messages to all agents:

```
📨 Message: "Switching from MySQL to PostgreSQL"
📤 From: agent-arch-001
🚨 Importance: critical

📡 BROADCAST TO SWARM
```

### Tab 4: Log Viewer 📜

**Archival Errors:**
- Shows recent Git/GitHub sync failures
- Color-coded: Red for errors, Green for info
- Auto-refreshes every 10 seconds

**Long-term Memory Archive:**
- Expand weekly reflection entries
- View archived summaries from heartbeat worker
- Terminal-style formatting

**System Status:**
- ✅ API: Online/Offline
- ✅ Redis: Connected/Disconnected
- ✅ Dashboard: Operational

## 🔧 Configuration

### Sidebar Settings

Access these in the left sidebar:

1. **🔌 API Base URL**
   - Default: `http://localhost:8000`
   - Change if API runs on different host/port

2. **🔑 API Key**
   - Default: `dev-key-change-in-production`
   - Must match the API's API_KEY env var

3. **🔄 Auto Refresh**
   - Enable/disable automatic data updates
   - Adjustable interval (5-60 seconds)

### Environment Variables

Create `.env` file for configuration:

```bash
# API Configuration
API_BASE_URL=http://localhost:8000
API_KEY=your-secure-api-key

# Dashboard Settings
DASHBOARD_PORT=8501
DASHBOARD_TITLE="Memory Palace"

# Mobile Tunnel (optional)
NGROK_AUTHTOKEN=your_ngrok_token
```

## 🎨 Customization

### Modifying the Theme

Edit the CSS in `dashboard.py`:

```python
# Colors
color: #00ff9f  # Neon Green (Primary)
color: #00d9ff  # Cyan (Secondary)
color: #ff00ff  # Magenta (Accents)
color: #ff0040  # Red (Errors)

# Fonts
font-family: 'Courier New', monospace

# Effects
text-shadow: 0 0 10px #00ff9f  # Glow effect
box-shadow: 0 0 20px rgba(0, 255, 159, 0.2)  # Card glow
```

### Adding New Visualizations

```python
# In dashboard.py, add to appropriate tab

# Example: Add a bar chart
import plotly.express as px

fig = px.bar(
    data,
    x="agent_id",
    y="triples_created",
    title="Triples per Agent",
    color_discrete_sequence=["#00ff9f"]
)
fig.update_layout(
    plot_bgcolor="#0a0a0f",
    paper_bgcolor="#0a0a0f",
    font_color="#00ff9f"
)
st.plotly_chart(fig)
```

## 🐛 Troubleshooting

### Dashboard Won't Load

```bash
# Check if API is running
curl http://localhost:8000/health

# Check dashboard logs
tail -f dashboard.log

# Restart with fresh logs
rm dashboard.log
streamlit run dashboard.py
```

### Mobile Tunnel Not Working

```bash
# Check if ngrok is installed
which ngrok

# Verify authtoken is set
ngrok authtoken <token>

# Check if port 8501 is free
lsof -i :8501
```

### Graph Not Displaying

```bash
# Install streamlit-agraph
pip install streamlit-agraph

# Check browser console for JavaScript errors
# Try different browser (Chrome recommended)
```

### API Connection Errors

1. **Verify API is running:**
   ```bash
   curl http://localhost:8000/health
   ```

2. **Check API key:**
   - Must match between API and dashboard
   - Check `.env` file or sidebar settings

3. **CORS issues:**
   - API allows all origins in development
   - For production, configure allowed origins

## 📊 Performance Tips

### For Large Swarms (10+ Agents)

1. **Increase refresh interval:**
   - Set to 30-60 seconds instead of 10
   - Reduces API load

2. **Limit graph nodes:**
   - Show only top 20 triples per agent
   - Filter by importance (≥7)

3. **Use pagination:**
   - For log viewers
   - For agent lists

### For Mobile Optimization

1. **Simplify graph:**
   - Disable physics on mobile
   - Show fewer nodes

2. **Reduce auto-refresh:**
   - Set to 30-60 seconds
   - Saves battery

3. **Use data saver mode:**
   - Add toggle to fetch minimal data

## 🔐 Security Considerations

### Dashboard Security

1. **API Key Protection:**
   - Never commit API keys to git
   - Use environment variables
   - Rotate keys regularly

2. **Mobile Access:**
   - Use HTTPS tunnels only (ngrok provides this)
   - Enable OAuth if sharing with team
   - Disable tunnel when not needed

3. **Network Security:**
   - Dashboard binds to 0.0.0.0 (all interfaces)
   - Firewall rules may be needed
   - Consider VPN for remote access

### Production Deployment

For production use:

```bash
# 1. Use production API key
export API_KEY="secure-random-key"

# 2. Enable authentication
streamlit run dashboard.py \
  --server.enableCORS false \
  --server.enableXsrfProtection true

# 3. Use HTTPS
# Deploy behind nginx/Apache with SSL

# 4. Limit access
# Use VPN or IP whitelist
```

## 🎓 Tips & Tricks

### Keyboard Shortcuts

- `R` - Refresh data manually
- `C` - Clear cache
- `F` - Toggle fullscreen

### Hidden Features

1. **Debug Mode:**
   Add `?debug=true` to URL for detailed logs

2. **Export Data:**
   Right-click any dataframe to download CSV

3. **Share Views:**
   Copy URL with current filters/settings

### Best Practices

1. **Monitor Token Efficiency:**
   - Should stay above 90%
   - Sudden drops indicate issues

2. **Watch for Handoff Backlog:**
   - Pending handoffs > 5 may indicate stuck agents
   - Use intervention console to resolve

3. **Check Archival Errors:**
   - Daily review of Git sync issues
   - Ensure GITHUB_TOKEN is valid

## 🚀 Advanced Usage

### Custom Integrations

**Slack Notifications:**
```python
# Add to dashboard.py
import requests

def notify_slack(message):
    webhook_url = os.getenv("SLACK_WEBHOOK")
    requests.post(webhook_url, json={"text": message})

# Use in critical sections
if pending_handoffs > 10:
    notify_slack("🚨 High handoff backlog detected!")
```

**Email Alerts:**
```python
# Add email alert for system errors
if api_status == "offline":
    send_email_alert("API is down!")
```

### API Integration Examples

**Python Script:**
```python
import requests

# Get swarm status
response = requests.get(
    "http://localhost:8000/swarm/status",
    headers={"Authorization": "Bearer dev-key"}
)
status = response.json()

# Display in your own UI
for agent in status['agents']:
    print(f"{agent['agent_name']}: {agent['status']}")
```

**JavaScript/React:**
```javascript
// Fetch data for custom React dashboard
fetch('http://localhost:8000/swarm/status', {
  headers: { 'Authorization': 'Bearer dev-key' }
})
.then(res => res.json())
.then(data => {
  // Update React components
  setAgents(data.agents);
});
```

## 📚 Additional Resources

- **API Documentation:** http://localhost:8000/docs
- **Streamlit Docs:** https://docs.streamlit.io
- **Swarm Guide:** See SWARM_ORCHESTRATOR_README.md
- **Dashboard Code:** `dashboard.py` (well-commented)

## 🤝 Support

**Issues:**
- Check logs: `dashboard.log` and `api.log`
- Verify all services are running
- Check browser console for errors

**Feature Requests:**
The dashboard is modular - easy to add new visualizations!

---

**🧠 Memory Palace v2.0**
*Visualize your swarm. Command your agents. Monitor everything.*

Built with 💚 neon green and 🤖 agentic intent.
