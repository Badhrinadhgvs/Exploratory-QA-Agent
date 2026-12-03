"""Deterministic pre-execution browser action policy enforcement."""

from dataclasses import dataclass
from urllib.parse import urlparse

from exploratory_qa_agent.schemas import Policy


@dataclass(frozen=True)
class Action:
    kind: str
    target: str
    selector: str | None = None


@dataclass(frozen=True)
class SafetyDecision:
    allowed: bool
    reason: str


class SafetyFilter:
    """Denies by default: planners propose only navigation and safe UI actions."""

    SAFE_KINDS = frozenset({"navigate", "click", "fill", "select", "press"})

    def evaluate(self, policy: Policy, action: Action) -> SafetyDecision:
        if action.kind not in self.SAFE_KINDS:
            return SafetyDecision(False, "action_kind_not_allowed")
        haystack = f"{action.kind} {action.target} {action.selector or ''}".lower()
        if any(term.lower() in haystack for term in policy.prohibited_actions):
            return SafetyDecision(False, "prohibited_action")
        if action.kind != "navigate":
            return SafetyDecision(True, "allowed")
        parsed = urlparse(action.target)
        if parsed.scheme not in {"http", "https"} or parsed.hostname not in policy.allowed_domains:
            return SafetyDecision(False, "unauthorized_domain")
        path = parsed.path or "/"
        if any(path.startswith(route) for route in policy.denied_routes):
            return SafetyDecision(False, "denied_route")
        if not any(path.startswith(route) for route in policy.allowed_routes):
            return SafetyDecision(False, "route_outside_allowlist")
        return SafetyDecision(True, "allowed")
