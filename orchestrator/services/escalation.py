from __future__ import annotations

import logging

from .. import config
from ..models.result import ResultModel
from ..models.run import RunModel

logger = logging.getLogger(__name__)



# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def is_blackbox_validation(run: RunModel) -> bool:
    return run.phase == "validate" and run.task_type == "blackbox-verification"


def is_whitebox_validation(run: RunModel) -> bool:
    return run.phase == "validate" and run.task_type == "whitebox-analysis"


def is_deploy_phase(run: RunModel) -> bool:
    return run.phase == "deploy"


# ---------------------------------------------------------------------------
# Deploy failure classification
#
# Categories (set by agent in result.deploy_failure_category):
#   env-failure                   — Docker/network/toolchain; retry may help
#   strategy-failure              — wrong entrypoint/compose; retry with different strategy
#   precondition-not-met          — required module/config absent; human needed
#   unrecoverable                 — fundamental issue; no valid entrypoint or broken upstream
#   target-mismatch               — wrong deploy subject; candidate targets exist, can retarget
#   needs-harness-selection       — library/framework repo; must select harness before deploy
#   recoverable-stopped-deployment — service was deployed but is currently stopped; can recover
# ---------------------------------------------------------------------------

DEPLOY_RETRY_CATEGORIES = {"env-failure", "strategy-failure"}
DEPLOY_SKIP_RETRY_CATEGORIES = {"unrecoverable", "precondition-not-met"}
DEPLOY_RETARGET_CATEGORIES = {"target-mismatch", "needs-harness-selection"}
DEPLOY_RECOVER_CATEGORIES = {"recoverable-stopped-deployment"}


def deploy_should_retry(run: RunModel, result: ResultModel) -> bool:
    """Return True if deploy failure is recoverable and retry budget remains."""
    if result.status == "succeeded":
        return False
    if result.deploy_failure_category in DEPLOY_SKIP_RETRY_CATEGORIES:
        return False
    # retarget/recover paths handle their own continuations — skip generic retry
    if result.deploy_failure_category in DEPLOY_RETARGET_CATEGORIES | DEPLOY_RECOVER_CATEGORIES:
        return False
    return run.retry_count < config.DEPLOY_RETRY_LIMIT


def deploy_should_retarget(result: ResultModel) -> bool:
    """Return True when the deploy subject was wrong but candidate targets exist.

    The caller is expected to keep the case in ``triaged`` and schedule a fresh
    deploy run so the agent can pick a better target.
    """
    return (
        result.deploy_failure_category in DEPLOY_RETARGET_CATEGORIES
        or result.suggested_next_action == "select_deploy_target"
    )


def deploy_should_recover(result: ResultModel) -> bool:
    """Return True when the deployment is stopped-but-recoverable.

    This signals that Docker (or equivalent) assets already exist and the agent
    should attempt a recovery action rather than a fresh deployment.
    """
    return (
        result.deploy_failure_category in DEPLOY_RECOVER_CATEGORIES
        or result.suggested_next_action == "recover_deployment"
    )


def deploy_should_park(run: RunModel, result: ResultModel) -> bool:
    """
    Park only for hard-terminal failures:
    - precondition-not-met: environment cannot be built, human intervention needed
    - retry budget exhausted on env/strategy failures

    target-mismatch and recoverable-stopped-deployment are NOT parked here;
    they are handled by deploy_should_retarget / deploy_should_recover.
    """
    if result.deploy_failure_category == "precondition-not-met":
        return True
    if result.deploy_failure_category in DEPLOY_RETRY_CATEGORIES:
        return run.retry_count >= config.DEPLOY_RETRY_LIMIT
    return False


def deploy_should_reject(run: RunModel, result: ResultModel) -> bool:
    """Reject when the failure is structurally unrecoverable."""
    return result.deploy_failure_category == "unrecoverable"


def deploy_should_switch_strategy(result: ResultModel) -> bool:
    return (
        result.deploy_failure_category == "strategy-failure"
        or result.suggested_next_action == "switch_deploy_strategy"
    )


# ---------------------------------------------------------------------------
# Validate escalation
# ---------------------------------------------------------------------------

def should_escalate_to_whitebox(run: RunModel, result: ResultModel) -> bool:
    """
    Escalate to whitebox when:
    - agent explicitly requests it, OR
    - blackbox retry budget is exhausted on a non-conclusive result
    """
    if result.suggested_next_action == "escalate_to_whitebox":
        return True
    return (
        is_blackbox_validation(run)
        and result.status in {"failed", "inconclusive", "blocked"}
        and run.retry_count >= config.BLACKBOX_RETRY_LIMIT
    )


def should_request_manual_review(run: RunModel, result: ResultModel) -> bool:
    """
    Request manual review from whitebox when:
    - agent explicitly requests it, OR
    - whitebox retry budget is exhausted without a clear verdict
    """
    if not is_whitebox_validation(run):
        return False
    if result.suggested_next_action == "request_manual_review":
        return True
    return (
        result.status in {"failed", "inconclusive", "blocked"}
        and run.retry_count >= config.WHITEBOX_RETRY_LIMIT
    )


def should_park_case(run: RunModel, result: ResultModel) -> bool:
    """
    Park the case when:
    - agent explicitly parks it, OR
    - verdict is 'inconclusive' with no escalation path remaining
    """
    if result.suggested_next_action == "park_case":
        return True
    # If verdict is inconclusive after whitebox, park rather than loop
    if is_whitebox_validation(run) and result.verdict == "inconclusive":
        return True
    return False


def should_confirm_whitebox(run: RunModel, result: ResultModel) -> bool:
    return (
        is_whitebox_validation(run)
        and result.status == "succeeded"
        and result.suggested_next_action == "terminate_case"
    )


def should_reject_whitebox(run: RunModel, result: ResultModel) -> bool:
    return (
        is_whitebox_validation(run)
        and result.status in {"failed", "inconclusive", "blocked"}
        and result.verdict == "rejected"
        and result.suggested_next_action == "terminate_case"
    )


# ---------------------------------------------------------------------------
# Phase 3: Defense-bypass / class-load-penetration signals
#
# In library/deserialization vulnerability contexts (e.g. Fastjson, Log4j),
# full end-of-chain command execution may be blocked by:
#   - High-JDK SecurityManager (JDK 17+)
#   - Missing JNDI callback endpoint
#   - Runtime Classloader restrictions
#
# However, successfully triggering a THIRD-PARTY class load or gadget chain
# instantiation proves the defense perimeter (checkAutoType, etc.) was pierced.
# This is sufficient for verdict=confirmed at the "execution boundary" level.
# ---------------------------------------------------------------------------

# Signals that indicate the defense perimeter was successfully breached.
# These appear in ClassNotFoundException messages, JVM logs, or agent findings.
CLASS_LOAD_BYPASS_SIGNALS: frozenset[str] = frozenset({
    # Java class-not-found during JNDI/gadget-chain triggering
    "classnotfoundexception",
    "noclassdeffounderror",
    # JVM class-load trace markers
    "[loaded",
    "[loading",
    "class loaded:",
    # Gadget chain execution markers
    "gadget chain executed",
    "gadget triggered",
    # Bean / reflection instantiation
    "newinstance",
    "instantiationexception",
    # JNDI resolution (proves the lookup was attempted)
    "jndi lookup triggered",
    "ldap lookup",
    "rmi lookup",
    # Fastjson-specific: autoType bypass confirmation
    "autotype is not support",    # checkAutoType fired AFTER class was partially resolved
    "autotype support",
    "checkautoype",
    # Common gadget chain class names
    "com.sun.rowset.jdbcrowsetimpl",
    "org.apache.commons.collections",
    "org.springframework.beans",
    "groovy.lang.groovyshell",
})


def has_class_load_bypass(result: ResultModel) -> bool:
    """
    Detect defense-bypass by scanning:
    1. result.bypass_signals (explicit agent annotation)
    2. result.findings text (free-form observation logs)
    3. result.failure_reason (sometimes the JVM exception message)

    Returns True if any known bypass signal is found (case-insensitive).
    """
    # Explicit structured signals from agent
    if result.bypass_signals:
        for sig in result.bypass_signals:
            if any(known in sig.lower() for known in CLASS_LOAD_BYPASS_SIGNALS):
                return True
        # bypass_signals present but none matched known signal patterns.
        # Log a warning — do NOT auto-accept arbitrary strings as bypass evidence.
        logger.warning(
            "has_class_load_bypass: bypass_signals present but no known signal matched: %s",
            result.bypass_signals,
        )
        return False

    # Scan findings text
    for finding in result.findings:
        text = " ".join(str(v) for v in finding.values()).lower()
        if any(sig in text for sig in CLASS_LOAD_BYPASS_SIGNALS):
            return True

    # Scan failure_reason (JVM errors sometimes land here)
    reason_lower = result.failure_reason.lower()
    if any(sig in reason_lower for sig in CLASS_LOAD_BYPASS_SIGNALS):
        return True

    return False


def should_confirm_bypass(run: RunModel, result: ResultModel) -> bool:
    """
    Phase 3 verdict rule: defense-perimeter breach is sufficient for confirmed.

    Conditions:
    - Validation phase (blackbox or whitebox)
    - Defense-bypass signal detected (class load, gadget trigger, etc.)
    - Agent has NOT explicitly rejected the claim

    This allows confirmed verdict even when:
    - status is "failed" (e.g. full RCE blocked by JDK)
    - No HTTP callback was received
    - End-of-chain exploitation was prevented by runtime mitigations
    """
    if run.phase != "validate":
        return False
    if result.verdict == "rejected":
        return False
    if result.suggested_next_action in {"park_case", "request_manual_review"}:
        return False
    return has_class_load_bypass(result)


def verdict_from_result(result: ResultModel) -> str:
    """
    Prefer the explicit verdict field from the agent.
    Phase 3 addition: any bypass_signal elevates verdict to confirmed.
    Fall back to inferring from status if blank.
    """
    # Explicit agent verdict always wins
    if result.verdict in {"confirmed", "likely", "inconclusive", "rejected"}:
        return result.verdict

    # Phase 3: bypass signals are sufficient for confirmed even without full RCE
    if result.has_bypass_signals():
        return "confirmed"

    if result.status == "succeeded":
        return "likely"
    if result.status in {"failed", "blocked"}:
        return "inconclusive"
    return "inconclusive"

