# Runtime Platform

`runtime-platform/` is the runtime skeleton for target-project local deployment and vulnerability validation.

The current v1 goal is not to pack all intelligence into a single prompt, but to split the system into clear responsibility layers:

- `orchestrator/` handles state, retries, escalation, and terminal decisions
- `contracts/` defines the structured protocol between phases
- `skills/`, `capabilities/`, and `playbooks/` hold domain methods and execution guidance
- `workspace-template/` and `workspaces/` hold runtime context, results, and evidence

## Directory Layout

- `capabilities/`
  Atomic deploy / validate knowledge and capability guidance
- `contracts/`
  Structured contracts such as `case`, `run`, `result`, and `deployment_context`
- `docs/`
  Architecture, boundaries, migration notes, and usage guidance
- `orchestrator/`
  Python runtime orchestration core
- `playbooks/`
  Strategy hints for routing, failure interpretation, and whitebox analysis
- `skills/`
  Runtime entry-point skills
- `workspace-template/`
  Template for a single case workspace
- `workspaces/`
  Runtime directories for demo or real cases

## Core Loop

v1 uses a file-driven single-case orchestration loop:

1. Initialize or recover a case workspace
2. Read `context/case.json` and `context/run.json`
3. Generate `instructions/next_instruction.md`
4. Wait for an external agent or service to write `results/result.json`
5. Consume the result and update state
6. Decide retry, escalation, manual review, or terminal state

## Key Docs

- `docs/architecture-compass-zh.md`
  Chinese architecture and planning overview
- `docs/deployment-context-contract-zh.md`
  Versioned `deployment_context` contract, bridge fields, and compatibility rules
- `docs/human-agent-service-architecture-zh.md`
  Role architecture for human / agent / orchestrator / MCP / deploy / validate
- `docs/progress-compass-zh.md`
  Chinese progress and follow-up planning overview
- `docs/runtime-orchestrator.md`
  Runtime control boundaries
- `docs/service-storage-architecture-zh.md`
  Service-era database, artifact storage, and workspace layering
- `docs/sqlite-schema-draft-zh.md`
  SQLite-first database schema draft
- `docs/skill-boundaries-v1.md`
  Responsibility boundaries between skills, playbooks, and orchestrator
- `docs/migration-map.md`
  High-level mapping from the old structure to the new one
- `docs/deploy-migration-map.md`
  Deploy-side migration map
- `docs/validate-migration-map.md`
  Validate-side migration map
- `docs/quickstart-usage.md`
  Runtime usage and quick-start guidance

## Current Positioning

`runtime-platform` is currently closer to an `agent-native controlled runtime` than to a final unattended platform.

It already has the following foundations:

- structured `case / run / result` contracts
- deploy-to-validate stage progression
- blackbox retry and whitebox escalation
- terminal states such as `manual-review`, `parked`, `confirmed`, and `rejected`

The natural next steps are:

1. Stabilize `deployment_context` so deploy produces context directly consumable by validate
2. Strengthen orchestrator state and escalation control
3. Service-ify deploy / validate capabilities incrementally
4. Expose the resulting capabilities as standardized MCP tools
