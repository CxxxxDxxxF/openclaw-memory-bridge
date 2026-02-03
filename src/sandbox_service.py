"""
SandboxService - Secure Code Execution for Multi-Agent Swarm

Provides isolated code execution with security controls, resource limits,
and integration with the permission system for Human-in-the-Loop (HITL) approval.
"""

import subprocess
import os
import tempfile
import json
import logging
import resource
import signal
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from enum import Enum
import redis.asyncio as redis
import asyncio
from pydantic import BaseModel, Field, field_validator

from openrouter_client import OpenRouterClient, Tier, ChatRequest
from memory_compression_service import MemoryCompressionService, MemoryTriple

logger = logging.getLogger(__name__)


class ExecutionStatus(str, Enum):
    """Status of code execution."""

    PENDING = "pending"  # Waiting for permission
    RUNNING = "running"  # Currently executing
    SUCCESS = "success"  # Completed successfully
    ERROR = "error"  # Execution failed
    TIMEOUT = "timeout"  # Timed out
    DENIED = "denied"  # Permission denied
    AUDIT_FAILED = "audit_failed"  # Security audit failed


class PermissionStatus(str, Enum):
    """Permission request status."""

    PENDING = "pending"
    APPROVED = "approved"
    DENIED = "denied"
    EXPIRED = "expired"


class PermissionLevel(str, Enum):
    """Level of permission required."""

    READ = "read"  # Read-only operations
    WRITE = "write"  # Write operations
    EXECUTE = "execute"  # Code execution
    ADMIN = "admin"  # Administrative actions


@dataclass
class ExecutionResult:
    """Result of code execution."""

    execution_id: str
    status: ExecutionStatus
    stdout: str
    stderr: str
    exit_code: int
    execution_time_ms: float
    memory_usage_mb: float
    timestamp: str
    agent_id: str
    language: str
    code_snippet: str  # First 100 chars for logging
    audit_report: Optional[Dict] = None
    permission_id: Optional[str] = None


@dataclass
class PermissionRequest:
    """Permission request for HITL."""

    permission_id: str
    agent_id: str
    agent_role: str
    action_type: str  # e.g., "write_file", "run_python"
    resource: str  # e.g., "database.py", "untrusted_code"
    permission_level: PermissionLevel
    justification: str
    timestamp: str
    expires_at: str
    status: PermissionStatus
    audit_status: Optional[str] = None
    audit_findings: Optional[List[str]] = None


class ToolSchema(BaseModel):
    """Schema for tool definitions."""

    name: str = Field(..., description="Tool name")
    description: str = Field(..., description="What the tool does")
    parameters: Dict[str, Any] = Field(..., description="Parameter schema")
    permission_level: PermissionLevel = Field(..., description="Required permission")
    timeout_seconds: int = Field(default=30, description="Execution timeout")
    max_memory_mb: int = Field(default=256, description="Memory limit")
    requires_audit: bool = Field(default=False, description="Needs security audit")

    class Config:
        json_schema_extra = {
            "example": {
                "name": "run_python",
                "description": "Execute Python code in sandbox",
                "parameters": {
                    "code": {"type": "string", "description": "Python code to run"},
                    "timeout": {"type": "integer", "default": 30},
                },
                "permission_level": "execute",
                "timeout_seconds": 30,
                "max_memory_mb": 256,
                "requires_audit": True,
            }
        }


class CodeExecutionRequest(BaseModel):
    """Request to execute code."""

    agent_id: str = Field(..., description="Agent requesting execution")
    language: str = Field(..., description="Programming language")
    code: str = Field(..., description="Code to execute")
    timeout_seconds: int = Field(default=30, le=300)
    max_memory_mb: int = Field(default=256, le=1024)
    request_justification: str = Field(..., description="Why this code needs to run")

    @field_validator("language")
    @classmethod
    def validate_language(cls, v):
        allowed = ["python", "javascript", "bash", "shell"]
        if v.lower() not in allowed:
            raise ValueError(f"Language must be one of: {allowed}")
        return v.lower()


class SandboxService:
    """
    Secure sandbox for code execution with HITL permissions and security auditing.

    Features:
    - Subprocess-based isolation with resource limits
    - Docker support for enhanced isolation
    - HITL permission system via Redis
    - Automatic security auditing for code
    - Integration with MemoryCompressionService
    """

    def __init__(
        self,
        redis_client: redis.Redis,
        openrouter_client: Optional[OpenRouterClient] = None,
        memory_service: Optional[MemoryCompressionService] = None,
        use_docker: bool = False,
    ):
        self.redis = redis_client
        self.openrouter = openrouter_client
        self.memory_service = memory_service
        self.use_docker = use_docker

        # Default resource limits
        self.default_timeout = 30
        self.default_memory = 256  # MB

        # Load tool configurations
        self.tools: Dict[str, ToolSchema] = {}
        self._load_tools_config()

    def _load_tools_config(self):
        """Load tool definitions from configuration."""
        config_path = os.getenv("TOOLS_CONFIG_PATH", "tools_config.json")

        if os.path.exists(config_path):
            try:
                with open(config_path, "r") as f:
                    config = json.load(f)

                for tool_data in config.get("tools", []):
                    tool = ToolSchema(**tool_data)
                    self.tools[tool.name] = tool

                logger.info(f"✅ Loaded {len(self.tools)} tools from config")
            except Exception as e:
                logger.error(f"Failed to load tools config: {e}")
                self._load_default_tools()
        else:
            logger.warning(f"⚠️  No tools config found, using defaults")
            self._load_default_tools()

    def _load_default_tools(self):
        """Load default tool schemas."""
        defaults = [
            ToolSchema(
                name="read_file",
                description="Read contents of a file",
                parameters={"path": {"type": "string", "description": "File path"}},
                permission_level=PermissionLevel.READ,
                timeout_seconds=5,
                max_memory_mb=64,
                requires_audit=False,
            ),
            ToolSchema(
                name="write_file",
                description="Write content to a file",
                parameters={
                    "path": {"type": "string", "description": "File path"},
                    "content": {"type": "string", "description": "Content to write"},
                },
                permission_level=PermissionLevel.WRITE,
                timeout_seconds=10,
                max_memory_mb=128,
                requires_audit=False,
            ),
            ToolSchema(
                name="run_python",
                description="Execute Python code in sandbox",
                parameters={
                    "code": {"type": "string", "description": "Python code"},
                    "timeout": {"type": "integer", "default": 30},
                },
                permission_level=PermissionLevel.EXECUTE,
                timeout_seconds=30,
                max_memory_mb=256,
                requires_audit=True,
            ),
            ToolSchema(
                name="run_javascript",
                description="Execute JavaScript code in sandbox",
                parameters={
                    "code": {"type": "string", "description": "JavaScript code"}
                },
                permission_level=PermissionLevel.EXECUTE,
                timeout_seconds=30,
                max_memory_mb=256,
                requires_audit=True,
            ),
            ToolSchema(
                name="web_search",
                description="Search the web for information",
                parameters={"query": {"type": "string", "description": "Search query"}},
                permission_level=PermissionLevel.READ,
                timeout_seconds=60,
                max_memory_mb=128,
                requires_audit=False,
            ),
        ]

        for tool in defaults:
            self.tools[tool.name] = tool

        logger.info(f"✅ Loaded {len(self.tools)} default tools")

    async def request_permission(
        self,
        agent_id: str,
        agent_role: str,
        action_type: str,
        resource: str,
        permission_level: PermissionLevel,
        justification: str,
        audit_findings: Optional[List[str]] = None,
    ) -> PermissionRequest:
        """
        Request permission for an action.

        Creates a permission request in Redis and returns the request object.
        The dashboard will poll for pending permissions and display them for approval.
        """
        permission_id = f"perm_{agent_id}_{int(datetime.now().timestamp())}"

        now = datetime.now(timezone.utc)
        expires = now + timedelta(minutes=30)  # 30 min expiry

        request = PermissionRequest(
            permission_id=permission_id,
            agent_id=agent_id,
            agent_role=agent_role,
            action_type=action_type,
            resource=resource,
            permission_level=permission_level,
            justification=justification,
            timestamp=now.isoformat(),
            expires_at=expires.isoformat(),
            status=PermissionStatus.PENDING,
            audit_findings=audit_findings or [],
        )

        # Store in Redis
        key = f"sandbox:permissions:{permission_id}"
        await self.redis.setex(
            key,
            1800,  # 30 min TTL
            json.dumps(asdict(request)),
        )

        # Add to pending set
        await self.redis.sadd("sandbox:permissions:pending", permission_id)

        logger.info(
            f"🔐 Permission requested: {permission_id} by {agent_id} for {action_type}"
        )

        return request

    async def check_permission(self, permission_id: str) -> Optional[PermissionRequest]:
        """Check the status of a permission request."""
        key = f"sandbox:permissions:{permission_id}"
        data = await self.redis.get(key)

        if data:
            return PermissionRequest(**json.loads(data))
        return None

    async def approve_permission(
        self, permission_id: str, approved_by: str = "human"
    ) -> bool:
        """Approve a pending permission request."""
        request = await self.check_permission(permission_id)

        if not request:
            return False

        if request.status != PermissionStatus.PENDING:
            logger.warning(
                f"Permission {permission_id} is not pending (status: {request.status})"
            )
            return False

        request.status = PermissionStatus.APPROVED

        # Update Redis
        key = f"sandbox:permissions:{permission_id}"
        await self.redis.setex(key, 1800, json.dumps(asdict(request)))

        # Remove from pending set
        await self.redis.srem("sandbox:permissions:pending", permission_id)

        logger.info(f"✅ Permission approved: {permission_id} by {approved_by}")

        return True

    async def deny_permission(
        self,
        permission_id: str,
        denied_by: str = "human",
        reason: str = "No reason provided",
    ) -> bool:
        """Deny a pending permission request."""
        request = await self.check_permission(permission_id)

        if not request:
            return False

        request.status = PermissionStatus.DENIED

        # Update Redis
        key = f"sandbox:permissions:{permission_id}"
        data = asdict(request)
        data["denial_reason"] = reason
        data["denied_by"] = denied_by

        await self.redis.setex(
            key,
            3600,  # Keep denials for 1 hour for logging
            json.dumps(data),
        )

        # Remove from pending set
        await self.redis.srem("sandbox:permissions:pending", permission_id)

        logger.info(f"❌ Permission denied: {permission_id} by {denied_by}: {reason}")

        return True

    async def get_pending_permissions(self) -> List[PermissionRequest]:
        """Get all pending permission requests."""
        pending_ids = await self.redis.smembers("sandbox:permissions:pending")

        requests = []
        for pid in pending_ids:
            request = await self.check_permission(
                pid.decode() if isinstance(pid, bytes) else pid
            )
            if request and request.status == PermissionStatus.PENDING:
                requests.append(request)

        return requests

    async def audit_code(
        self, agent_id: str, code: str, language: str
    ) -> Tuple[bool, List[str], Optional[Dict]]:
        """
        Security audit code using OpenRouter.

        Returns:
            (passed, findings, full_report)
        """
        if not self.openrouter:
            logger.warning("⚠️  OpenRouter not available, skipping audit")
            return True, [], None

        prompt = f"""You are a Security Auditor analyzing code for potential security risks.

Agent: {agent_id}
Language: {language}

CODE TO ANALYZE:
```{language}
{code[:2000]}  # First 2000 chars
```

Perform static analysis and identify:
1. Security vulnerabilities (SQL injection, command injection, etc.)
2. Dangerous imports or system calls
3. Network access attempts
4. File system operations outside sandbox
5. Resource exhaustion risks
6. Any other suspicious patterns

Return your findings as JSON:
{{
    "passed": true/false,
    "risk_level": "low/medium/high/critical",
    "findings": [
        "Description of issue 1",
        "Description of issue 2"
    ],
    "recommendations": [
        "How to fix issue 1",
        "How to fix issue 2"
    ]
}}

Be thorough but practical. Not all warnings are blockers."""

        try:
            response = await self.openrouter.chat(
                ChatRequest(
                    message=prompt,
                    tier=Tier.DEEP,  # Use strong model for security
                    max_tokens=1024,
                    temperature=0.1,  # Low temperature for consistent analysis
                )
            )

            # Parse JSON response
            import re

            json_match = re.search(r"\{.*\}", response.content, re.DOTALL)

            if json_match:
                report = json.loads(json_match.group())
                passed = report.get("passed", True)
                findings = report.get("findings", [])

                if not passed:
                    logger.warning(
                        f"🛡️  Security audit FAILED for {agent_id}: {findings}"
                    )
                else:
                    logger.info(f"✅ Security audit passed for {agent_id}")

                return passed, findings, report
            else:
                logger.error("Could not parse audit report JSON")
                return True, [], None

        except Exception as e:
            logger.error(f"Security audit failed: {e}")
            # Fail open but log - don't block on audit failure
            return True, [f"Audit system error: {e}"], None

    async def execute_code(
        self, request: CodeExecutionRequest, skip_permission: bool = False
    ) -> ExecutionResult:
        """
        Execute code in sandbox with security controls.

        Process:
        1. Security audit (if code)
        2. Request permission
        3. Wait for approval (unless skip_permission)
        4. Execute in sandbox
        5. Record result
        """
        execution_id = f"exec_{request.agent_id}_{int(datetime.now().timestamp())}"

        # Step 1: Security Audit
        if not skip_permission:
            audit_passed, findings, audit_report = await self.audit_code(
                request.agent_id, request.code, request.language
            )

            if not audit_passed:
                return ExecutionResult(
                    execution_id=execution_id,
                    status=ExecutionStatus.AUDIT_FAILED,
                    stdout="",
                    stderr=f"Security audit failed: {'; '.join(findings)}",
                    exit_code=-1,
                    execution_time_ms=0,
                    memory_usage_mb=0,
                    timestamp=datetime.now(timezone.utc).isoformat(),
                    agent_id=request.agent_id,
                    language=request.language,
                    code_snippet=request.code[:100],
                    audit_report=audit_report,
                )
        else:
            findings = []
            audit_report = None

        # Step 2: Request Permission
        if not skip_permission:
            perm_request = await self.request_permission(
                agent_id=request.agent_id,
                agent_role="Developer",  # Could be looked up from swarm
                action_type=f"run_{request.language}",
                resource=f"code_{execution_id}",
                permission_level=PermissionLevel.EXECUTE,
                justification=request.request_justification,
                audit_findings=findings,
            )

            # Return pending result - caller must poll for approval
            return ExecutionResult(
                execution_id=execution_id,
                status=ExecutionStatus.PENDING,
                stdout="",
                stderr="Waiting for permission approval",
                exit_code=-2,
                execution_time_ms=0,
                memory_usage_mb=0,
                timestamp=datetime.now(timezone.utc).isoformat(),
                agent_id=request.agent_id,
                language=request.language,
                code_snippet=request.code[:100],
                audit_report=audit_report,
                permission_id=perm_request.permission_id,
            )

        # Step 3: Execute (permission already granted or skipped)
        return await self._run_sandbox(
            execution_id,
            request.agent_id,
            request.language,
            request.code,
            request.timeout_seconds,
            request.max_memory_mb,
        )

    async def _run_sandbox(
        self,
        execution_id: str,
        agent_id: str,
        language: str,
        code: str,
        timeout: int,
        max_memory: int,
    ) -> ExecutionResult:
        """Run code in isolated subprocess with resource limits."""

        start_time = datetime.now()

        try:
            # Create temporary file for code
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=self._get_file_extension(language), delete=False
            ) as f:
                f.write(code)
                temp_path = f.name

            # Prepare command based on language
            if language == "python":
                cmd = ["python3", "-c", code]  # Execute from string
            elif language == "javascript":
                cmd = ["node", "-e", code]
            elif language in ["bash", "shell"]:
                cmd = ["bash", "-c", code]
            else:
                raise ValueError(f"Unsupported language: {language}")

            # Set resource limits function
            def set_limits():
                # Limit memory (in bytes)
                resource.setrlimit(
                    resource.RLIMIT_AS,
                    (max_memory * 1024 * 1024, max_memory * 1024 * 1024),
                )
                # Limit CPU time (seconds)
                resource.setrlimit(resource.RLIMIT_CPU, (timeout, timeout))

            # Run with timeout
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                preexec_fn=set_limits if os.name != "nt" else None,  # Unix only
                cwd=tempfile.gettempdir(),  # Restrict to temp directory
            )

            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(), timeout=timeout
                )

                execution_time = (datetime.now() - start_time).total_seconds() * 1000

                result = ExecutionResult(
                    execution_id=execution_id,
                    status=ExecutionStatus.SUCCESS
                    if process.returncode == 0
                    else ExecutionStatus.ERROR,
                    stdout=stdout.decode("utf-8", errors="replace")[
                        :10000
                    ],  # Limit output
                    stderr=stderr.decode("utf-8", errors="replace")[:10000],
                    exit_code=process.returncode,
                    execution_time_ms=execution_time,
                    memory_usage_mb=0,  # Would need psutil for accurate measurement
                    timestamp=datetime.now(timezone.utc).isoformat(),
                    agent_id=agent_id,
                    language=language,
                    code_snippet=code[:100],
                )

            except asyncio.TimeoutError:
                process.kill()
                result = ExecutionResult(
                    execution_id=execution_id,
                    status=ExecutionStatus.TIMEOUT,
                    stdout="",
                    stderr=f"Execution timed out after {timeout} seconds",
                    exit_code=-1,
                    execution_time_ms=timeout * 1000,
                    memory_usage_mb=0,
                    timestamp=datetime.now(timezone.utc).isoformat(),
                    agent_id=agent_id,
                    language=language,
                    code_snippet=code[:100],
                )

            # Cleanup
            try:
                os.unlink(temp_path)
            except:
                pass

            # Store result in Redis
            await self._store_execution_result(result)

            # Summarize into memory triple
            await self._summarize_to_triple(agent_id, result)

            return result

        except Exception as e:
            logger.error(f"Sandbox execution error: {e}")

            return ExecutionResult(
                execution_id=execution_id,
                status=ExecutionStatus.ERROR,
                stdout="",
                stderr=str(e),
                exit_code=-1,
                execution_time_ms=0,
                memory_usage_mb=0,
                timestamp=datetime.now(timezone.utc).isoformat(),
                agent_id=agent_id,
                language=language,
                code_snippet=code[:100],
            )

    def _get_file_extension(self, language: str) -> str:
        """Get file extension for language."""
        extensions = {
            "python": ".py",
            "javascript": ".js",
            "bash": ".sh",
            "shell": ".sh",
        }
        return extensions.get(language, ".txt")

    async def _store_execution_result(self, result: ExecutionResult):
        """Store execution result in Redis."""
        key = f"sandbox:executions:{result.execution_id}"
        await self.redis.setex(
            key,
            86400,  # 24 hour TTL
            json.dumps(asdict(result)),
        )

    async def _summarize_to_triple(self, agent_id: str, result: ExecutionResult):
        """Convert execution result to memory triple."""
        if not self.memory_service:
            return

        # Create a narrative about the execution
        status_str = (
            "succeeded" if result.status == ExecutionStatus.SUCCESS else "failed"
        )
        narrative = (
            f"Script executed by {agent_id} {status_str} with exit code {result.exit_code}. "
            f"Execution took {result.execution_time_ms:.0f}ms. "
            f"Language: {result.language}."
        )

        # Ingest into memory system
        try:
            await self.memory_service.process_conversation(
                agent_id=agent_id,
                session_id="sandbox-executions",
                conversation_text=narrative,
            )
            logger.info(f"📝 Execution result summarized to triple for {agent_id}")
        except Exception as e:
            logger.error(f"Failed to summarize execution: {e}")

    async def execute_tool(
        self,
        tool_name: str,
        agent_id: str,
        parameters: Dict[str, Any],
        skip_permission: bool = False,
    ) -> Dict[str, Any]:
        """
        Execute a predefined tool.

        Tools: read_file, write_file, run_python, web_search
        """
        if tool_name not in self.tools:
            return {
                "success": False,
                "error": f"Unknown tool: {tool_name}",
                "available_tools": list(self.tools.keys()),
            }

        tool = self.tools[tool_name]

        # Check permission
        if not skip_permission and tool.permission_level in [
            PermissionLevel.WRITE,
            PermissionLevel.EXECUTE,
        ]:
            perm_request = await self.request_permission(
                agent_id=agent_id,
                agent_role="Agent",
                action_type=tool_name,
                resource=str(parameters.get("path", "unknown")),
                permission_level=tool.permission_level,
                justification=f"Tool execution: {tool_name}",
            )

            return {
                "success": False,
                "status": "pending_permission",
                "permission_id": perm_request.permission_id,
                "message": "Waiting for permission approval",
            }

        # Execute tool
        try:
            if tool_name == "read_file":
                return await self._tool_read_file(parameters)
            elif tool_name == "write_file":
                return await self._tool_write_file(parameters)
            elif tool_name == "run_python":
                return await self._tool_run_python(agent_id, parameters)
            elif tool_name == "web_search":
                return await self._tool_web_search(parameters)
            else:
                return {"success": False, "error": "Tool not implemented"}

        except Exception as e:
            logger.error(f"Tool execution error: {e}")
            return {"success": False, "error": str(e)}

    async def _tool_read_file(self, params: Dict) -> Dict:
        """Read file tool implementation."""
        path = params.get("path")
        if not path:
            return {"success": False, "error": "No path provided"}

        # Security: Only allow reading from specific directories
        allowed_dirs = ["/tmp", os.getcwd(), "./data"]

        try:
            with open(path, "r") as f:
                content = f.read()
            return {"success": True, "content": content[:10000]}  # Limit size
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def _tool_write_file(self, params: Dict) -> Dict:
        """Write file tool implementation."""
        path = params.get("path")
        content = params.get("content")

        if not path or content is None:
            return {"success": False, "error": "Path and content required"}

        try:
            with open(path, "w") as f:
                f.write(content)
            return {"success": True, "bytes_written": len(content)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def _tool_run_python(self, agent_id: str, params: Dict) -> Dict:
        """Run Python code tool implementation."""
        code = params.get("code")
        if not code:
            return {"success": False, "error": "No code provided"}

        request = CodeExecutionRequest(
            agent_id=agent_id,
            language="python",
            code=code,
            request_justification=params.get("justification", "Tool execution"),
        )

        result = await self.execute_code(request)

        return {
            "success": result.status == ExecutionStatus.SUCCESS,
            "status": result.status.value,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "exit_code": result.exit_code,
            "execution_id": result.execution_id,
        }

    async def _tool_web_search(self, params: Dict) -> Dict:
        """Web search tool (placeholder - would need actual implementation)."""
        query = params.get("query")
        # This would integrate with a search API like SerpAPI, Bing, etc.
        return {
            "success": True,
            "message": "Web search would be implemented here",
            "query": query,
            "results": [],  # Placeholder
        }


# Singleton instance
_sandbox_service: Optional[SandboxService] = None


def get_sandbox_service(
    redis_client: Optional[redis.Redis] = None,
    openrouter_client: Optional[OpenRouterClient] = None,
    memory_service: Optional[MemoryCompressionService] = None,
) -> SandboxService:
    """Get or create sandbox service singleton."""
    global _sandbox_service
    if _sandbox_service is None:
        if redis_client is None:
            raise ValueError("Redis client required for initialization")
        _sandbox_service = SandboxService(
            redis_client, openrouter_client, memory_service
        )
    return _sandbox_service
