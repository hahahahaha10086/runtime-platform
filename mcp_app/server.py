from mcp.server.fastmcp import FastMCP

from .tools.artifact_tools import register_artifact_tools
from .tools.case_tools import register_case_tools
from .tools.context_tools import register_context_tools
from .tools.override_tools import register_override_tools
from .tools.project_tools import register_project_tools
from .tools.workspace_tools import register_workspace_tools
from .tools.orchestrator_tools import register_orchestrator_tools
from .tools.result_tools import register_result_tools

from .resources import register_resources
from .prompts import register_prompts

mcp = FastMCP("runtime-platform")

register_artifact_tools(mcp)
register_case_tools(mcp)
register_context_tools(mcp)
register_override_tools(mcp)
register_project_tools(mcp)
register_workspace_tools(mcp)
register_orchestrator_tools(mcp)
register_result_tools(mcp)

register_resources(mcp)
register_prompts(mcp)


@mcp.tool()
def hello_mcp() -> str:
    """Simple health-check tool for MCP connectivity."""
    return "Hello from Runtime Platform MCP Server!"


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
