from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from orchestrator.services.workspace import prune_workspaces


def register_workspace_tools(mcp: FastMCP) -> None:
    @mcp.tool()
    def cleanup_inactive_workspaces(
        max_age_days: int = 7, 
        terminal_states: list[str] | None = None
    ) -> dict[str, Any]:
        """Prune Workspace directories for old cases in terminal states.
        
        Args:
            max_age_days: Keep workspaces modified within this many days.
            terminal_states: List of states that are eligible for deletion (e.g., ['confirmed', 'rejected']).
        """
        stats = prune_workspaces(max_age_days=max_age_days, terminal_states=terminal_states)
        return {
            "ok": True,
            **stats
        }
