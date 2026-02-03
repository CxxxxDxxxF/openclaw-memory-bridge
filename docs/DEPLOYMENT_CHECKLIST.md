# Production Deployment Checklist

## Pre-Deployment Verification

### Environment Setup
- [ ] Copy `.env.example` to `.env` and fill in all required values
- [ ] Verify `OPENROUTER_API_KEY` is valid and has credits
- [ ] Set strong `API_KEY` for production (minimum 32 characters)
- [ ] Configure `REDIS_URL` for production Redis instance
- [ ] Set up GitHub token if using archival features (`GITHUB_TOKEN`)

### Dependencies
- [ ] Run `pip install -r requirements.txt` in clean environment
- [ ] Verify all imports work: `python -c "import main; print('OK')"`
- [ ] Install pytest for testing: `pip install pytest pytest-asyncio`

### Testing
- [ ] Run integration tests: `pytest test_integration.py -v`
- [ ] Run stress test: `python stress_test.py`
- [ ] Verify health endpoint: `curl http://localhost:8000/health`

## Docker Deployment

### Build & Run
```bash
# Build and start all services
docker-compose up -d

# Verify services are running
docker-compose ps

# Check logs
docker-compose logs -f api
docker-compose logs -f heartbeat
```

### Health Checks
- [ ] API responds: `curl http://localhost:8000/health`
- [ ] Redis accessible: `docker-compose exec redis redis-cli ping`
- [ ] Dashboard loads: Open http://localhost:8501

## Production Considerations

### Security
- [ ] Change default `API_KEY` to cryptographically secure random string
- [ ] Enable HTTPS/TLS for all endpoints
- [ ] Set up firewall rules (ports 8000, 8501, 6379)
- [ ] Review sandbox permissions in `tools_config.json`
- [ ] Disable `DEBUG` mode

### Performance
- [ ] Monitor Redis memory usage (configured for 256MB)
- [ ] Set up log rotation for `heartbeat_worker.log`
- [ ] Configure appropriate `REFLECTION_HOUR` for low-traffic period

### Monitoring
- [ ] Set up health check monitoring on `/health` endpoint
- [ ] Monitor Redis connection pool exhaustion
- [ ] Track OpenRouter API usage and costs
- [ ] Set up alerts for heartbeat worker failures

### Backup & Recovery
- [ ] Configure Redis persistence (`appendonly yes`)
- [ ] Set up automated backups of `long_term_memory.md`
- [ ] Test restore procedure from GitHub archival

## Post-Deployment

### Verification Steps
1. Register test agent via API
2. Ingest sample memories
3. Verify compaction works (ingest >50 items)
4. Test chat endpoint with context retrieval
5. Verify swarm orchestration assigns tasks
6. Test sandbox code execution with permissions
7. Confirm dashboard displays all data correctly

### Maintenance
- [ ] Schedule weekly review of `long_term_memory.md`
- [ ] Monitor token usage patterns
- [ ] Update agent capabilities as system evolves
- [ ] Review and approve/reject sandbox permissions regularly

## Rollback Plan

If issues occur:
```bash
# Stop services
docker-compose down

# Restore from backup
cp backup/long_term_memory.md .
cp backup/identity.json .

# Restart with previous version
docker-compose up -d
```

## Support Contacts

- OpenRouter API Issues: https://openrouter.ai/docs
- Redis Documentation: https://redis.io/docs
- Dashboard Issues: Check Streamlit logs
- System Issues: Review `heartbeat_worker.log`
