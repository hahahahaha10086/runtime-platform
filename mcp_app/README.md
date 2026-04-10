# Runtime Platform MCP Server

This package exposes the runtime-platform orchestration flow as an MCP server.

## Available Tools

- `create_case`
- `get_case`
- `list_cases`
- `list_cases_by_state`
- `submit_deployment_context`
- `get_deployment_context`
- `submit_deployment_result`
- `submit_validation_result`
- `get_validation_result`
- `register_artifact`
- `get_case_artifacts`
- `advance_case`
- `transition_case_if_ready`
- `get_current_run`
- `get_next_instruction`
- `hello_mcp`

## Start The Server

```bash
cd runtime-platform
python -m mcp_app.server
```

If you want to point the runtime store at a specific SQLite file:

```bash
RUNTIME_DB_PATH=/path/to/runtime.db python -m mcp_app.server
```

## Recommended Flow

```text
create_case
  -> advance_case
  -> get_next_instruction
  -> [run deploy work]
  -> submit_deployment_result
  -> submit_deployment_context
  -> transition_case_if_ready
  -> get_next_instruction
  -> [run validate work]
  -> submit_validation_result
  -> transition_case_if_ready
  -> get_case
```

## Example MCP Config

```json
{
  "mcpServers": {
    "runtime-platform": {
      "command": "python",
      "args": ["-m", "mcp_app.server"],
      "cwd": "/path/to/runtime-platform"
    }
  }
}
```
