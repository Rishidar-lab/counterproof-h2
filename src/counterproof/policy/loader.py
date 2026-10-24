"""Load, validate, and hash a risk/verdict policy (spec §6).

The policy's identity is its SEMANTIC hash: ``hash_json`` of the parsed document,
so it is independent of YAML formatting. The verifier reparses the bundled policy
copy and recomputes this same hash.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from counterproof.evidence.hashing import hash_json

TIERS = ("LOW", "MEDIUM", "HIGH")
TIER_ORDER = {"LOW": 0, "MEDIUM": 1, "HIGH": 2}
ON_FAIL = ("REJECT", "HOLD")


class PolicyError(ValueError):
    pass


@dataclass(frozen=True)
class Rule:
    rule_id: str
    tier: str
    patterns: tuple[str, ...]


@dataclass(frozen=True)
class ProcurementReq:
    required: bool
    min_candidates: int
    min_provider_diversity: int


@dataclass(frozen=True)
class LocalCheckCfg:
    required: bool
    on_fail: str


@dataclass(frozen=True)
class PolicyModel:
    name: str
    version: str
    default_tier: str
    rules: tuple[Rule, ...]
    gate_paths: tuple[str, ...]
    procurement: dict[str, ProcurementReq]
    local_checks: dict[str, LocalCheckCfg]
    raw: dict[str, Any]
    semantic_hash: str

    def hashref(self) -> dict[str, str]:
        return {"name": self.name, "version": self.version, "hash": self.semantic_hash}

    def procurement_for(self, tier: str) -> ProcurementReq:
        return self.procurement[tier]


def _require(cond: bool, msg: str) -> None:
    if not cond:
        raise PolicyError(msg)


def load_policy(path: str | Path) -> PolicyModel:
    with open(path, encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)
    _require(isinstance(raw, dict), "policy must be a mapping")

    for key in (
        "name",
        "version",
        "default_tier",
        "rules",
        "gate_paths",
        "procurement",
        "local_checks",
    ):
        _require(key in raw, f"policy missing required key: {key}")
    _require(raw["default_tier"] in TIERS, f"default_tier must be one of {TIERS}")

    rules: list[Rule] = []
    for i, r in enumerate(raw["rules"]):
        _require(isinstance(r, dict), f"rules[{i}] must be a mapping")
        for k in ("rule_id", "tier", "patterns"):
            _require(k in r, f"rules[{i}] missing {k}")
        _require(r["tier"] in TIERS, f"rules[{i}].tier must be one of {TIERS}")
        _require(
            isinstance(r["patterns"], list) and all(isinstance(p, str) for p in r["patterns"]),
            f"rules[{i}].patterns must be a list of strings",
        )
        rules.append(Rule(rule_id=str(r["rule_id"]), tier=r["tier"], patterns=tuple(r["patterns"])))

    gate_paths = raw["gate_paths"]
    _require(
        isinstance(gate_paths, list) and all(isinstance(p, str) for p in gate_paths),
        "gate_paths must be a list of strings",
    )

    procurement: dict[str, ProcurementReq] = {}
    for tier in TIERS:
        _require(tier in raw["procurement"], f"procurement missing tier {tier}")
        pr = raw["procurement"][tier]
        for k in ("required", "min_candidates", "min_provider_diversity"):
            _require(k in pr, f"procurement.{tier} missing {k}")
        procurement[tier] = ProcurementReq(
            required=bool(pr["required"]),
            min_candidates=int(pr["min_candidates"]),
            min_provider_diversity=int(pr["min_provider_diversity"]),
        )

    local_checks: dict[str, LocalCheckCfg] = {}
    for tool, cfg in raw["local_checks"].items():
        for k in ("required", "on_fail"):
            _require(k in cfg, f"local_checks.{tool} missing {k}")
        _require(cfg["on_fail"] in ON_FAIL, f"local_checks.{tool}.on_fail must be one of {ON_FAIL}")
        local_checks[str(tool)] = LocalCheckCfg(
            required=bool(cfg["required"]), on_fail=cfg["on_fail"]
        )

    return PolicyModel(
        name=str(raw["name"]),
        version=str(raw["version"]),
        default_tier=raw["default_tier"],
        rules=tuple(rules),
        gate_paths=tuple(gate_paths),
        procurement=procurement,
        local_checks=local_checks,
        raw=raw,
        semantic_hash=hash_json(raw),
    )
