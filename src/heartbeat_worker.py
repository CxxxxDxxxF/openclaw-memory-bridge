"""
Heartbeat Worker: Deep Reflection & Archival System
Background worker that evolves short-term memory into long-term agent identity.

Responsibilities:
1. Daily reflection cycle (every 24 hours)
2. Consolidate DailySummaries → WeeklySummaries (via DeepSeek-R1)
3. Archive old WeeklySummaries to long_term_memory.md
4. Update identity.json when core preferences evolve
5. Track token usage via OpenRouterClient
"""

import asyncio
import json
import os
import logging
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Any, Optional, Set
from dataclasses import dataclass, asdict
from pathlib import Path
import redis.asyncio as redis
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

# Git integration for Sovereign Memory Archival
try:
    import git
    from git import Repo, GitCommandError

    GIT_AVAILABLE = True
except ImportError:
    GIT_AVAILABLE = False
    # Note: Will log warning after logger is configured

from openrouter_client import OpenRouterClient, Tier, ChatRequest
from memory_compression_service import (
    MemoryCompressionService,
    TimeSummary,
    CompactionThresholds,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.FileHandler("heartbeat_worker.log"), logging.StreamHandler()],
)
logger = logging.getLogger(__name__)


class Config:
    """Worker configuration."""

    # Redis
    REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

    # OpenRouter
    OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
    APP_URL = os.getenv("APP_URL", "http://localhost:8000")
    APP_NAME = os.getenv("APP_NAME", "OpenClaw Memory Bridge")

    # Files
    LONG_TERM_MEMORY_FILE = Path("long_term_memory.md")
    IDENTITY_FILE = Path("identity.json")
    SOUL_FILE = Path("soul.json")

    # Git / GitHub Configuration (Sovereign Memory Archival)
    GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
    GITHUB_REPO_URL = os.getenv("GITHUB_REPO_URL", "")  # e.g., github.com/user/repo
    GIT_ENABLED = os.getenv("GIT_ENABLED", "true").lower() == "true"
    GIT_USER_NAME = os.getenv("GIT_USER_NAME", "Agent Heartbeat")
    GIT_USER_EMAIL = os.getenv("GIT_USER_EMAIL", "agent@memory.bridge")

    # Archival error logging
    ARCHIVAL_ERROR_LOG = Path("archival_errors.log")

    # Scheduling
    REFLECTION_HOUR = int(os.getenv("REFLECTION_HOUR", "2"))  # 2 AM
    REFLECTION_MINUTE = int(os.getenv("REFLECTION_MINUTE", "0"))

    # Thresholds
    DAILY_SUMMARY_AGE_HOURS = 24
    WEEKLY_SUMMARY_AGE_DAYS = 7

    # Agent pattern (scans all agents)
    AGENT_KEY_PATTERN = "memory:*"


@dataclass
class ReflectionResult:
    """Result of a reflection cycle."""

    timestamp: datetime
    agent_id: str
    session_id: str
    daily_summaries_processed: int
    weekly_summaries_created: int
    weekly_summaries_archived: int
    identity_updates: List[str]
    tokens_used: int
    lessons_learned: List[str]


@dataclass
class IdentityProfile:
    """Agent identity structure."""

    agent_id: str
    created_at: str
    last_updated: str
    version: str

    # Core preferences (monitored for changes)
    core_preferences: Dict[str, Any]

    # Technical stack
    tech_stack: Dict[str, str]

    # Communication style
    communication_style: Dict[str, Any]

    # Knowledge graph of entities
    known_entities: Dict[str, List[str]]

    # Evolution history
    change_log: List[Dict[str, Any]]


class HeartbeatWorker:
    """
    Background worker for deep reflection and memory archival.

    Implements a 3-tier memory hierarchy:
    - Short-term: Raw triples + Daily summaries (Redis)
    - Medium-term: Weekly summaries (Redis, 7 days)
    - Long-term: Archived summaries (long_term_memory.md)
    """

    def __init__(self):
        self.redis: Optional[redis.Redis] = None
        self.openrouter: Optional[OpenRouterClient] = None
        self.scheduler: Optional[AsyncIOScheduler] = None
        self.memory_service: Optional[MemoryCompressionService] = None

    async def initialize(self):
        """Initialize connections and services."""
        logger.info("🚀 Initializing Heartbeat Worker...")

        # Connect to Redis
        self.redis = redis.from_url(Config.REDIS_URL)
        await self.redis.ping()
        logger.info("✅ Redis connected")

        # Initialize OpenRouter client
        if Config.OPENROUTER_API_KEY:
            self.openrouter = OpenRouterClient(
                api_key=Config.OPENROUTER_API_KEY,
                http_referer=Config.APP_URL,
                x_title=f"{Config.APP_NAME} - Heartbeat Worker",
            )
            logger.info("✅ OpenRouter client initialized")
        else:
            raise ValueError("OPENROUTER_API_KEY required for Deep Reflection")

        # Initialize memory service
        from memory_compression_service import RedisStorage, MockLLMClient

        storage = RedisStorage(self.redis)
        mock_llm = MockLLMClient()
        thresholds = CompactionThresholds(
            raw_triple_max=100,
            daily_summary_max=7,
            importance_threshold=4.0,
            token_budget=2000,
        )
        self.memory_service = MemoryCompressionService(mock_llm, storage, thresholds)

        # Initialize scheduler
        self.scheduler = AsyncIOScheduler()
        logger.info("✅ Heartbeat Worker initialized")

        # Log Git availability
        if GIT_AVAILABLE:
            if Config.GIT_ENABLED and Config.GITHUB_TOKEN and Config.GITHUB_REPO_URL:
                logger.info("🔗 Sovereign Memory Archival enabled (Git sync active)")
            else:
                logger.info(
                    "ℹ️  Git available but Sovereign Memory Archival not configured (set GITHUB_TOKEN and GITHUB_REPO_URL)"
                )
        else:
            logger.warning(
                "⚠️  GitPython not installed. Sovereign Memory Archival disabled."
            )

    async def start(self):
        """Start the heartbeat worker."""
        await self.initialize()

        # Schedule reflection cycle (daily at configured time)
        self.scheduler.add_job(
            self.run_reflection_cycle,
            trigger=CronTrigger(
                hour=Config.REFLECTION_HOUR, minute=Config.REFLECTION_MINUTE
            ),
            id="reflection_cycle",
            name="Daily Reflection & Archival",
            replace_existing=True,
        )

        # Also run immediately on startup (optional)
        # await self.run_reflection_cycle()

        self.scheduler.start()
        logger.info(
            f"⏰ Scheduled daily reflection at "
            f"{Config.REFLECTION_HOUR:02d}:{Config.REFLECTION_MINUTE:02d}"
        )

        # Keep running
        try:
            while True:
                await asyncio.sleep(3600)  # Sleep for an hour
                logger.info("💓 Heartbeat tick...")
        except KeyboardInterrupt:
            logger.info("🛑 Shutting down...")
            self.scheduler.shutdown()
            await self.redis.close()

    async def run_reflection_cycle(self):
        """
        Main reflection cycle - runs every 24 hours.

        Steps:
        1. Scan all agent sessions in Redis
        2. For each session, consolidate old DailySummaries → WeeklySummary
        3. Archive old WeeklySummaries to long_term_memory.md
        4. Update identity.json if core preferences evolved
        5. Log results
        """
        logger.info("=" * 80)
        logger.info("🧠 STARTING DEEP REFLECTION CYCLE")
        logger.info("=" * 80)

        start_time = datetime.now(timezone.utc)
        total_tokens = 0
        all_results: List[ReflectionResult] = []

        try:
            # Scan all agent sessions
            sessions = await self._scan_all_sessions()
            logger.info(f"📊 Found {len(sessions)} active sessions to process")

            for agent_id, session_id in sessions:
                try:
                    result = await self._process_session(agent_id, session_id)
                    all_results.append(result)
                    total_tokens += result.tokens_used

                    logger.info(
                        f"✅ Processed {agent_id}:{session_id} - "
                        f"{result.weekly_summaries_created} weekly summaries, "
                        f"{result.weekly_summaries_archived} archived"
                    )

                except Exception as e:
                    logger.error(f"❌ Failed to process {agent_id}:{session_id}: {e}")
                    continue

            # Generate cycle report
            await self._generate_cycle_report(all_results, total_tokens, start_time)

            # Sovereign Memory Archival: Sync to GitHub
            self.sync_to_github(total_tokens)

        except Exception as e:
            logger.error(f"❌ Reflection cycle failed: {e}")
            import traceback

            logger.error(traceback.format_exc())

    async def _scan_all_sessions(self) -> List[tuple]:
        """Scan Redis for all agent sessions."""
        sessions = []
        cursor = 0

        while True:
            cursor, keys = await self.redis.scan(
                cursor=cursor, match=Config.AGENT_KEY_PATTERN, count=100
            )

            for key in keys:
                # Parse key: "memory:{agent_id}:{session_id}"
                key_str = key.decode() if isinstance(key, bytes) else key
                parts = key_str.split(":")
                if len(parts) >= 3:
                    agent_id = parts[1]
                    session_id = parts[2]
                    sessions.append((agent_id, session_id))

            if cursor == 0:
                break

        return list(set(sessions))  # Remove duplicates

    async def _process_session(
        self, agent_id: str, session_id: str
    ) -> ReflectionResult:
        """Process a single agent session."""
        logger.info(f"🔍 Processing session: {agent_id}:{session_id}")

        # Load current memory state
        state = await self.memory_service.storage.get_memory_state(agent_id, session_id)
        if not state:
            return ReflectionResult(
                timestamp=datetime.now(timezone.utc),
                agent_id=agent_id,
                session_id=session_id,
                daily_summaries_processed=0,
                weekly_summaries_created=0,
                weekly_summaries_archived=0,
                identity_updates=[],
                tokens_used=0,
                lessons_learned=[],
            )

        tokens_used = 0
        identity_updates: List[str] = []
        lessons_learned: List[str] = []

        # Step 1: Consolidate DailySummaries into WeeklySummary
        (
            daily_processed,
            weekly_created,
            consolidation_tokens,
        ) = await self._consolidate_dailies(agent_id, session_id, state)
        tokens_used += consolidation_tokens

        # Step 2: Archive old WeeklySummaries
        archived_count, archival_lessons = await self._archive_old_weeklies(
            agent_id, session_id, state
        )
        lessons_learned.extend(archival_lessons)

        # Step 3: Update identity if needed
        if weekly_created > 0:
            updates = await self._update_identity(agent_id, state)
            identity_updates.extend(updates)

        return ReflectionResult(
            timestamp=datetime.now(timezone.utc),
            agent_id=agent_id,
            session_id=session_id,
            daily_summaries_processed=daily_processed,
            weekly_summaries_created=weekly_created,
            weekly_summaries_archived=archived_count,
            identity_updates=identity_updates,
            tokens_used=tokens_used,
            lessons_learned=lessons_learned,
        )

    async def _consolidate_dailies(
        self, agent_id: str, session_id: str, state
    ) -> tuple:
        """
        Consolidate 7+ DailySummaries into a WeeklySummary using DeepSeek-R1.

        Returns: (daily_processed, weekly_created, tokens_used)
        """
        now = datetime.now(timezone.utc)
        cutoff = now - timedelta(hours=Config.DAILY_SUMMARY_AGE_HOURS)

        # Find old daily summaries
        old_dailies = [d for d in state.daily_summaries if d.end_date < cutoff]

        if len(old_dailies) < 3:
            logger.info(
                f"  ⏭️  Only {len(old_dailies)} old dailies, skipping consolidation"
            )
            return 0, 0, 0

        logger.info(f"  📝 Consolidating {len(old_dailies)} daily summaries...")

        # Prepare consolidation prompt
        daily_texts = []
        for i, daily in enumerate(old_dailies, 1):
            daily_texts.append(
                f"Day {i} ({daily.start_date.strftime('%Y-%m-%d')}):\n"
                f"Summary: {daily.summary_text}\n"
                f"Key Facts: {', '.join(daily.key_facts[:5])}"
            )

        all_facts = []
        for daily in old_dailies:
            all_facts.extend(daily.key_facts)

        # Extract lessons learned (failed tasks, corrections)
        lessons = self._extract_lessons(all_facts)

        # Call DeepSeek-R1 for deep reflection
        prompt = f"""You are an AI assistant performing "Deep Reflection" on a week's worth of agent conversations.

Your task: Synthesize {len(old_dailies)} daily summaries into ONE cohesive weekly summary.

DAILY SUMMARIES:
{"\n\n".join(daily_texts)}

KEY ENTITIES DISCOVERED:
{", ".join(list(set(all_facts))[:20])}

Create a comprehensive weekly summary that includes:
1. OVERVIEW: The major themes and developments this week
2. PERSISTENT PREFERENCES: Any user preferences that were established or reinforced
3. ARCHITECTURAL EVOLUTION: Changes in technical decisions or system architecture
4. LESSONS LEARNED: Insights from failed attempts, contradictions, or corrections
5. KNOWLEDGE GRAPH: Key entities (people, projects, technologies) and their relationships

Format your response as JSON:
{{
    "overview": "2-3 sentence summary of the week",
    "persistent_preferences": {{"preference_name": "value"}},
    "architectural_evolution": ["change 1", "change 2"],
    "lessons_learned": ["lesson 1", "lesson 2"],
    "knowledge_graph": {{
        "people": ["name (role)"],
        "projects": ["project name"],
        "technologies": ["tech name"],
        "concepts": ["key concepts"]
    }}
}}

Focus on extracting long-term insights that should persist in the agent's identity."""

        chat_request = ChatRequest(
            message=prompt,
            tier=Tier.DEEP,  # Use DeepSeek-R1 for deep reflection
            system_prompt="You are a reflection engine. Synthesize information into lasting insights.",
            max_tokens=2048,
            temperature=0.3,  # Lower temp for consistent extraction
        )

        try:
            response = await self.openrouter.chat(chat_request)
            tokens_used = response.tokens_used

            # Parse the structured response
            weekly_data = self._parse_weekly_reflection(response.content)

            # Create WeeklySummary object
            weekly_summary = TimeSummary(
                period="weekly",
                start_date=old_dailies[0].start_date,
                end_date=old_dailies[-1].end_date,
                summary_text=weekly_data.get("overview", "Weekly summary generated"),
                key_facts=weekly_data.get("lessons_learned", []),
                token_count=response.tokens_used,
            )

            # Add to state
            state.weekly_summaries.append(weekly_summary)

            # Remove processed dailies
            processed_ids = {id(d) for d in old_dailies}
            state.daily_summaries = [
                d for d in state.daily_summaries if id(d) not in processed_ids
            ]

            # Save updated state
            await self.memory_service.storage.save_memory_state(state)

            logger.info(
                f"  ✅ Created weekly summary: {weekly_summary.summary_text[:80]}..."
            )

            return len(old_dailies), 1, tokens_used

        except Exception as e:
            logger.error(f"  ❌ Consolidation failed: {e}")
            return 0, 0, 0

    def _extract_lessons(self, facts: List[str]) -> List[str]:
        """Extract lessons learned from facts."""
        lesson_keywords = [
            "failed",
            "error",
            "mistake",
            "issue",
            "problem",
            "learned",
            "realized",
            "discovered",
            "correction",
            "switched",
            "changed",
            "reverted",
            "decided against",
        ]

        lessons = []
        for fact in facts:
            fact_lower = fact.lower()
            if any(keyword in fact_lower for keyword in lesson_keywords):
                lessons.append(fact)

        return lessons[:5]  # Top 5 lessons

    def _parse_weekly_reflection(self, content: str) -> Dict[str, Any]:
        """Parse structured reflection from LLM response."""
        try:
            # Try to extract JSON from response
            import json
            import re

            # Find JSON block
            json_match = re.search(r"\{.*\}", content, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
        except:
            pass

        # Fallback: Return structured text
        return {
            "overview": content[:200] if len(content) > 200 else content,
            "persistent_preferences": {},
            "architectural_evolution": [],
            "lessons_learned": [],
            "knowledge_graph": {},
        }

    async def _archive_old_weeklies(
        self, agent_id: str, session_id: str, state
    ) -> tuple:
        """
        Archive WeeklySummaries older than 7 days to long_term_memory.md.

        Returns: (archived_count, lessons_learned)
        """
        now = datetime.now(timezone.utc)
        cutoff = now - timedelta(days=Config.WEEKLY_SUMMARY_AGE_DAYS)

        # Find old weekly summaries
        old_weeklies = [w for w in state.weekly_summaries if w.end_date < cutoff]

        if not old_weeklies:
            return 0, []

        logger.info(f"  📦 Archiving {len(old_weeklies)} weekly summaries...")

        archived = 0
        all_lessons = []

        for weekly in old_weeklies:
            try:
                # Format as markdown entry
                markdown_entry = self._format_weekly_markdown(
                    agent_id, session_id, weekly
                )

                # Append to long_term_memory.md
                with open(Config.LONG_TERM_MEMORY_FILE, "a", encoding="utf-8") as f:
                    f.write(markdown_entry)

                archived += 1
                all_lessons.extend(weekly.key_facts)

            except Exception as e:
                logger.error(f"  ❌ Failed to archive weekly summary: {e}")
                continue

        # Remove archived weeklies from state
        if archived > 0:
            archived_ids = {id(w) for w in old_weeklies[:archived]}
            state.weekly_summaries = [
                w for w in state.weekly_summaries if id(w) not in archived_ids
            ]

            # Save updated state
            await self.memory_service.storage.save_memory_state(state)

        logger.info(
            f"  ✅ Archived {archived} weekly summaries to {Config.LONG_TERM_MEMORY_FILE}"
        )

        return archived, all_lessons

    def _format_weekly_markdown(
        self, agent_id: str, session_id: str, weekly: TimeSummary
    ) -> str:
        """Format a weekly summary as markdown."""
        date_range = f"{weekly.start_date.strftime('%Y-%m-%d')} to {weekly.end_date.strftime('%Y-%m-%d')}"

        entry = f"""
## Weekly Reflection: {date_range}

**Agent:** {agent_id}  
**Session:** {session_id}  
**Archived:** {datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")}

### Summary
{weekly.summary_text}

### Key Learnings
"""

        for fact in weekly.key_facts[:10]:  # Top 10 facts
            entry += f"- {fact}\n"

        # Knowledge Graph section
        entry += """
### Knowledge Graph
```
Entities:
"""

        # Extract entities from summary and facts
        entities = self._extract_entities(weekly.summary_text, weekly.key_facts)
        for category, items in entities.items():
            if items:
                entry += f"\n{category.capitalize()}:\n"
                for item in items[:5]:  # Top 5 per category
                    entry += f"  - {item}\n"

        entry += """```

---

"""

        return entry

    def _extract_entities(self, summary: str, facts: List[str]) -> Dict[str, List[str]]:
        """Extract entities from text for knowledge graph."""
        all_text = summary + " " + " ".join(facts)

        # Simple entity extraction patterns
        entities = {"people": [], "technologies": [], "projects": [], "concepts": []}

        # Technology patterns
        tech_patterns = [
            r"\b(PostgreSQL|MongoDB|MySQL|Redis|React|Vue|Angular|Svelte|Kubernetes|Docker|AWS|GCP|Azure)\b",
            r"\b(Python|JavaScript|TypeScript|Go|Rust|Java|C\+\+)\b",
        ]

        import re

        for pattern in tech_patterns:
            matches = re.findall(pattern, all_text, re.IGNORECASE)
            entities["technologies"].extend(matches)

        # Name patterns (simplified)
        name_pattern = r"\b([A-Z][a-z]+\s+(?:Chen|Johnson|Ross|Smith|Williams|Brown))\b"
        matches = re.findall(name_pattern, all_text)
        entities["people"] = list(set(matches))

        return entities

    async def _update_identity(self, agent_id: str, state) -> List[str]:
        """
        Update identity.json based on new weekly insights.

        Monitors for changes in:
        - Core preferences (frontend framework, database, deployment)
        - Communication style
        - Known entities

        Returns: List of changes made
        """
        changes = []

        # Load or create identity
        identity = await self._load_identity(agent_id)

        # Extract latest preferences from weekly summaries
        latest_prefs = self._extract_preferences_from_summaries(state.weekly_summaries)

        # Compare and update
        for pref_key, new_value in latest_prefs.items():
            old_value = identity.core_preferences.get(pref_key)

            if old_value and old_value != new_value:
                # Significant change detected!
                changes.append(f"{pref_key}: '{old_value}' → '{new_value}'")

                # Log the change
                identity.change_log.append(
                    {
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "field": pref_key,
                        "old_value": old_value,
                        "new_value": new_value,
                        "source": "weekly_reflection",
                    }
                )

                logger.info(
                    f"  🔄 Identity updated: {pref_key} changed from "
                    f"'{old_value}' to '{new_value}'"
                )

            # Update the value
            identity.core_preferences[pref_key] = new_value

        # Update tech stack from latest weekly
        if state.weekly_summaries:
            latest_weekly = state.weekly_summaries[-1]
            tech_updates = self._extract_tech_stack(latest_weekly.summary_text)
            identity.tech_stack.update(tech_updates)

        # Update metadata
        identity.last_updated = datetime.now(timezone.utc).isoformat()

        # Save identity
        await self._save_identity(identity)

        return changes

    async def _load_identity(self, agent_id: str) -> IdentityProfile:
        """Load identity from file or create new."""
        identity_path = Config.IDENTITY_FILE

        if identity_path.exists():
            try:
                with open(identity_path, "r", encoding="utf-8") as f:
                    data = json.load(f)

                # Handle both single identity and multiple identities
                if isinstance(data, dict) and "agents" in data:
                    agents = data["agents"]
                    agent_data = next(
                        (a for a in agents if a["agent_id"] == agent_id), None
                    )
                    if agent_data:
                        return IdentityProfile(**agent_data)
                elif isinstance(data, dict) and data.get("agent_id") == agent_id:
                    return IdentityProfile(**data)

            except Exception as e:
                logger.warning(f"Failed to load identity: {e}, creating new")

        # Create new identity
        now = datetime.now(timezone.utc).isoformat()
        return IdentityProfile(
            agent_id=agent_id,
            created_at=now,
            last_updated=now,
            version="1.0.0",
            core_preferences={},
            tech_stack={},
            communication_style={},
            known_entities={},
            change_log=[],
        )

    async def _save_identity(self, identity: IdentityProfile):
        """Save identity to file."""
        identity_path = Config.IDENTITY_FILE

        # Load existing or create new structure
        data = {"agents": []}
        if identity_path.exists():
            try:
                with open(identity_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if not isinstance(data, dict):
                        data = {"agents": []}
                    if "agents" not in data:
                        data = {
                            "agents": [data] if not isinstance(data, list) else data
                        }
            except:
                data = {"agents": []}

        # Update or append
        agents = data.get("agents", [])
        existing_idx = next(
            (i for i, a in enumerate(agents) if a.get("agent_id") == identity.agent_id),
            None,
        )

        if existing_idx is not None:
            agents[existing_idx] = asdict(identity)
        else:
            agents.append(asdict(identity))

        data["agents"] = agents

        # Save
        with open(identity_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

        logger.info(f"  💾 Identity saved to {identity_path}")

    def _extract_preferences_from_summaries(
        self, weeklies: List[TimeSummary]
    ) -> Dict[str, str]:
        """Extract core preferences from weekly summaries."""
        prefs = {}

        # Look for preference patterns in summaries
        for weekly in reversed(weeklies):  # Start with most recent
            summary_lower = weekly.summary_text.lower()

            # Database preference
            if "postgresql" in summary_lower:
                prefs["database"] = "PostgreSQL"
            elif "mongodb" in summary_lower or "mongo" in summary_lower:
                prefs["database"] = "MongoDB"
            elif "mysql" in summary_lower:
                prefs["database"] = "MySQL"

            # Frontend preference
            if "react" in summary_lower:
                prefs["frontend_framework"] = "React"
            elif "vue" in summary_lower:
                prefs["frontend_framework"] = "Vue.js"
            elif "svelte" in summary_lower:
                prefs["frontend_framework"] = "Svelte"

            # Deployment preference
            if "kubernetes" in summary_lower or "k8s" in summary_lower:
                prefs["deployment"] = "Kubernetes"
            elif "docker" in summary_lower:
                prefs["deployment"] = "Docker"

        return prefs

    def _extract_tech_stack(self, summary: str) -> Dict[str, str]:
        """Extract tech stack from summary text."""
        stack = {}
        summary_lower = summary.lower()

        # Simple extraction patterns
        tech_patterns = {
            "database": ["postgresql", "mongodb", "mysql", "redis"],
            "frontend": ["react", "vue", "angular", "svelte"],
            "backend": ["python", "node.js", "go", "rust", "java"],
            "deployment": ["kubernetes", "docker", "aws", "gcp", "azure"],
        }

        for category, technologies in tech_patterns.items():
            for tech in technologies:
                if tech in summary_lower:
                    stack[category] = tech.title() if tech != "aws" else "AWS"
                    break

        return stack

    async def _generate_cycle_report(
        self, results: List[ReflectionResult], total_tokens: int, start_time: datetime
    ):
        """Generate end-of-cycle report."""
        duration = (datetime.now(timezone.utc) - start_time).total_seconds()

        total_dailies = sum(r.daily_summaries_processed for r in results)
        total_weeklies_created = sum(r.weekly_summaries_created for r in results)
        total_archived = sum(r.weekly_summaries_archived for r in results)
        total_identity_updates = sum(len(r.identity_updates) for r in results)

        logger.info("=" * 80)
        logger.info("📊 REFLECTION CYCLE COMPLETE")
        logger.info("=" * 80)
        logger.info(f"Duration: {duration:.1f}s")
        logger.info(f"Sessions processed: {len(results)}")
        logger.info(f"Daily summaries processed: {total_dailies}")
        logger.info(f"Weekly summaries created: {total_weeklies_created}")
        logger.info(f"Weekly summaries archived: {total_archived}")
        logger.info(f"Identity updates: {total_identity_updates}")
        logger.info(f"Total tokens used: {total_tokens}")
        logger.info(f"Cost estimate: ${(total_tokens * 0.000002):.4f}")

        if total_identity_updates > 0:
            logger.info("\n🔄 Identity Evolution:")
            for result in results:
                for update in result.identity_updates:
                    logger.info(f"  - {result.agent_id}: {update}")

        logger.info("=" * 80)

    def sync_to_github(self, total_tokens: int):
        """
        Sovereign Memory Archival: Sync updated memory files to GitHub.

        Commits and pushes long_term_memory.md and identity.json to a private
        GitHub repository for versioned backup and audit trail.

        Args:
            total_tokens: Token usage for the reflection cycle (for commit message)
        """
        if not GIT_AVAILABLE:
            logger.warning("⚠️  GitPython not available. Skipping Git sync.")
            return

        if not Config.GIT_ENABLED:
            logger.info("ℹ️  Git sync disabled via GIT_ENABLED=false")
            return

        if not Config.GITHUB_TOKEN or not Config.GITHUB_REPO_URL:
            logger.warning(
                "⚠️  GitHub credentials not configured. Set GITHUB_TOKEN and GITHUB_REPO_URL."
            )
            return

        try:
            logger.info("🔄 Starting Sovereign Memory Archival (Git sync)...")

            # Get the repository path (current working directory)
            repo_path = Path.cwd()

            # Check if this is a git repository
            if not (repo_path / ".git").exists():
                logger.info("📁 Initializing Git repository...")
                repo = Repo.init(repo_path)
            else:
                repo = Repo(repo_path)

            # Configure git user
            with repo.config_writer() as git_config:
                git_config.set_value("user", "name", Config.GIT_USER_NAME)
                git_config.set_value("user", "email", Config.GIT_USER_EMAIL)

            # Check if remote exists, add if not
            remote_name = "origin"
            if remote_name not in [r.name for r in repo.remotes]:
                # Construct authenticated URL
                auth_url = f"https://{Config.GITHUB_TOKEN}@{Config.GITHUB_REPO_URL}"
                repo.create_remote(remote_name, auth_url)
                logger.info(f"📡 Added remote: {Config.GITHUB_REPO_URL}")
            else:
                # Update remote URL with token
                auth_url = f"https://{Config.GITHUB_TOKEN}@{Config.GITHUB_REPO_URL}"
                repo.remotes[remote_name].set_url(auth_url)

            # Check for changes
            changed_files = []
            for file_path in [Config.LONG_TERM_MEMORY_FILE, Config.IDENTITY_FILE]:
                if file_path.exists():
                    # Check if file is tracked and modified, or untracked
                    if (
                        repo.is_dirty(path=str(file_path))
                        or file_path.name in repo.untracked_files
                    ):
                        changed_files.append(str(file_path))

            if not changed_files:
                logger.info("ℹ️  No changes to commit. Skipping Git sync.")
                return

            logger.info(f"📄 Files changed: {', '.join(changed_files)}")

            # Stage files
            repo.index.add(changed_files)

            # Create commit message
            timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            commit_message = (
                f"chore(memory): archival sync - {timestamp} | Tokens: {total_tokens}"
            )

            # Commit
            repo.index.commit(commit_message)
            logger.info(f"💾 Committed: {commit_message}")

            # Pull before push (conflict handling)
            try:
                logger.info("⬇️  Pulling latest changes from origin...")
                repo.remotes[remote_name].pull()
                logger.info("✅ Pull successful (conflicts resolved if any)")
            except GitCommandError as e:
                # Log but don't fail - might be first push
                logger.warning(f"⚠️  Pull warning (may be expected on first run): {e}")

            # Push
            try:
                logger.info("⬆️  Pushing to origin...")
                repo.remotes[remote_name].push()
                logger.info("✅ Successfully pushed to GitHub")

                # Get the latest commit hash for logging
                latest_commit = repo.head.commit.hexsha[:7]
                logger.info(f"🔗 Commit: {latest_commit}")

            except GitCommandError as e:
                # Log error to archival_errors.log but don't crash
                error_msg = (
                    f"[{datetime.now(timezone.utc).isoformat()}] Git push failed: {e}"
                )
                logger.error(f"❌ Git push failed: {e}")

                # Write to error log
                try:
                    with open(Config.ARCHIVAL_ERROR_LOG, "a", encoding="utf-8") as f:
                        f.write(error_msg + "\n")
                        f.write(f"  Commit message: {commit_message}\n")
                        f.write(f"  Changed files: {changed_files}\n")
                        f.write("-" * 80 + "\n")
                except Exception as log_error:
                    logger.error(f"Failed to write error log: {log_error}")

                # Continue execution - don't crash the heartbeat
                return

        except Exception as e:
            # Log error but don't crash
            error_msg = (
                f"[{datetime.now(timezone.utc).isoformat()}] Git sync error: {e}"
            )
            logger.error(f"❌ Git sync error: {e}")

            try:
                with open(Config.ARCHIVAL_ERROR_LOG, "a", encoding="utf-8") as f:
                    f.write(error_msg + "\n")
                    f.write("-" * 80 + "\n")
            except Exception as log_error:
                logger.error(f"Failed to write error log: {log_error}")

            # Continue execution
            return


async def main():
    """Main entry point."""
    worker = HeartbeatWorker()

    try:
        await worker.start()
    except KeyboardInterrupt:
        logger.info("🛑 Worker stopped by user")
    except Exception as e:
        logger.error(f"❌ Worker crashed: {e}")
        import traceback

        logger.error(traceback.format_exc())


if __name__ == "__main__":
    asyncio.run(main())
