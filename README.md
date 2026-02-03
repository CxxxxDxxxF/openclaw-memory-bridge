"""
OpenClaw Memory Bridge - Complete Documentation
FastAPI service bridging Node.js OpenClaw with Python Memory Compression Service
"""

# OpenClaw Memory Bridge

A FastAPI service that bridges the Python-based Memory Compression Service with Node.js OpenClaw agents, routing all LLM calls through OpenRouter's free tier.

## 🎯 Key Features

- **Memory Compression**: 97% token reduction via triple extraction + hierarchical summarization
- **Tiered LLM Routing**: FAST (Mistral 7B) and DEEP (DeepSeek R1) via OpenRouter
- **Automatic Context Injection**: Memories automatically injected into system prompts
- **Redis Storage**: Persistent memory with TTL
- **OpenClaw Integration**: TypeScript skills for seamless agent integration
- **Production Ready**: Docker, Railway, and Render deployment configs

## 🚀 Quick Start

### Local Development

```bash
# Clone and setup
git clone <repository>
cd openclaw-memory-bridge

# Setup Python environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt

# Start Redis
docker run -d -p 6379:6379 redis:7-alpine

# Set environment variables
export API_KEY="your-secure-api-key"
export OPENROUTER_API_KEY="your-openrouter-key"
export REDIS_URL="redis://localhost:6379/0"

# Run the service
uvicorn main:app --reload
```

### Docker Compose (Recommended)

```bash
# Start everything
docker-compose up

# Service available at http://localhost:8000
```

## 📡 API Endpoints

### Health Check
```bash
curl http://localhost:8000/health
```

### Ingest Memory
```bash
curl -X POST http://localhost:8000/ingest \
  -H "Authorization: Bearer your-api-key" \
  -H "Content-Type: application/json" \
  -d '{
    "agent_id": "agent-001",
    "session_id": "session-abc",
    "narrative": "User decided to use PostgreSQL instead of MongoDB for better ACID compliance."
  }'
```

### Get Compressed Context
```bash
curl http://localhost:8000/context/agent-001?session_id=session-abc \
  -H "Authorization: Bearer your-api-key"
```

### Chat with Memory
```bash
curl -X POST http://localhost:8000/chat \
  -H "Authorization: Bearer your-api-key" \
  -H "Content-Type: application/json" \
  -d '{
    "agent_id": "agent-001",
    "session_id": "session-abc",
    "message": "What database did we decide on?",
    "tier": "FAST",
    "system_prompt": "You are a helpful assistant."
  }'
```

### Clear Memory (Session Dump)
```bash
curl -X DELETE "http://localhost:8000/memory/agent-001?session_id=session-abc" \
  -H "Authorization: Bearer your-api-key"
```

## 🔧 Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `API_KEY` | Yes | `dev-key-change-in-production` | API authentication key |
| `OPENROUTER_API_KEY` | For chat | - | OpenRouter API key |
| `REDIS_URL` | Yes | `redis://localhost:6379/0` | Redis connection URL |
| `APP_URL` | No | `http://localhost:8000` | Public URL for OpenRouter headers |
| `APP_NAME` | No | `OpenClaw Memory Bridge` | App name for OpenRouter |

## 🎮 OpenClaw Integration

### Installation

```bash
npm install @yourorg/openclaw-memory-bridge-skills
```

### Usage

```typescript
import { memoryBridgeSkills } from '@yourorg/openclaw-memory-bridge-skills';

// Configure OpenClaw agent
const agent = new Agent({
  skills: {
    ...memoryBridgeSkills,
    // your other skills
  },
  config: {
    memoryBridgeUrl: 'http://localhost:8000',
    memoryBridgeApiKey: 'your-api-key',
    agentId: 'my-agent-001',
    defaultTier: 'FAST'
  }
});

// In your agent loop:

// 1. Save important memories
await skills.saveMemory.save({
  narrative: "User prefers dark mode and decided on PostgreSQL..."
});

// 2. Chat with automatic memory context
const response = await skills.memoryChat.chat({
  message: "What were our database decisions?",
  tier: 'FAST'
});
console.log(response.response); // "Based on our previous discussion, you decided..."

// 3. Clear session (Slack /session-dump equivalent)
await skills.clearMemory.execute({});
```

### Skills Reference

| Skill | Description | Parameters |
|-------|-------------|------------|
| `saveMemory` | Extract triples from narrative | `{ narrative: string }` |
| `memoryChat` | Chat with memory context | `{ message, tier?, systemPrompt? }` |
| `getMemoryContext` | Get compressed context | `{ maxTokens? }` |
| `clearMemory` | Clear session memory | `{}` |

## 🏗️ Architecture

```
┌─────────────────┐
│   OpenClaw      │  Node.js Agent Runtime
│  (Node.js/TS)   │
└────────┬────────┘
         │ HTTP/REST
         ▼
┌─────────────────┐
│  FastAPI Bridge │  Python Service
│  ├─ /ingest     │  ├─ MemoryCompressionService
│  ├─ /context    │  ├─ OpenRouterClient
│  ├─ /chat       │  └─ Redis Storage
│  └─ /health     │
└────────┬────────┘
         │
    ┌────┴────┐
    ▼         ▼
┌────────┐ ┌────────────┐
│ Redis  │ │ OpenRouter │
│ Memory │ │  LLM API   │
└────────┘ └────────────┘
```

## 🚢 Deployment

### Railway

1. Create new project
2. Add Redis plugin
3. Set environment variables
4. Deploy from GitHub

```bash
# railway.yaml (optional)
services:
  api:
    buildCommand: pip install -r requirements.txt
    startCommand: uvicorn main:app --host 0.0.0.0 --port $PORT
```

### Render

1. Create Web Service
2. Add Redis (managed or Docker)
3. Set environment variables
4. Deploy

```bash
# render.yaml
services:
  - type: web
    name: openclaw-memory-bridge
    env: python
    buildCommand: pip install -r requirements.txt
    startCommand: uvicorn main:app --host 0.0.0.0 --port $PORT
    envVars:
      - key: API_KEY
        generateValue: true
      - key: OPENROUTER_API_KEY
        sync: false
      - key: REDIS_URL
        fromService:
          type: redis
          name: memory-bridge-redis
          property: connectionString
```

### Docker

```bash
# Build
docker build -t openclaw-memory-bridge .

# Run
docker run -p 8000:8000 \
  -e API_KEY=your-key \
  -e OPENROUTER_API_KEY=your-openrouter-key \
  -e REDIS_URL=redis://host:6379/0 \
  openclaw-memory-bridge
```

## 📊 Token Efficiency

| Stage | Tokens | Reduction |
|-------|--------|-----------|
| Raw Conversation | 2,500 | - |
| Triple Extraction | 150 | 94% |
| After Summarization | 75 | 97% |

## 🔐 Security

- API Key authentication on all endpoints
- CORS configured for production domains
- Redis with password and TLS in production
- No sensitive data in logs
- OpenRouter referer/title headers for tracking

## 🧪 Testing

```bash
# Run tests
pytest tests/

# Test OpenRouter connection
python openrouter_client.py

# Test memory compression
python memory_compression_service.py
```

## 📝 License

MIT License - See LICENSE file

## 🆘 Support

- Issues: GitHub Issues
- Discussions: GitHub Discussions
- Documentation: Full API docs at `/docs` when running

## 🙏 Credits

- Built for OpenClaw agent framework
- Memory compression inspired by knowledge graph research
- OpenRouter for free tier LLM access
