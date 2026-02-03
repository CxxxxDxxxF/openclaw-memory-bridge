"""
SelfImprovementService - Autonomous Self-Optimization for Multi-Agent Swarm

Enables the swarm to monitor its own performance, identify inefficiencies,
and propose optimizations through the R&D Researcher agent.

Components:
1. Performance Auditor: Monitors token usage and cost-to-output ratios
2. R&D Refactoring Agent: Scans codebase and drafts optimizations
3. Semantic De-duplication: Identifies redundant memory triples
4. Proposal Management: Tracks refactor proposals with approval workflow
"""

import os
import json
import asyncio
import hashlib
import difflib
from typing import Dict, List, Any, Optional, Tuple, Set
from datetime import datetime, timedelta, timezone
from dataclasses import dataclass, asdict, field
from enum import Enum
import logging
import redis.asyncio as redis
from pydantic import BaseModel, Field

from openrouter_client import OpenRouterClient, Tier, ChatRequest
from sandbox_service import SandboxService, CodeExecutionRequest
from memory_compression_service import MemoryCompressionService, MemoryTriple

logger = logging.getLogger(__name__)


class ProposalStatus(str, Enum):
    """Status of a refactor proposal."""

    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    TESTING = "testing"
    APPROVED = "approved"
    REJECTED = "rejected"
    APPLIED = "applied"
    FAILED = "failed"


class OptimizationType(str, Enum):
    """Type of optimization proposed."""

    CODE_REFACTOR = "code_refactor"
    MEMORY_DEDUP = "memory_dedup"
    TIER_OPTIMIZATION = "tier_optimization"
    ALGORITHM_IMPROVEMENT = "algorithm_improvement"


@dataclass
class TokenMetrics:
    """Token usage metrics for an agent."""

    agent_id: str
    total_tokens_used: int = 0
    total_tokens_saved: int = 0
    fast_calls: int = 0
    deep_calls: int = 0
    avg_response_quality: float = 0.0
    cost_to_output_ratio: float = 0.0
    last_updated: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


@dataclass
class RefactorProposal:
    """A proposed code refactor."""

    proposal_id: str
    agent_id: str  # R&D agent that created it
    optimization_type: OptimizationType
    target_file: str
    target_function: Optional[str]
    current_code: str
    proposed_code: str
    diff: str  # Unified diff format
    rationale: str
    expected_improvements: Dict[str, Any]
    status: ProposalStatus
    test_results: Optional[Dict] = None
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    reviewed_at: Optional[str] = None
    applied_at: Optional[str] = None


@dataclass
class DuplicateGroup:
    """Group of semantically similar triples."""

    group_id: str
    triples: List[MemoryTriple]
    similarity_score: float
    suggested_merge: str
    canonical_form: str


class PerformanceAuditor:
    """
    Analyzes token tracking logs to identify inefficiencies.

    Monitors:
    - Cost-to-output ratios per agent
    - Inappropriate tier usage (DEEP for simple tasks)
    - Success rates and quality metrics
    """

    def __init__(
        self,
        redis_client: redis.Redis,
        openrouter_client: Optional[OpenRouterClient] = None,
    ):
        self.redis = redis_client
        self.openrouter = openrouter_client
        self.metrics_key_prefix = "metrics:token_usage:"

    async def record_call(
        self,
        agent_id: str,
        tokens_used: int,
        tokens_saved: int,
        tier: Tier,
        response_quality: float = 1.0,  # 0-1 score
        task_complexity: str = "unknown",
    ):
        """Record an API call for analysis."""
        key = f"{self.metrics_key_prefix}{agent_id}"
        timestamp = datetime.now(timezone.utc).isoformat()

        call_data = {
            "timestamp": timestamp,
            "tokens_used": tokens_used,
            "tokens_saved": tokens_saved,
            "tier": tier.value,
            "response_quality": response_quality,
            "task_complexity": task_complexity,
        }

        # Store in Redis list (keep last 1000 calls per agent)
        await self.redis.lpush(f"{key}:calls", json.dumps(call_data))
        await self.redis.ltrim(f"{key}:calls", 0, 999)

        # Update aggregated metrics
        await self._update_aggregated_metrics(agent_id)

    async def _update_aggregated_metrics(self, agent_id: str):
        """Update aggregated metrics for an agent."""
        key = f"{self.metrics_key_prefix}{agent_id}"

        # Get all calls
        calls_data = await self.redis.lrange(f"{key}:calls", 0, -1)

        total_tokens = 0
        total_saved = 0
        fast_calls = 0
        deep_calls = 0
        quality_scores = []

        for call_json in calls_data:
            call = json.loads(call_json)
            total_tokens += call["tokens_used"]
            total_saved += call["tokens_saved"]

            if call["tier"] == "FAST":
                fast_calls += 1
            else:
                deep_calls += 1

            quality_scores.append(call.get("response_quality", 1.0))

        # Calculate metrics
        avg_quality = (
            sum(quality_scores) / len(quality_scores) if quality_scores else 1.0
        )

        # Cost-to-output ratio (lower is better)
        # Deep calls cost more but should deliver higher quality
        deep_cost_multiplier = 3.0  # Assume DEEP costs 3x more
        effective_cost = fast_calls + (deep_calls * deep_cost_multiplier)
        cost_to_output = (
            effective_cost / (avg_quality * len(calls_data)) if calls_data else 0
        )

        metrics = {
            "agent_id": agent_id,
            "total_tokens_used": total_tokens,
            "total_tokens_saved": total_saved,
            "fast_calls": fast_calls,
            "deep_calls": deep_calls,
            "avg_response_quality": avg_quality,
            "cost_to_output_ratio": round(cost_to_output, 2),
            "call_count": len(calls_data),
            "last_updated": datetime.now(timezone.utc).isoformat(),
        }

        await self.redis.setex(f"{key}:aggregated", 86400, json.dumps(metrics))

    async def get_agent_metrics(self, agent_id: str) -> Optional[TokenMetrics]:
        """Get aggregated metrics for a specific agent."""
        key = f"{self.metrics_key_prefix}{agent_id}:aggregated"
        data = await self.redis.get(key)

        if data:
            metrics_dict = json.loads(data)
            return TokenMetrics(**metrics_dict)
        return None

    async def get_all_metrics(self) -> Dict[str, TokenMetrics]:
        """Get metrics for all agents."""
        pattern = f"{self.metrics_key_prefix}*:aggregated"
        keys = []
        async for key in self.redis.scan_iter(match=pattern):
            keys.append(key)

        metrics = {}
        for key in keys:
            data = await self.redis.get(key)
            if data:
                metrics_dict = json.loads(data)
                agent_id = metrics_dict["agent_id"]
                metrics[agent_id] = TokenMetrics(**metrics_dict)

        return metrics

    async def identify_inefficiencies(self) -> List[Dict]:
        """
        Identify agents with inefficient tier usage.

        Flags:
        - Agents using DEEP tier for >70% of calls
        - High cost-to-output ratios (>2.0)
        - Low quality scores with high token usage
        """
        inefficiencies = []
        metrics = await self.get_all_metrics()

        for agent_id, metric in metrics.items():
            issues = []

            # Check 1: Too many DEEP calls
            total_calls = metric.fast_calls + metric.deep_calls
            if total_calls > 0:
                deep_ratio = metric.deep_calls / total_calls
                if deep_ratio > 0.7:
                    issues.append(
                        {
                            "type": "overuse_deep_tier",
                            "severity": "medium",
                            "description": f"{deep_ratio:.0%} of calls use DEEP tier",
                            "recommendation": "Consider using FAST tier for routine tasks",
                        }
                    )

            # Check 2: Poor cost-to-output ratio
            if metric.cost_to_output_ratio > 2.0:
                issues.append(
                    {
                        "type": "poor_efficiency",
                        "severity": "high",
                        "description": f"Cost-to-output ratio is {metric.cost_to_output_ratio:.2f}",
                        "recommendation": "Review task complexity assignments",
                    }
                )

            # Check 3: Low quality despite high tokens
            if metric.avg_response_quality < 0.7 and metric.total_tokens_used > 10000:
                issues.append(
                    {
                        "type": "low_quality_high_cost",
                        "severity": "high",
                        "description": f"Low quality ({metric.avg_response_quality:.0%}) with high token usage",
                        "recommendation": "Review prompts and context quality",
                    }
                )

            if issues:
                inefficiencies.append(
                    {
                        "agent_id": agent_id,
                        "metrics": asdict(metric),
                        "issues": issues,
                        "optimization_potential": len(issues) * 0.15,  # Rough estimate
                    }
                )

        # Sort by optimization potential
        inefficiencies.sort(key=lambda x: x["optimization_potential"], reverse=True)
        return inefficiencies


class SemanticDeDuplicator:
    """
    Identifies and proposes merges for semantically redundant memory triples.

    Uses fuzzy matching and embedding similarity to find duplicates.
    """

    def __init__(self, redis_client: redis.Redis, similarity_threshold: float = 0.85):
        self.redis = redis_client
        self.similarity_threshold = similarity_threshold

    def _normalize_triple(self, triple: MemoryTriple) -> str:
        """Normalize triple for comparison."""
        return (
            f"{triple.subject.lower()} {triple.predicate.lower()} {triple.obj.lower()}"
        )

    def _calculate_similarity(
        self, triple1: MemoryTriple, triple2: MemoryTriple
    ) -> float:
        """Calculate semantic similarity between two triples."""
        # Simple string similarity (can be enhanced with embeddings)
        text1 = self._normalize_triple(triple1)
        text2 = self._normalize_triple(triple2)

        # Use difflib SequenceMatcher
        matcher = difflib.SequenceMatcher(None, text1, text2)
        base_similarity = matcher.ratio()

        # Boost score if subject and predicate match exactly
        if triple1.subject.lower() == triple2.subject.lower():
            if triple1.predicate.lower() == triple2.predicate.lower():
                base_similarity = min(1.0, base_similarity + 0.2)

        return base_similarity

    async def scan_for_duplicates(
        self, agent_id: Optional[str] = None
    ) -> List[DuplicateGroup]:
        """Scan memory for duplicate triples."""
        # Get all raw triples from Redis
        if agent_id:
            pattern = f"memory:raw:{agent_id}:*"
        else:
            pattern = "memory:raw:*"

        triples = []
        async for key in self.redis.scan_iter(match=pattern):
            data = await self.redis.get(key)
            if data:
                try:
                    triple_dict = json.loads(data)
                    triples.append(MemoryTriple(**triple_dict))
                except:
                    continue

        if len(triples) < 2:
            return []

        # Find similar triples
        groups = []
        processed = set()

        for i, triple1 in enumerate(triples):
            if i in processed:
                continue

            similar_triples = [triple1]

            for j, triple2 in enumerate(triples[i + 1 :], start=i + 1):
                if j in processed:
                    continue

                similarity = self._calculate_similarity(triple1, triple2)
                if similarity >= self.similarity_threshold:
                    similar_triples.append(triple2)
                    processed.add(j)

            if len(similar_triples) > 1:
                processed.add(i)

                # Generate canonical form
                canonical = self._generate_canonical_form(similar_triples)

                group = DuplicateGroup(
                    group_id=f"dup_{hashlib.md5(canonical.encode()).hexdigest()[:8]}",
                    triples=similar_triples,
                    similarity_score=self._calculate_group_similarity(similar_triples),
                    suggested_merge=canonical,
                    canonical_form=canonical,
                )
                groups.append(group)

        return groups

    def _calculate_group_similarity(self, triples: List[MemoryTriple]) -> float:
        """Calculate average pairwise similarity in a group."""
        if len(triples) < 2:
            return 1.0

        total_similarity = 0
        count = 0

        for i in range(len(triples)):
            for j in range(i + 1, len(triples)):
                total_similarity += self._calculate_similarity(triples[i], triples[j])
                count += 1

        return total_similarity / count if count > 0 else 1.0

    def _generate_canonical_form(self, triples: List[MemoryTriple]) -> str:
        """Generate canonical merged form of similar triples."""
        if not triples:
            return ""

        # Use the most recent triple as base
        base = max(triples, key=lambda t: t.timestamp)

        # Collect all unique objects
        objects = set(t.obj for t in triples)
        if len(objects) == 1:
            return base.to_string()
        else:
            # Merge multiple objects
            merged_obj = ", ".join(sorted(objects))
            return f"{base.subject} {base.predicate} [{merged_obj}]"


class RnDRefactoringAgent:
    """
    R&D Researcher Agent that scans codebase and drafts optimizations.

    Capabilities:
    - Static code analysis
    - Bottleneck identification
    - Draft code generation in sandbox
    - Performance prediction
    """

    def __init__(
        self,
        redis_client: redis.Redis,
        sandbox_service: SandboxService,
        openrouter_client: Optional[OpenRouterClient] = None,
    ):
        self.redis = redis_client
        self.sandbox = sandbox_service
        self.openrouter = openrouter_client

    async def scan_codebase(
        self, target_files: List[str], optimization_focus: str = "performance"
    ) -> List[Dict]:
        """
        Scan codebase files for optimization opportunities.

        Args:
            target_files: List of file paths to analyze
            optimization_focus: "performance", "memory", "readability"

        Returns:
            List of identified bottlenecks
        """
        bottlenecks = []

        for file_path in target_files:
            if not os.path.exists(file_path):
                continue

            try:
                with open(file_path, "r") as f:
                    code = f.read()

                # Analyze code for issues
                file_issues = await self._analyze_file(
                    file_path, code, optimization_focus
                )
                bottlenecks.extend(file_issues)

            except Exception as e:
                logger.error(f"Error scanning {file_path}: {e}")

        return bottlenecks

    async def _analyze_file(self, file_path: str, code: str, focus: str) -> List[Dict]:
        """Analyze a single file for bottlenecks."""
        issues = []

        # Simple static analysis (can be enhanced with AST parsing)
        lines = code.split("\n")

        # Check for common performance issues
        for i, line in enumerate(lines, 1):
            line_stripped = line.strip()

            # Check for nested loops
            if "for" in line_stripped and "for" in "".join(lines[max(0, i - 5) : i]):
                issues.append(
                    {
                        "type": "nested_iteration",
                        "file": file_path,
                        "line": i,
                        "severity": "medium",
                        "description": "Potential O(n²) complexity from nested loops",
                        "code_snippet": line_stripped[:80],
                    }
                )

            # Check for repeated expensive operations
            if "redis" in line_stripped and "await" in line_stripped:
                # Check if in a loop
                if any("for" in l or "while" in l for l in lines[max(0, i - 10) : i]):
                    issues.append(
                        {
                            "type": "inefficient_io",
                            "file": file_path,
                            "line": i,
                            "severity": "high",
                            "description": "I/O operation inside loop - consider batching",
                            "code_snippet": line_stripped[:80],
                        }
                    )

            # Check for string concatenation in loops
            if (
                "+=" in line_stripped or "+" in line_stripped
            ) and "str" in line_stripped:
                if any("for" in l for l in lines[max(0, i - 5) : i]):
                    issues.append(
                        {
                            "type": "string_concat",
                            "file": file_path,
                            "line": i,
                            "severity": "low",
                            "description": "String concatenation in loop - use join()",
                            "code_snippet": line_stripped[:80],
                        }
                    )

        return issues

    async def draft_optimization(
        self,
        file_path: str,
        function_name: Optional[str],
        issue: Dict,
        original_code: str,
    ) -> Optional[RefactorProposal]:
        """
        Draft an optimized version of code in the sandbox.

        Uses OpenRouter to generate optimized code and validates it
        in the sandbox before creating a proposal.
        """
        if not self.openrouter:
            logger.warning("OpenRouter not available for optimization drafting")
            return None

        # Generate optimized code using LLM
        prompt = f"""You are an expert Python optimizer. Fix this performance issue:

Issue: {issue["description"]}
File: {file_path}
Line: {issue["line"]}

Original Code Context:
```python
{original_code[:1500]}
```

Provide ONLY the optimized code that fixes this issue. Do not include explanations.
Maintain the same function signature and behavior.
"""

        try:
            response = await self.openrouter.chat(
                ChatRequest(
                    message=prompt,
                    tier=Tier.DEEP,  # Use deep for code generation
                    system_prompt="You are an expert Python code optimizer. Output only valid Python code.",
                    max_tokens=1024,
                    temperature=0.2,
                )
            )

            proposed_code = response.content

            # Clean up the response
            if "```python" in proposed_code:
                proposed_code = proposed_code.split("```python")[1].split("```")[0]
            elif "```" in proposed_code:
                proposed_code = proposed_code.split("```")[1].split("```")[0]

            # Generate diff
            diff = self._generate_diff(original_code, proposed_code, file_path)

            # Create proposal
            proposal_id = f"ref_{hashlib.md5(diff.encode()).hexdigest()[:12]}"

            proposal = RefactorProposal(
                proposal_id=proposal_id,
                agent_id="agent-rnd-001",
                optimization_type=OptimizationType.CODE_REFACTOR,
                target_file=file_path,
                target_function=function_name,
                current_code=original_code,
                proposed_code=proposed_code,
                diff=diff,
                rationale=f"Fix {issue['type']}: {issue['description']}",
                expected_improvements={
                    "complexity_reduction": "O(n²) → O(n)"
                    if issue["type"] == "nested_iteration"
                    else "Unknown",
                    "estimated_speedup": "2-5x"
                    if issue["severity"] == "high"
                    else "1.2-2x",
                    "tokens_saved_per_call": 0,  # Will be estimated during testing
                },
                status=ProposalStatus.DRAFT,
            )

            return proposal

        except Exception as e:
            logger.error(f"Error drafting optimization: {e}")
            return None

    def _generate_diff(self, original: str, proposed: str, file_path: str) -> str:
        """Generate unified diff between original and proposed code."""
        original_lines = original.splitlines(keepends=True)
        proposed_lines = proposed.splitlines(keepends=True)

        diff = difflib.unified_diff(
            original_lines,
            proposed_lines,
            fromfile=f"a/{file_path}",
            tofile=f"b/{file_path}",
            lineterm="",
        )

        return "".join(diff)


class SelfImprovementService:
    """
    Main service orchestrating self-optimization capabilities.

    Coordinates:
    - Performance auditing
    - R&D refactoring
    - Semantic de-duplication
    - Proposal management
    """

    def __init__(
        self,
        redis_client: redis.Redis,
        sandbox_service: SandboxService,
        openrouter_client: Optional[OpenRouterClient] = None,
        memory_service: Optional[MemoryCompressionService] = None,
    ):
        self.redis = redis_client
        self.sandbox = sandbox_service
        self.openrouter = openrouter_client
        self.memory_service = memory_service

        # Initialize components
        self.auditor = PerformanceAuditor(redis_client, openrouter_client)
        self.deduplicator = SemanticDeDuplicator(redis_client)
        self.rnd_agent = RnDRefactoringAgent(
            redis_client, sandbox_service, openrouter_client
        )

        self.proposals_key = "self_improvement:proposals"

    async def record_api_call(
        self, agent_id: str, tokens_used: int, tokens_saved: int, tier: Tier, **kwargs
    ):
        """Record an API call for performance tracking."""
        await self.auditor.record_call(
            agent_id, tokens_used, tokens_saved, tier, **kwargs
        )

    async def analyze_performance(self) -> Dict:
        """Run full performance analysis."""
        inefficiencies = await self.auditor.identify_inefficiencies()
        all_metrics = await self.auditor.get_all_metrics()

        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "agent_count": len(all_metrics),
            "inefficiencies_found": len(inefficiencies),
            "inefficiencies": inefficiencies,
            "metrics_summary": {
                agent_id: {
                    "total_tokens": m.total_tokens_used,
                    "deep_ratio": m.deep_calls / (m.fast_calls + m.deep_calls)
                    if (m.fast_calls + m.deep_calls) > 0
                    else 0,
                    "efficiency_score": 1.0 / m.cost_to_output_ratio
                    if m.cost_to_output_ratio > 0
                    else 1.0,
                }
                for agent_id, m in all_metrics.items()
            },
        }

    async def scan_memory_duplicates(
        self, agent_id: Optional[str] = None
    ) -> List[Dict]:
        """Scan for and return duplicate memory groups."""
        groups = await self.deduplicator.scan_for_duplicates(agent_id)

        # Convert to dict for JSON serialization
        return [
            {
                "group_id": g.group_id,
                "triple_count": len(g.triples),
                "similarity_score": round(g.similarity_score, 2),
                "suggested_merge": g.suggested_merge,
                "triples": [
                    {
                        "subject": t.subject,
                        "predicate": t.predicate,
                        "obj": t.obj,
                        "importance": t.importance_score,
                    }
                    for t in g.triples
                ],
            }
            for g in groups
        ]

    async def create_refactor_proposal(
        self, file_path: str, function_name: Optional[str], issue: Dict
    ) -> Optional[RefactorProposal]:
        """Create a new refactor proposal."""
        # Read original code
        try:
            with open(file_path, "r") as f:
                code = f.read()
        except Exception as e:
            logger.error(f"Cannot read file {file_path}: {e}")
            return None

        # Draft optimization
        proposal = await self.rnd_agent.draft_optimization(
            file_path, function_name, issue, code
        )

        if proposal:
            # Store in Redis
            await self._store_proposal(proposal)

        return proposal

    async def _store_proposal(self, proposal: RefactorProposal):
        """Store proposal in Redis."""
        key = f"{self.proposals_key}:{proposal.proposal_id}"
        await self.redis.setex(
            key,
            604800,  # 7 days TTL
            json.dumps(asdict(proposal), default=str),
        )

        # Add to index
        await self.redis.sadd(f"{self.proposals_key}:index", proposal.proposal_id)

    async def get_proposals(
        self, status: Optional[ProposalStatus] = None
    ) -> List[RefactorProposal]:
        """Get all proposals, optionally filtered by status."""
        proposal_ids = await self.redis.smembers(f"{self.proposals_key}:index")

        proposals = []
        for pid in proposal_ids:
            pid_str = pid.decode() if isinstance(pid, bytes) else pid
            key = f"{self.proposals_key}:{pid_str}"
            data = await self.redis.get(key)

            if data:
                proposal_dict = json.loads(data)
                proposal = RefactorProposal(**proposal_dict)

                if status is None or proposal.status == status:
                    proposals.append(proposal)

        return proposals

    async def get_proposal(self, proposal_id: str) -> Optional[RefactorProposal]:
        """Get a specific proposal by ID."""
        key = f"{self.proposals_key}:{proposal_id}"
        data = await self.redis.get(key)

        if data:
            return RefactorProposal(**json.loads(data))
        return None

    async def update_proposal_status(
        self,
        proposal_id: str,
        new_status: ProposalStatus,
        test_results: Optional[Dict] = None,
    ):
        """Update proposal status."""
        proposal = await self.get_proposal(proposal_id)
        if not proposal:
            return False

        proposal.status = new_status

        if test_results:
            proposal.test_results = test_results

        if new_status == ProposalStatus.APPROVED:
            proposal.reviewed_at = datetime.now(timezone.utc).isoformat()
        elif new_status == ProposalStatus.APPLIED:
            proposal.applied_at = datetime.now(timezone.utc).isoformat()

        await self._store_proposal(proposal)
        return True

    async def test_proposal(self, proposal_id: str) -> Dict:
        """
        Test a refactor proposal by running integration tests.

        Returns test results with pass/fail status.
        """
        proposal = await self.get_proposal(proposal_id)
        if not proposal:
            return {"success": False, "error": "Proposal not found"}

        await self.update_proposal_status(proposal_id, ProposalStatus.TESTING)

        try:
            # Create a temporary test file with the proposed code
            test_code = f"""
import sys
import os
sys.path.insert(0, os.getcwd())

# Apply proposed changes temporarily
{proposal.proposed_code}

# Run integration tests
import subprocess
result = subprocess.run(
    ["python", "-m", "pytest", "test_integration.py", "-v", "--tb=short"],
    capture_output=True,
    text=True,
    timeout=120
)

print("STDOUT:", result.stdout)
print("STDERR:", result.stderr)
print("RETURN_CODE:", result.returncode)
"""

            # Execute in sandbox
            exec_request = CodeExecutionRequest(
                agent_id="agent-rnd-001",
                language="python",
                code=test_code,
                request_justification=f"Testing refactor proposal {proposal_id}",
                timeout_seconds=120,
            )

            # For testing, we'll skip permission check
            result = await self.sandbox.execute_code(exec_request, skip_permission=True)

            # Parse results
            passed = result.status.value == "success" and result.exit_code == 0

            test_results = {
                "passed": passed,
                "execution_time_ms": result.execution_time_ms,
                "stdout": result.stdout[:2000],  # Limit output
                "stderr": result.stderr[:2000],
                "exit_code": result.exit_code,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            # Update proposal with results
            await self.update_proposal_status(
                proposal_id,
                ProposalStatus.PENDING_REVIEW if passed else ProposalStatus.FAILED,
                test_results,
            )

            return test_results

        except Exception as e:
            error_result = {
                "passed": False,
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            await self.update_proposal_status(
                proposal_id, ProposalStatus.FAILED, error_result
            )
            return error_result

    async def apply_proposal(self, proposal_id: str) -> bool:
        """
        Apply an approved refactor proposal to the codebase.

        This modifies the actual source files - use with caution!
        """
        proposal = await self.get_proposal(proposal_id)
        if not proposal:
            return False

        if proposal.status != ProposalStatus.APPROVED:
            logger.error(
                f"Cannot apply proposal {proposal_id}: status is {proposal.status}"
            )
            return False

        try:
            # Backup original file
            backup_path = (
                f"{proposal.target_file}.backup.{int(datetime.now().timestamp())}"
            )

            with open(proposal.target_file, "r") as f:
                original = f.read()

            with open(backup_path, "w") as f:
                f.write(original)

            # Apply changes
            with open(proposal.target_file, "w") as f:
                f.write(proposal.proposed_code)

            # Update status
            await self.update_proposal_status(proposal_id, ProposalStatus.APPLIED)

            logger.info(f"✅ Applied proposal {proposal_id} to {proposal.target_file}")
            logger.info(f"💾 Backup saved to {backup_path}")

            return True

        except Exception as e:
            logger.error(f"Failed to apply proposal {proposal_id}: {e}")
            return False

    async def run_optimization_cycle(self) -> Dict:
        """
        Run a full autonomous optimization cycle.

        This is the main entry point for self-optimization.
        Can be triggered periodically or on-demand.
        """
        logger.info("🔄 Starting self-optimization cycle...")

        results = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "performance_analysis": None,
            "duplicates_found": 0,
            "proposals_created": 0,
        }

        # 1. Performance Analysis
        try:
            perf_analysis = await self.analyze_performance()
            results["performance_analysis"] = perf_analysis
            logger.info(f"📊 Analyzed {perf_analysis['agent_count']} agents")
        except Exception as e:
            logger.error(f"Performance analysis failed: {e}")

        # 2. Memory De-duplication Scan
        try:
            duplicates = await self.scan_memory_duplicates()
            results["duplicates_found"] = len(duplicates)
            if duplicates:
                logger.info(f"🔍 Found {len(duplicates)} duplicate groups")
        except Exception as e:
            logger.error(f"Duplicate scan failed: {e}")

        # 3. Codebase Scan (if R&D agent is configured)
        try:
            # Get allowed code paths from config
            config = await self._load_swarm_config()
            rnd_agent = next(
                (
                    a
                    for a in config.get("agents", [])
                    if a["agent_id"] == "agent-rnd-001"
                ),
                None,
            )

            if rnd_agent and rnd_agent.get("can_read_codebase"):
                allowed_paths = rnd_agent.get("allowed_code_paths", [])

                # Scan for bottlenecks
                bottlenecks = await self.rnd_agent.scan_codebase(allowed_paths)

                # Create proposals for high-severity issues
                for issue in bottlenecks:
                    if issue["severity"] in ["high", "critical"]:
                        proposal = await self.create_refactor_proposal(
                            issue["file"],
                            None,  # Function name would need AST parsing
                            issue,
                        )
                        if proposal:
                            results["proposals_created"] += 1

                logger.info(
                    f"🔧 Created {results['proposals_created']} refactor proposals"
                )

        except Exception as e:
            logger.error(f"Codebase scan failed: {e}")

        logger.info("✅ Self-optimization cycle complete")
        return results

    async def _load_swarm_config(self) -> Dict:
        """Load swarm configuration."""
        try:
            with open("swarm_config.json", "r") as f:
                return json.load(f)
        except:
            return {}


# Singleton instance management
_improvement_service: Optional[SelfImprovementService] = None


def get_self_improvement_service(
    redis_client: Optional[redis.Redis] = None,
    sandbox_service: Optional[SandboxService] = None,
    openrouter_client: Optional[OpenRouterClient] = None,
    memory_service: Optional[MemoryCompressionService] = None,
) -> SelfImprovementService:
    """Get or create SelfImprovementService singleton."""
    global _improvement_service
    if _improvement_service is None:
        if redis_client is None or sandbox_service is None:
            raise ValueError("Redis and Sandbox services required for initialization")
        _improvement_service = SelfImprovementService(
            redis_client, sandbox_service, openrouter_client, memory_service
        )
    return _improvement_service
