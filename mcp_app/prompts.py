from mcp.server.fastmcp import FastMCP

def register_prompts(mcp: FastMCP) -> None:
    @mcp.prompt()
    def begin_case_workflow(case_id: str) -> str:
        """Prompt to initialize an agent with standard instructions for a vulnerability case."""
        return (
            f"Please read the instruction resource for the case before taking any action.\n\n"
            f"You can do this by requesting the resource: instruction://{case_id}\n\n"
            f"If the instruction tells you to read the project profile, you can request the resource: profile://<project_name>.\n"
            f"Follow all runbook steps strictly."
        )
