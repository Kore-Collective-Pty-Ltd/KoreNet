"""KALEF provider adapters (Omega-50 §2, §11, §14–19).

Each adapter declares what the provider *actually* supports — no assumed
capabilities. Proprietary third-party models (OpenAI ChatGPT, M365 Copilot,
GitHub Copilot) cannot be retrained or weight-updated by KoreNet; they
participate through authorised interfaces only (feedback, evaluation
results, federated knowledge where licensed).

Adapter participation contracts:

  provider             feedback  telemetry  knowledge  training  routing
  foundry              yes       yes        yes        where provider permits   yes
  teams                yes (cards)  n/a    n/a        n/a                     n/a
  chatgpt              via MCP tools only  no  federated-only  no             no
  m365copilot          via Copilot Studio/Teams  no  federated-only  no        no
  githubcopilot        engineering signals only  no  repo-scoped   no         no
  general-benjii       yes       yes        governed   provider-dependent     n/a
  jarvis               yes       yes        governed   provider-dependent     n/a
  kpaef (omegaprime)   yes       yes        yes        n/a                     n/a
  mqsga                evidence source  n/a certifacts n/a                    n/a
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import store as storemod


# Declared capability surface per provider — honest, contract-based.
ADAPTERS: Dict[str, Dict[str, Any]] = {
    "foundry": {
        "feedback": True, "telemetry": True, "knowledgeExchange": True,
        "federatedTraining": "conditional",
        "modelRouting": True, "publishesToTeams": True,
        "publishesToM365Copilot": True,
        "note": "Microsoft Foundry agents participate fully; training only "
                "where the model and provider terms permit.",
    },
    "teams": {
        "feedback": True, "telemetry": False, "knowledgeExchange": False,
        "federatedTraining": False, "modelRouting": False,
        "approvals": True, "tabs": True,
        "note": "Operational interface — adaptive cards, tabs, approvals.",
    },
    "chatgpt": {
        "feedback": True, "telemetry": False,
        "knowledgeExchange": "federated-only",
        "federatedTraining": False, "modelRouting": False,
        "note": "Participates through the KoreNet MCP Federation Gateway "
                "tools. KoreNet cannot access private ChatGPT conversations "
                "or retrain OpenAI models.",
    },
    "m365copilot": {
        "feedback": True, "telemetry": False,
        "knowledgeExchange": "federated-only",
        "federatedTraining": False, "modelRouting": False,
        "note": "Operational interface via Copilot Studio connected agents "
                "and Teams publishing.",
    },
    "githubcopilot": {
        "feedback": True, "telemetry": False,
        "knowledgeExchange": "repo-scoped",
        "federatedTraining": False, "modelRouting": False,
        "note": "Engineering participant — PR/policy/CI signals and "
                "repository instructions only.",
    },
    "general-benjii": {
        "feedback": True, "telemetry": True,
        "knowledgeExchange": "governed",
        "federatedTraining": "provider-dependent", "modelRouting": False,
        "note": "Original Global General Benjii retains control of its "
                "external knowledge and memory per its provider arrangements.",
    },
    "jarvis": {
        "feedback": True, "telemetry": True,
        "knowledgeExchange": "governed",
        "federatedTraining": "provider-dependent", "modelRouting": False,
        "note": "External orchestration agent — authorised interfaces only.",
    },
    "kpaef": {
        "feedback": True, "telemetry": True, "knowledgeExchange": True,
        "federatedTraining": False, "modelRouting": False,
        "note": "KoreNet-native durable execution fabric (omegaprime) — "
                "full participation; improvement deployment executor.",
    },
    "mqsga": {
        "feedback": False, "telemetry": False,
        "knowledgeExchange": "certification-artifacts",
        "federatedTraining": False, "modelRouting": False,
        "note": "Certification authority — evidence source, not a learner.",
    },
}


def adapter_catalog() -> Dict[str, Any]:
    return {"adapters": ADAPTERS}


def adapter_for(provider: str) -> Optional[Dict[str, Any]]:
    return ADAPTERS.get(provider)


def participation_for(provider: str) -> Dict[str, Any]:
    a = ADAPTERS.get(provider)
    if a is None:
        return {"provider": provider, "participates": False,
                "reason": "no adapter registered"}
    return {
        "provider": provider,
        "participates": bool(a.get("feedback") or a.get("knowledgeExchange")),
        "capabilities": a,
    }
