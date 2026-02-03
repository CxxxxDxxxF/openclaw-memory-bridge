"""
Memory Palace Dashboard - Real-time Multi-Agent Swarm Visualization
A Streamlit-based dashboard with cyberpunk aesthetics for monitoring agent swarms,
visualizing knowledge graphs, and manual intervention.
"""

import streamlit as st
import requests
import json
import time
import pandas as pd
from datetime import datetime
from typing import Dict, List, Any, Optional
import plotly.graph_objects as go
import plotly.express as px
from streamlit_agraph import agraph, Node, Edge, Config

# Page configuration - Cyberpunk theme
st.set_page_config(
    page_title="🧠 Memory Palace | Agent Swarm Dashboard",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom CSS for Cyberpunk/Terminal aesthetic
st.markdown(
    """
<style>
    /* Global dark theme */
    .stApp {
        background-color: #0a0a0f;
        color: #00ff9f;
    }
    
    /* Headers with neon glow */
    h1 {
        color: #00ff9f !important;
        text-shadow: 0 0 10px #00ff9f, 0 0 20px #00ff9f;
        font-family: 'Courier New', monospace;
    }
    
    h2, h3 {
        color: #00d9ff !important;
        text-shadow: 0 0 5px #00d9ff;
        font-family: 'Courier New', monospace;
    }
    
    /* Sidebar styling */
    .css-1d391kg {
        background-color: #0d1117;
        border-right: 2px solid #00ff9f;
    }
    
    /* Buttons - Cyberpunk style */
    .stButton > button {
        background-color: transparent;
        color: #00ff9f;
        border: 2px solid #00ff9f;
        border-radius: 0;
        font-family: 'Courier New', monospace;
        text-transform: uppercase;
        letter-spacing: 2px;
        box-shadow: 0 0 10px rgba(0, 255, 159, 0.3);
        transition: all 0.3s;
    }
    
    .stButton > button:hover {
        background-color: #00ff9f;
        color: #0a0a0f;
        box-shadow: 0 0 20px rgba(0, 255, 159, 0.6);
    }
    
    /* Form inputs */
    .stTextInput > div > div > input,
    .stTextArea > div > div > textarea {
        background-color: #0d1117;
        color: #00ff9f;
        border: 1px solid #00ff9f;
        font-family: 'Courier New', monospace;
    }
    
    /* Cards/Containers */
    .stMetric {
        background-color: #0d1117;
        border: 1px solid #00d9ff;
        border-radius: 0;
        padding: 10px;
        box-shadow: 0 0 10px rgba(0, 217, 255, 0.2);
    }
    
    /* Data frames */
    .stDataFrame {
        background-color: #0d1117;
        border: 1px solid #00ff9f;
    }
    
    /* Tabs */
    .stTabs [data-baseweb="tab-list"] {
        background-color: #0d1117;
        border-bottom: 2px solid #00ff9f;
    }
    
    .stTabs [data-baseweb="tab"] {
        color: #00d9ff;
        font-family: 'Courier New', monospace;
    }
    
    /* Scrollbar styling */
    ::-webkit-scrollbar {
        width: 10px;
        background: #0a0a0f;
    }
    
    ::-webkit-scrollbar-thumb {
        background: #00ff9f;
        border-radius: 0;
    }
    
    /* Status indicators */
    .status-active {
        color: #00ff9f;
        text-shadow: 0 0 5px #00ff9f;
    }
    
    .status-idle {
        color: #ff00ff;
        text-shadow: 0 0 5px #ff00ff;
    }
    
    .status-warning {
        color: #ffff00;
        text-shadow: 0 0 5px #ffff00;
    }
    
    /* Log viewer */
    .log-entry {
        font-family: 'Courier New', monospace;
        font-size: 12px;
        padding: 5px;
        border-left: 3px solid #00ff9f;
        margin: 2px 0;
        background-color: rgba(0, 255, 159, 0.05);
    }
    
    /* Error entries */
    .log-error {
        border-left-color: #ff0040;
        background-color: rgba(255, 0, 64, 0.05);
        color: #ff0040;
    }
    
    /* Terminal window effect */
    .terminal-window {
        background-color: #0d1117;
        border: 2px solid #00ff9f;
        padding: 20px;
        font-family: 'Courier New', monospace;
        box-shadow: 0 0 20px rgba(0, 255, 159, 0.2);
    }
    
    /* Blinking cursor effect */
    .cursor::after {
        content: '█';
        animation: blink 1s infinite;
        color: #00ff9f;
    }
    
    @keyframes blink {
        0%, 50% { opacity: 1; }
        51%, 100% { opacity: 0; }
    }
    
    /* Diff view styles */
    .diff-added {
        background-color: rgba(0, 255, 0, 0.2);
        color: #00ff00;
        padding: 2px 5px;
    }
    
    .diff-removed {
        background-color: rgba(255, 0, 0, 0.2);
        color: #ff0000;
        padding: 2px 5px;
        text-decoration: line-through;
    }
    
    .diff-unchanged {
        color: #cccccc;
        padding: 2px 5px;
    }
</style>
""",
    unsafe_allow_html=True,
)

# Configuration
API_BASE_URL = st.sidebar.text_input(
    "🔌 API Base URL", value="http://localhost:8000", help="FastAPI service endpoint"
)

API_KEY = st.sidebar.text_input(
    "🔑 API Key",
    type="password",
    value="dev-key-change-in-production",
    help="Authentication token",
)

# Auto-refresh settings
auto_refresh = st.sidebar.checkbox("🔄 Auto Refresh", value=True)
refresh_interval = st.sidebar.slider(
    "⏱️ Refresh Interval (seconds)", min_value=5, max_value=60, value=10
)

# Headers for API calls
headers = {"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"}

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================


def fetch_swarm_status() -> Optional[Dict]:
    """Fetch current swarm status from API."""
    try:
        response = requests.get(
            f"{API_BASE_URL}/swarm/status", headers=headers, timeout=5
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        st.error(f"❌ Failed to fetch swarm status: {e}")
        return None


def fetch_pending_permissions() -> List[Dict]:
    """Fetch pending permission requests from API."""
    try:
        response = requests.get(
            f"{API_BASE_URL}/swarm/permissions/pending", headers=headers, timeout=5
        )
        response.raise_for_status()
        data = response.json()
        return data.get("permissions", [])
    except Exception as e:
        return []


def approve_permission(permission_id: str) -> bool:
    """Approve a pending permission request."""
    try:
        response = requests.post(
            f"{API_BASE_URL}/swarm/permissions/{permission_id}/approve",
            headers=headers,
            timeout=5,
        )
        response.raise_for_status()
        return True
    except Exception as e:
        st.error(f"❌ Failed to approve permission: {e}")
        return False


def deny_permission(permission_id: str, reason: str = "Denied by user") -> bool:
    """Deny a pending permission request."""
    try:
        response = requests.post(
            f"{API_BASE_URL}/swarm/permissions/{permission_id}/deny",
            headers=headers,
            params={"reason": reason},
            timeout=5,
        )
        response.raise_for_status()
        return True
    except Exception as e:
        st.error(f"❌ Failed to deny permission: {e}")
        return False


def fetch_optimization_proposals() -> List[Dict]:
    """Fetch self-improvement proposals from API."""
    try:
        response = requests.get(
            f"{API_BASE_URL}/swarm/self-improvement/proposals",
            headers=headers,
            timeout=5,
        )
        response.raise_for_status()
        data = response.json()
        return data.get("proposals", [])
    except Exception as e:
        return []


def fetch_proposal_details(proposal_id: str) -> Optional[Dict]:
    """Fetch detailed proposal information including diff."""
    try:
        response = requests.get(
            f"{API_BASE_URL}/swarm/self-improvement/proposals/{proposal_id}",
            headers=headers,
            timeout=5,
        )
        response.raise_for_status()
        data = response.json()
        return data.get("proposal")
    except Exception as e:
        st.error(f"❌ Failed to fetch proposal details: {e}")
        return None


def test_proposal(proposal_id: str) -> Dict:
    """Run tests on a proposal."""
    try:
        response = requests.post(
            f"{API_BASE_URL}/swarm/self-improvement/proposals/{proposal_id}/test",
            headers=headers,
            timeout=60,
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return {"success": False, "error": str(e)}


def apply_proposal(proposal_id: str) -> Dict:
    """Apply a proposal after testing."""
    try:
        response = requests.post(
            f"{API_BASE_URL}/swarm/self-improvement/proposals/{proposal_id}/apply",
            headers=headers,
            timeout=30,
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return {"success": False, "error": str(e)}


def trigger_self_analysis() -> Dict:
    """Trigger R&D agent self-analysis."""
    try:
        response = requests.post(
            f"{API_BASE_URL}/swarm/self-improvement/analyze",
            headers=headers,
            timeout=30,
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return {"success": False, "error": str(e)}


def fetch_performance_metrics() -> Dict:
    """Fetch performance metrics."""
    try:
        response = requests.get(
            f"{API_BASE_URL}/swarm/self-improvement/metrics", headers=headers, timeout=5
        )
        response.raise_for_status()
        data = response.json()
        return data.get("metrics", {})
    except Exception as e:
        return {}


def read_logs(log_file: str, lines: int = 10) -> List[str]:
    """Read last N lines from a log file."""
    try:
        with open(log_file, "r") as f:
            all_lines = f.readlines()
            return all_lines[-lines:] if len(all_lines) > lines else all_lines
    except Exception as e:
        return [f"Error reading {log_file}: {e}"]


# =============================================================================
# MAIN DASHBOARD
# =============================================================================

# Title with cyberpunk styling
st.markdown(
    """
<div style="text-align: center; padding: 20px;">
    <h1 class="cursor">🧠 MEMORY PALACE v3.0</h1>
    <p style="color: #00d9ff; font-family: 'Courier New', monospace;">
        [ SELF-OPTIMIZING MULTI-AGENT SWARM ]
    </p>
    <p style="color: #ff00ff; font-size: 12px;">
        KNOWLEDGE GRAPH • WAR ROOM • INTERVENTION • SELF-IMPROVEMENT
    </p>
</div>
""",
    unsafe_allow_html=True,
)

# Create tabs for different views
tab1, tab2, tab3, tab4, tab5 = st.tabs(
    [
        "🕸️ KNOWLEDGE GRAPH",
        "📡 WAR ROOM",
        "⚡ INTERVENTION",
        "🔬 SELF-IMPROVEMENT",
        "📜 LOGS",
    ]
)

# [Tabs 1-3 remain the same as before...]

# =============================================================================
# TAB 4: SELF-IMPROVEMENT (NEW)
# =============================================================================

with tab4:
    st.markdown("### 🔬 SELF-IMPROVEMENT LAB")
    st.markdown("*R&D Agent autonomous optimization proposals*")

    # Trigger Analysis Button
    col1, col2 = st.columns([1, 3])
    with col1:
        if st.button("🧬 TRIGGER SELF-ANALYSIS", key="trigger_analysis"):
            with st.spinner("R&D Agent analyzing swarm performance..."):
                result = trigger_self_analysis()
                if result.get("success"):
                    st.success(
                        f"✅ Analysis complete! Created {len(result.get('results', {}).get('proposals_created', []))} proposals"
                    )
                    time.sleep(2)
                    st.rerun()
                else:
                    st.error(
                        f"❌ Analysis failed: {result.get('error', 'Unknown error')}"
                    )

    with col2:
        st.markdown(
            """
        <div style="font-family: 'Courier New'; font-size: 12px; color: #666;">
            The R&D agent will analyze:
            • Token usage vs success rates
            • Code optimization opportunities
            • Memory de-duplication targets
            • Performance bottlenecks
        </div>
        """,
            unsafe_allow_html=True,
        )

    st.markdown("---")

    # Performance Metrics
    st.markdown("#### 📊 PERFORMANCE METRICS")
    metrics = fetch_performance_metrics()

    if metrics:
        # Create metrics cards
        metric_cols = st.columns(len(metrics))

        for idx, (agent_id, metric) in enumerate(metrics.items()):
            with metric_cols[idx]:
                # Color code based on success rate
                success_rate = float(metric.get("success_rate", "0%").replace("%", ""))
                if success_rate >= 90:
                    color = "#00ff9f"
                elif success_rate >= 70:
                    color = "#ffff00"
                else:
                    color = "#ff0040"

                st.markdown(
                    f"""
                <div style="border: 1px solid {color}; padding: 10px; background: rgba(0,0,0,0.5);">
                    <div style="color: {color}; font-weight: bold;">{agent_id}</div>
                    <div style="font-size: 11px;">
                        Success: {metric.get("success_rate")}<br>
                        Tokens/exec: {metric.get("tokens_per_success")}<br>
                        Avg time: {metric.get("avg_execution_time_ms")}
                    </div>
                </div>
                """,
                    unsafe_allow_html=True,
                )
    else:
        st.info("📭 No performance metrics available. Run self-analysis to generate.")

    st.markdown("---")

    # Optimization Proposals
    st.markdown("#### 🔧 OPTIMIZATION PROPOSALS")

    proposals = fetch_optimization_proposals()

    if proposals:
        for proposal in proposals:
            proposal_id = proposal.get("proposal_id")
            status = proposal.get("status")
            prop_type = proposal.get("type")

            # Status colors
            status_colors = {
                "proposed": "#ffff00",
                "testing": "#00d9ff",
                "approved": "#00ff9f",
                "rejected": "#ff0040",
                "failed": "#ff0040",
            }
            status_color = status_colors.get(status, "#ffffff")

            with st.expander(
                f"{'🔬' if prop_type == 'code_refactor' else '🧠'} {proposal.get('title', 'Unknown')} [{status.upper()}]",
                expanded=(status == "proposed"),
            ):
                col1, col2 = st.columns([3, 1])

                with col1:
                    st.markdown(
                        f"""
                    <div style="font-family: 'Courier New'; font-size: 12px;">
                        <b>ID:</b> <span style="color: #00d9ff;">{proposal_id}</span><br>
                        <b>Type:</b> {prop_type}<br>
                        <b>Status:</b> <span style="color: {status_color};">{status}</span><br>
                        <b>Target:</b> {proposal.get("target_file", "N/A")} - {proposal.get("target_method", "N/A")}<br>
                        <b>Estimated Savings:</b> <span style="color: #00ff9f;">{proposal.get("estimated_savings", 0)} tokens</span><br>
                        <b>Risk Level:</b> {proposal.get("risk_level", "unknown")}
                    </div>
                    """,
                        unsafe_allow_html=True,
                    )

                    # Show test results if available
                    test_results = proposal.get("test_results")
                    if test_results:
                        st.markdown("#### 🧪 Test Results:")
                        if test_results.get("success"):
                            st.success("✅ All tests passed")
                        else:
                            st.error(
                                f"❌ Tests failed: {test_results.get('execution_result', {}).get('stderr', 'Unknown error')}"
                            )

                with col2:
                    # Action buttons based on status
                    if status == "proposed":
                        if st.button(f"🧪 TEST", key=f"test_{proposal_id}"):
                            with st.spinner("Running automated tests..."):
                                test_result = test_proposal(proposal_id)
                                if test_result.get("success"):
                                    st.success("Tests passed!")
                                else:
                                    st.error(
                                        f"Tests failed: {test_result.get('message', 'Unknown error')}"
                                    )
                                time.sleep(2)
                                st.rerun()

                    elif status == "proposed" and proposal.get("test_results", {}).get(
                        "success"
                    ):
                        if st.button(f"🔧 APPLY", key=f"apply_{proposal_id}"):
                            with st.spinner("Applying changes..."):
                                apply_result = apply_proposal(proposal_id)
                                if apply_result.get("success"):
                                    st.success("✅ Applied successfully!")
                                    st.info(
                                        "Changes will be committed via Git archival"
                                    )
                                else:
                                    st.error(
                                        f"❌ Failed to apply: {apply_result.get('message', 'Unknown error')}"
                                    )
                                time.sleep(2)
                                st.rerun()

                    if status in ["proposed", "testing"]:
                        if st.button(f"❌ REJECT", key=f"reject_{proposal_id}"):
                            st.warning("Proposal rejected")
                            # Would need API endpoint for rejection
                            time.sleep(1)
                            st.rerun()

                # Show diff if code refactor and details available
                if prop_type == "code_refactor" and status in ["proposed", "testing"]:
                    if st.checkbox("📄 Show Diff View", key=f"show_diff_{proposal_id}"):
                        details = fetch_proposal_details(proposal_id)
                        if details and details.get("diff"):
                            st.markdown("#### Before vs After:")
                            st.code(details["diff"], language="diff")

                            # Side-by-side view
                            st.markdown("#### Side-by-Side Comparison:")
                            col_orig, col_new = st.columns(2)

                            with col_orig:
                                st.markdown("**🔴 Original:**")
                                st.code(
                                    details.get("original_code", "Not available"),
                                    language="python",
                                )

                            with col_new:
                                st.markdown("**🟢 Proposed:**")
                                st.code(
                                    details.get("proposed_code", "Not available"),
                                    language="python",
                                )
                        else:
                            st.info("Diff not available for this proposal")
    else:
        st.info(
            "📭 No optimization proposals yet. Click 'Trigger Self-Analysis' to generate."
        )

    st.markdown("---")

    # R&D Agent Info
    st.markdown("#### 🤖 R&D AGENT INFO")
    st.markdown(
        """
    <div style="background: #0d1117; border: 1px solid #ff00ff; padding: 15px;">
        <h4 style="color: #ff00ff; margin-top: 0;">OptiMizer (agent-rnd-001)</h4>
        <p style="font-size: 12px;">
            <b>Role:</b> Research & Development<br>
            <b>Capabilities:</b> Performance analysis, code optimization, refactoring, complexity analysis<br>
            <b>Specializations:</b> Big O optimization, memory management, Python performance<br>
            <b>Authorization:</b> Read entire codebase, propose optimizations (no direct write)<br>
        </p>
    </div>
    """,
        unsafe_allow_html=True,
    )

# =============================================================================
# TAB 5: LOGS (Previously Tab 4)
# =============================================================================

with tab5:
    st.markdown("### 📜 LOG VIEWER")
    st.markdown("*System logs and archival history*")

    log_col1, log_col2 = st.columns(2)

    # Archival Errors Log
    with log_col1:
        st.markdown("#### ⚠️ ARCHIVAL ERRORS")
        st.markdown("*Recent Git/GitHub synchronization issues*")

        error_logs = read_logs("archival_errors.log", 10)

        if error_logs and not error_logs[0].startswith("Error"):
            for line in error_logs:
                if "failed" in line.lower() or "error" in line.lower():
                    st.markdown(
                        f"""
                    <div class="log-entry log-error">
                        {line.strip()}
                    </div>
                    """,
                        unsafe_allow_html=True,
                    )
                else:
                    st.markdown(
                        f"""
                    <div class="log-entry">
                        {line.strip()}
                    </div>
                    """,
                        unsafe_allow_html=True,
                    )
        else:
            st.info("✅ No archival errors found")

    # Long-term Memory Archive
    with log_col2:
        st.markdown("#### 📚 LONG-TERM MEMORY ARCHIVE")
        st.markdown("*Recently archived weekly reflections*")

        try:
            with open("long_term_memory.md", "r") as f:
                content = f.read()

            # Parse weekly reflections
            weeks = content.split("## Weekly Reflection:")

            if len(weeks) > 1:
                # Show last 3 weeks
                for week in weeks[-3:]:
                    if week.strip():
                        lines = week.strip().split("\n")
                        date_range = lines[0] if lines else "Unknown"

                        with st.expander(f"📅 {date_range}"):
                            st.markdown(
                                f"""
                            <div style="font-family: 'Courier New'; font-size: 12px; 
                                        background: #0d1117; padding: 10px; 
                                        border: 1px solid #00ff9f;
                                        max-height: 300px; overflow-y: auto;">
                                {week.strip().replace(chr(10), "<br>")}
                            </div>
                            """,
                                unsafe_allow_html=True,
                            )
            else:
                st.info("📭 No archived reflections yet")

        except Exception as e:
            st.warning(f"⚠️ Could not read memory archive: {e}")

    # System Status Log
    st.markdown("---")
    st.markdown("#### 💻 SYSTEM STATUS")

    status_cols = st.columns(3)

    with status_cols[0]:
        try:
            response = requests.get(f"{API_BASE_URL}/health", timeout=3)
            if response.status_code == 200:
                st.success("✅ API: ONLINE")
            else:
                st.error("❌ API: ERROR")
        except:
            st.error("❌ API: OFFLINE")

    with status_cols[1]:
        st.success("✅ DASHBOARD: ONLINE")

    with status_cols[2]:
        # Check self-improvement service
        try:
            response = requests.get(
                f"{API_BASE_URL}/swarm/self-improvement/metrics",
                headers=headers,
                timeout=3,
            )
            if response.status_code == 200:
                st.success("✅ R&D AGENT: ONLINE")
            else:
                st.warning("⚠️ R&D AGENT: UNKNOWN")
        except:
            st.warning("⚠️ R&D AGENT: UNKNOWN")

# =============================================================================
# FOOTER
# =============================================================================

st.markdown("---")
st.markdown(
    """
<div style="text-align: center; padding: 10px; font-family: 'Courier New', monospace; font-size: 10px; color: #666;">
    <p>🧠 MEMORY PALACE v3.0 | SELF-OPTIMIZING SWARM | BUILT WITH STREAMLIT + FASTAPI</p>
    <p class="cursor">[<span style="color: #00ff9f;">SYSTEM OPERATIONAL</span>] [<span style="color: #ff00ff;">R&D AGENT ACTIVE</span>]</p>
</div>
""",
    unsafe_allow_html=True,
)

# Auto-refresh logic
if auto_refresh:
    time.sleep(0.1)
    st.rerun()
