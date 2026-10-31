"""Telegraph intent facts used by the coordination layer.

Kept deliberately small and separate: the mapping from a live Telegraph intent to
a commercial mission, plus the "narrowest honest intent" preference order with the
reason recorded. No protocol logic lives here.
"""

from __future__ import annotations

#: Mission of the hackathon entry. Model Economy = machine demand tied to verified
#: correctness; Counterproof is "the coding agent that buys the answer".
MISSION = "Model Economy"

MISSION_BY_INTENT: dict[str, str] = {
    "SECURITY_REVIEW_GENERAL": MISSION,
    "CODE_REVIEW_GENERAL": MISSION,
    "CODE_PATCH_VERIFY_GENERAL": MISSION,
    "REGRESSION_VERIFY_GENERAL": MISSION,
    "VULNERABILITY_TRIAGE_GENERAL": MISSION,
}

#: Why the order is "narrowest honest first". Recorded so the choice is auditable.
INTENT_NOTES: dict[str, str] = {
    "SECURITY_REVIEW_GENERAL": (
        "primary: the shipped target change removes an authorization guard, and this "
        "intent's input contract accepts the local artifact ('code or configuration')"
    ),
    "CODE_REVIEW_GENERAL": "fallback: free-form code review, same input shape",
    "CODE_PATCH_VERIFY_GENERAL": (
        "fallback: narrowest semantics but several live providers are GitHub/CI readers, "
        "so a purely local repository needs its objects mirrored"
    ),
}


def mission_for_intent(intent: str) -> str:
    return MISSION_BY_INTENT.get(intent, MISSION)
