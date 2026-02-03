# Sovereign Memory Archival - GitHub Integration Setup

## Overview

The Heartbeat Worker now includes **Sovereign Memory Archival** - an automatic Git integration that backs up your agent's memory and identity files to a private GitHub repository.

This provides:
- ✅ Versioned backup of long-term memories
- ✅ Audit trail of identity evolution
- ✅ Disaster recovery (restore from any commit)
- ✅ Multi-instance synchronization
- ✅ Compliance and governance

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    HEARTBEAT WORKER                             │
│                                                                 │
│  ┌──────────────┐     ┌──────────────────┐                     │
│  │ Reflection   │────▶│   File Updates   │                     │
│  │ Cycle        │     │                  │                     │
│  └──────────────┘     └────────┬─────────┘                     │
│                                │                               │
│                       ┌────────▼─────────┐                     │
│                       │ Sovereign Memory │                     │
│                       │ Archival         │                     │
│                       └────────┬─────────┘                     │
│                                │                               │
│  ┌─────────────────────────────▼─────────────────────────────┐ │
│  │                    Git Operations                          │ │
│  │  1. Check for changes (long_term_memory.md, identity.json)│ │
│  │  2. Stage files                                           │ │
│  │  3. Commit with message: "chore(memory): archival sync     │ │
│  │     - [ISO-TIMESTAMP] | Tokens: [TOKEN-USAGE]"            │ │
│  │  4. Pull latest (conflict resolution)                     │ │
│  │  5. Push to origin                                        │ │
│  └────────────────────────────────────────────────────────────┘ │
│                                │                               │
│                                ▼                               │
│  ┌────────────────────────────────────────────────────────────┐│
│  │              GitHub Private Repository                      ││
│  │  • Versioned history of all memory updates                  ││
│  • Full audit trail of agent evolution                      ││
│  │  • Restorable to any point in time                          ││
│  └────────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────────┘
```

## Configuration

### Required Environment Variables

```bash
# Enable Git sync (default: true)
export GIT_ENABLED=true

# GitHub Personal Access Token (Fine-grained PAT recommended)
export GITHUB_TOKEN="ghp_xxxxxxxxxxxx"

# GitHub repository URL (without https://)
export GITHUB_REPO_URL="github.com/yourusername/agent-memory-archive"

# Optional: Git committer identity
export GIT_USER_NAME="Agent Heartbeat"
export GIT_USER_EMAIL="agent@memory.bridge"
```

### Setting Up GITHUB_TOKEN (Fine-grained PAT)

#### Step 1: Create a Private Repository

1. Go to GitHub.com → Click "+" → "New repository"
2. Name: `agent-memory-archive` (or your preferred name)
3. Visibility: **Private** (recommended for security)
4. Initialize with README: Optional
5. Click "Create repository"

#### Step 2: Generate Fine-grained Personal Access Token

**Recommended over classic PAT for better security:**

1. Go to GitHub Settings → Developer settings → Personal access tokens
2. Click "Fine-grained tokens" → "Generate new token"
3. **Token name**: `Agent Memory Archival`
4. **Expiration**: 90 days (or custom)
5. **Description**: `Automated backup of agent memory and identity files`
6. **Resource owner**: Select your account
7. **Repository access**: Select repositories → Choose your private repo
8. **Permissions**:
   - **Contents**: Read and write
   - **Metadata**: Read (auto-selected)
9. Click "Generate token"
10. **Copy the token immediately** (you won't see it again!)

#### Step 3: Set Environment Variables

**Local Development:**

```bash
# Add to .env file or export directly
export GITHUB_TOKEN="ghp_xxxxxxxxxxxx"
export GITHUB_REPO_URL="github.com/yourusername/agent-memory-archive"
```

**Railway Setup:**

1. Go to your Railway project dashboard
2. Click on your service → "Variables" tab
3. Click "New Variable"
4. Name: `GITHUB_TOKEN`
   - Value: Your fine-grained PAT (paste the token)
   - Check "Encrypt" to hide the value
5. Name: `GITHUB_REPO_URL`
   - Value: `github.com/yourusername/agent-memory-archive`
6. Name: `GIT_ENABLED`
   - Value: `true`
7. Deploy to apply changes

```
Railway Dashboard
├── Your Project
│   ├── api service
│   │   └── Variables
│   │       ├── REDIS_URL = redis://...
│   │       ├── GITHUB_TOKEN = [encrypted]
│   │       └── GITHUB_REPO_URL = github.com/...
│   └── heartbeat service
│       └── Variables (same as above)
```

**Render Setup:**

1. Go to your Render dashboard
2. Select your service → "Environment" tab
3. Click "Add Environment Variable"
4. Key: `GITHUB_TOKEN`
   - Value: Your fine-grained PAT
   - Check "Secret" to encrypt
5. Key: `GITHUB_REPO_URL`
   - Value: `github.com/yourusername/agent-memory-archive`
6. Deploy to apply changes

```
Render Dashboard
└── Your Service
    └── Environment
        ├── REDIS_URL = redis://...
        ├── GITHUB_TOKEN = [secret]
        └── GITHUB_REPO_URL = github.com/...
```

**Docker Compose (Local):**

```yaml
# docker-compose.yml
services:
  heartbeat:
    build: .
    environment:
      - REDIS_URL=redis://redis:6379/0
      - GITHUB_TOKEN=${GITHUB_TOKEN}  # From .env file
      - GITHUB_REPO_URL=${GITHUB_REPO_URL}
      - GIT_ENABLED=true
    env_file:
      - .env  # Load from .env file
```

Create `.env` file:
```bash
# .env (add to .gitignore!)
GITHUB_TOKEN=ghp_xxxxxxxxxxxx
GITHUB_REPO_URL=github.com/yourusername/agent-memory-archive
```

## Commit Message Format

```
chore(memory): archival sync - 2024-02-02T14:30:00Z | Tokens: 2847
```

- **Type**: `chore(memory)` - Standard commit type for maintenance
- **Description**: `archival sync` - Indicates automated archival
- **Timestamp**: ISO 8601 format in UTC
- **Token Usage**: Total tokens consumed in the reflection cycle

## Error Handling & Monitoring

### Archival Error Log

If Git push fails, errors are logged to `archival_errors.log`:

```
[2024-02-02T14:30:00Z] Git push failed: Authentication failed
  Commit message: chore(memory): archival sync - 2024-02-02T14:30:00Z | Tokens: 2847
  Changed files: ['long_term_memory.md', 'identity.json']
--------------------------------------------------------------------------------
```

### Common Issues & Solutions

#### Issue: "Authentication failed"

**Cause**: Invalid or expired GITHUB_TOKEN

**Solution**:
```bash
# 1. Verify token is set
echo $GITHUB_TOKEN

# 2. Check token hasn't expired on GitHub
# Go to Settings → Developer settings → Fine-grained tokens

# 3. Regenerate token if expired
# Update in Railway/Render/dashboard
```

#### Issue: "Repository not found"

**Cause**: Incorrect GITHUB_REPO_URL format

**Solution**:
```bash
# Correct format (without https://)
export GITHUB_REPO_URL="github.com/username/repo"

# Incorrect formats:
# export GITHUB_REPO_URL="https://github.com/username/repo"
# export GITHUB_REPO_URL="github.com/username/repo.git"
```

#### Issue: "Permission denied"

**Cause**: PAT doesn't have write access to repository

**Solution**:
1. Go to GitHub token settings
2. Verify repository is selected in "Repository access"
3. Ensure "Contents: Read and write" permission is granted
4. Regenerate token if needed

#### Issue: "Merge conflicts"

**Cause**: Simultaneous edits from multiple sources

**Solution**: The worker automatically handles this by:
1. Pulling latest changes before push
2. Auto-merging when possible
3. Logging conflicts to `archival_errors.log`

## Testing Git Integration

### Manual Test

```bash
# 1. Set environment variables
export GITHUB_TOKEN="your-token"
export GITHUB_REPO_URL="github.com/username/repo"

# 2. Run heartbeat worker manually
python heartbeat_worker.py

# 3. In another terminal, trigger immediate reflection
python -c "
import asyncio
from heartbeat_worker import HeartbeatWorker

async def test():
    worker = HeartbeatWorker()
    await worker.initialize()
    await worker.run_reflection_cycle()

asyncio.run(test())
"

# 4. Check GitHub repository for new commit
```

### Verify Configuration

```bash
# Check GitPython is installed
python -c "import git; print('GitPython available')"

# Test Git operations manually
python << 'EOF'
from git import Repo
import os

repo = Repo('.')
print(f"Repo path: {repo.working_dir}")
print(f"Remotes: {[r.name for r in repo.remotes]}")
print(f"Branch: {repo.active_branch}")
EOF
```

## Security Best Practices

### 1. Use Fine-grained PAT (not Classic)

✅ **Fine-grained PAT**:
- Limited to specific repositories
- Specific permissions (contents: write only)
- Auditable and revocable
- Shorter expiration (forced rotation)

❌ **Classic PAT**:
- Access to all repositories
- Broad permissions
- Harder to audit
- Can be long-lived (security risk)

### 2. Encrypt/Secret Variables

**Railway**: Check "Encrypt" box
**Render**: Check "Secret" box
**GitHub Actions**: Use `${{ secrets.GITHUB_TOKEN }}`

### 3. Rotate Tokens Regularly

Set expiration to 90 days maximum. Calendar reminder to:
1. Generate new token
2. Update in deployment platform
3. Revoke old token

### 4. Private Repository

Always use **Private** repository for agent memories:
- Contains potentially sensitive data
- User preferences and identity
- Technical architecture details

### 5. Access Control

Limit repository access:
- Minimum necessary collaborators
- Require PR reviews for manual edits
- Enable branch protection on `main`

## Troubleshooting Guide

### Check Git Sync Status

```bash
# View logs
tail -f heartbeat_worker.log | grep -E "(Git|Sovereign|Archival)"

# Check for errors
cat archival_errors.log

# Verify environment variables
python -c "
from heartbeat_worker import Config
print(f'GIT_ENABLED: {Config.GIT_ENABLED}')
print(f'GITHUB_TOKEN set: {bool(Config.GITHUB_TOKEN)}')
print(f'GITHUB_REPO_URL: {Config.GITHUB_REPO_URL}')
"
```

### Enable Debug Logging

```python
# In heartbeat_worker.py, change logging level
logging.basicConfig(
    level=logging.DEBUG,  # Change from INFO to DEBUG
    ...
)
```

### Manual Git Operations

```bash
# Check repository status
git status

# View recent commits
git log --oneline -10

# Check remotes
git remote -v

# Test authentication
git ls-remote origin
```

## CI/CD Integration

### GitHub Actions for Backup Verification

```yaml
# .github/workflows/verify-backup.yml
name: Verify Memory Backup

on:
  schedule:
    - cron: '0 */6 * * *'  # Every 6 hours
  workflow_dispatch:

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout memory archive
        uses: actions/checkout@v3
        with:
          repository: yourusername/agent-memory-archive
          token: ${{ secrets.ARCHIVE_ACCESS_TOKEN }}
      
      - name: Check recent commits
        run: |
          latest_commit=$(git log -1 --format=%ci)
          echo "Latest commit: $latest_commit"
          
          # Check if commit is within last 24 hours
          # If not, alert that archival may be failing
```

## Disaster Recovery

### Restore From Git

```bash
# Clone the archive repository
git clone https://github.com/yourusername/agent-memory-archive.git

# Restore specific files
cp agent-memory-archive/identity.json ./
cp agent-memory-archive/long_term_memory.md ./

# Restore to specific point in time
git log --oneline  # Find commit hash
git checkout abc123 -- identity.json long_term_memory.md
```

### Migrate to New Repository

```bash
# 1. Create new repository on GitHub
# 2. Update remote URL in deployment
export GITHUB_REPO_URL="github.com/newuser/new-repo"

# 3. Push existing archive
python -c "
from git import Repo
repo = Repo('.')
repo.remotes.origin.set_url('https://token@github.com/newuser/new-repo')
repo.remotes.origin.push()
"
```

## Summary

✅ **Setup Complete** when:
1. Private repository created on GitHub
2. Fine-grained PAT generated with write access
3. Environment variables configured in deployment platform
4. First commit appears in repository after reflection cycle
5. No errors in `archival_errors.log`

🔒 **Security Checklist**:
- [ ] Token is fine-grained (not classic)
- [ ] Repository is private
- [ ] Token has minimal permissions (contents: write only)
- [ ] Variable is encrypted/secret in deployment platform
- [ ] Token has expiration date set

**Your agent memories are now backed up with full version control!** 🛡️📦
