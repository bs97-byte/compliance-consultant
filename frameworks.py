"""Framework catalogue, journey steps and task logic.

The framework content is distilled from the GRC skills in ./skills
(MIT, https://github.com/Sushegaad/Claude-Skills-Governance-Risk-and-Compliance).
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).parent
_DATA = json.loads((ROOT / "data" / "frameworks.json").read_text(encoding="utf-8"))

FRAMEWORKS: list[dict] = _DATA["frameworks"]
FW: dict[str, dict] = {f["id"]: f for f in FRAMEWORKS}
CATEGORIES: list[str] = list(dict.fromkeys(f["cat"] for f in FRAMEWORKS))
STEPS: list[dict] = _DATA["steps"]
GENERIC: dict[str, list[str]] = _DATA["generic"]

# Framework id -> skill file in ./skills
SKILL_FILE = {
    "soc2": "soc2", "iso27001": "iso27001", "cis": "cis-controls",
    "cyber-essentials": "cyber-essentials", "nist-csf": "nist-csf",
    "nist-800-53": "nist-800-53", "fedramp": "fedramp", "cmmc": "cmmc",
    "ism": "ism", "nzism": "nzism", "itar": "itar", "ear": "ear",
    "gdpr": "gdpr-compliance", "ccpa": "ccpa", "hipaa": "hipaa-compliance",
    "dpdpa": "dpdpa", "lgpd": "lgpd", "vn-pdpl": "vn-pdpl",
    "iso27701": "iso27701", "dora": "dora", "nis2": "nis2",
    "pci": "pci-compliance", "swift": "swift-csp", "sox": "sox-itgc",
    "tprm": "tprm", "eu-ai-act": "eu-ai-act", "iso42001": "iso42001",
    "nist-ai-rmf": "nist-ai-rmf", "eu-cra": "eu-cra", "tisax": "tisax",
    "tsa": "tsa-compliance", "csrd": "csrd", "saudi": "saudi-arabia-grc",
    "uae": "uae-grc", "wcag": "wcag", "section-508": "section-508",
}

STATUS_LABEL = {
    "none": "Requested",
    "pending": "In review",
    "approved": "Approved",
    "changes": "Changes requested",
}


def fw_name(fid: str | None) -> str:
    if fid == "claude":
        return "Tailored by your consultant"
    if not fid:
        return "All frameworks"
    return FW.get(fid, {}).get("n", fid)


@lru_cache(maxsize=64)
def skill_text(fid: str) -> str:
    """The playbook (SKILL.md) for a framework, without YAML front matter."""
    name = SKILL_FILE.get(fid)
    if not name:
        return ""
    p = ROOT / "skills" / f"{name}.md"
    if not p.exists():
        return ""
    txt = p.read_text(encoding="utf-8")
    return re.sub(r"\A---\n.*?\n---\n", "", txt, flags=re.S).strip()


def tasks(eng: dict, step_key: str) -> list[dict]:
    """All tasks for a step: generic, per framework, then tailored ones."""
    out: list[dict] = []
    fws = [f for f in eng.get("frameworks", []) if f in FW]

    def add(items, fw, src):
        for i, label in enumerate(items or []):
            tid = f"ai-{step_key}-{i}" if src == "ai" else f"{step_key}-{fw or 'g'}-{i}"
            out.append({"id": tid, "label": str(label), "fw": fw, "src": src})

    if step_key in GENERIC:
        add(GENERIC[step_key], None, "base")
    for fid in fws:
        f = FW[fid]
        items = {
            "scope": f["scope"],
            "gap": [f["gap"]],
            "implement": f["controls"],
            "evidence": f["evidence"],
            "audit": f["cert"],
        }.get(step_key)
        if items:
            add(items, fid, "base")
    ai_tasks = ((eng.get("ai") or {}).get("tasks") or {}).get(step_key)
    if isinstance(ai_tasks, list):
        add(ai_tasks, "claude", "ai")
    return out


def latest_evidence(evidence: list[dict], eng_id: str, req_id: str) -> dict | None:
    rows = [v for v in evidence if v["eng"] == eng_id and v["req"] == req_id]
    return max(rows, key=lambda v: v["at"]) if rows else None


def step_progress(eng: dict, step_key: str, evidence: list[dict]) -> tuple[int, int]:
    ts = tasks(eng, step_key)
    done = 0
    for t in ts:
        if step_key == "evidence":
            v = latest_evidence(evidence, eng["id"], t["id"])
            done += bool(v and v["status"] == "approved")
        else:
            done += bool((eng.get("done") or {}).get(t["id"]))
    return done, len(ts)


def overall(eng: dict, evidence: list[dict]) -> tuple[int, int]:
    d = t = 0
    for s in STEPS:
        a, b = step_progress(eng, s["k"], evidence)
        d += a
        t += b
    return d, t
