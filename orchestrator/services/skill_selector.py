from __future__ import annotations
import os

from orchestrator.models.case import CaseModel
from orchestrator.models.run import RunModel

def select_skills(case: CaseModel, run: RunModel, has_source_materials: bool) -> list[str]:
    """
    Dynamically select and prune recommended skills to save context tokens.
    Only includes skills directly relevant to the current state and phase.
    """
    recommended_skills = []

    if run.phase == "deploy":
        recommended_skills.append("runtime-platform/capabilities/deploy/README.md")
        
        # Only include deploy-skill if not already deployed
        if case.state not in ["env-ready", "testing"]:
            recommended_skills.append("runtime-platform/skills/deploy/deploy-skill.md")

        if run.task_type == "deployment-execution":
            # If deployment failed previously, include failure correction
            if case.deploy_failure_category:
                recommended_skills.append("runtime-platform/playbooks/deploy/failure-correction.md")
            else:
                recommended_skills.append("runtime-platform/playbooks/deploy/deployment-decision.md")
                
    elif run.phase == "validate":
        recommended_skills.append("runtime-platform/capabilities/validate/README.md")
        
        # Include extraction only if materials exist
        if has_source_materials:
            recommended_skills.append("runtime-platform/capabilities/validate/runbook-extraction.md")
            
        if run.task_type == "whitebox-analysis":
            recommended_skills.append("runtime-platform/playbooks/validate/whitebox-analysis.md")
            # Only include validate-skill if active reproduction is needed
            if case.state != "manual-review":
                recommended_skills.append("runtime-platform/skills/validate/validate-skill.md")
        else:
            recommended_skills.append("runtime-platform/playbooks/validate/verification-routing.md")
            recommended_skills.append("runtime-platform/skills/validate/validate-skill.md")
    else:
        recommended_skills = ["runtime-platform/docs/runtime-orchestrator.md"]

    # Deduplicate while preserving order
    seen = set()
    pruned_skills = []
    for skill in recommended_skills:
        if skill not in seen:
            seen.add(skill)
            pruned_skills.append(skill)
            
    return pruned_skills
