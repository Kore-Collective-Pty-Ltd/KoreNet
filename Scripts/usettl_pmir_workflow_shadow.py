"""Offline PMIR workflow ordering diagnostic; no events are issued or authenticated.

A sequence match demonstrates ordering only. It cannot authorize a release,
prove backing, or establish bank posting, credit or finality.
"""

STAGES = (
    "RESERVATION",
    "PROVISIONAL_POST_INTERNAL",
    "PRE_ACK_INTERNAL",
    "PMIR_DLT_SETTLEMENT",
    "PRE_RELEASE_ACK",
    "RELEASE",
    "BANK_POSTING",
    "BENEFICIARY_CREDIT",
    "FINALITY_RECONCILIATION",
    "VISIBILITY",
)


def inspect_order(events):
    if not isinstance(events, (list, tuple)):
        raise ValueError("events must be a sequence")
    accepted = []
    error = None
    for event in events:
        if len(accepted) == len(STAGES) or event != STAGES[len(accepted)]:
            error = "DUPLICATE_OR_OUT_OF_ORDER"
            break
        accepted.append(event)
    return {
        "mode": "SHADOW_ONLY",
        "sequenceStatus": (
            "INVALID"
            if error
            else ("ORDER_MATCH" if len(accepted) == len(STAGES) else "INCOMPLETE")
        ),
        "matchedStages": accepted,
        "nextExpected": STAGES[len(accepted)] if len(accepted) < len(STAGES) else None,
        "error": error,
        "releaseAuthorized": False,
        "bankAckVerified": False,
        "beneficiaryCreditVerified": False,
        "finalityVerified": False,
        "visibilityVerified": False,
        "requiresIndependentEvidence": True,
    }
