"""Optional AI consultant powered by the Claude API.

Turned on when ANTHROPIC_API_KEY is set in Streamlit secrets (or the environment).
"""
from __future__ import annotations

import json
import os
from typing import Iterator

import anthropic

from frameworks import FRAMEWORKS, FW, fw_name, skill_text

DEFAULT_MODEL = "claude-opus-5-5"
FALLBACK_BETA = "server-side-fallback-2026-07-01"

PERSONA = (
    "You are a pragmatic senior GRC consultant guiding a client from a problem "
    "statement to a passed audit. Be concrete and specific to the client's "
    "frameworks, systems and deadline. Cite article, clause, rule or control IDs "
    "where they help. Never invent legal requirements; if something depends on "
    "facts you do not have, say what you would need to know."
)


class ConsultantError(Exception):
    pass


def _secret(name: str) -> str | None:
    try:
        import streamlit as st
        if name in st.secrets:
            return str(st.secrets[name])
    except Exception:  # no secrets.toml, or not running under Streamlit
        pass
    return os.environ.get(name)


def available() -> bool:
    return bool(_secret("ANTHROPIC_API_KEY"))


def model() -> str:
    return _secret("ANTHROPIC_MODEL") or DEFAULT_MODEL


def _client() -> anthropic.Anthropic:
    key = _secret("ANTHROPIC_API_KEY")
    if not key:
        raise ConsultantError("Add ANTHROPIC_API_KEY to the app's secrets to turn on the consultant.")
    kw = {"api_key": key, "max_retries": 2, "timeout": 300}
    base = _secret("ANTHROPIC_BASE_URL")
    if base:
        kw["base_url"] = base
    return anthropic.Anthropic(**kw)


def _system(framework_ids: list[str]) -> list[dict]:
    """Persona plus the playbook for each selected framework (prompt-cached)."""
    books = []
    for fid in framework_ids:
        txt = skill_text(fid)
        if txt:
            books.append(f'<playbook framework="{fw_name(fid)}">\n{txt}\n</playbook>')
    blocks = [{"type": "text", "text": PERSONA}]
    if books:
        blocks.append({
            "type": "text",
            "text": "Reference playbooks for the client's frameworks:\n\n" + "\n\n".join(books),
            "cache_control": {"type": "ephemeral"},
        })
    return blocks


def _friendly(e: Exception) -> ConsultantError:
    if isinstance(e, anthropic.AuthenticationError):
        return ConsultantError("The API key was rejected. Check ANTHROPIC_API_KEY in the app's secrets.")
    if isinstance(e, anthropic.PermissionDeniedError):
        return ConsultantError("This API key cannot use the configured model.")
    if isinstance(e, anthropic.NotFoundError):
        return ConsultantError(f"Model {model()} was not found. Set ANTHROPIC_MODEL in secrets.")
    if isinstance(e, anthropic.RateLimitError):
        return ConsultantError("Too many requests right now. Wait a minute and try again.")
    if isinstance(e, anthropic.APIStatusError):
        return ConsultantError(f"The Claude API returned an error ({e.status_code}). Try again.")
    if isinstance(e, anthropic.APIConnectionError):
        return ConsultantError("Could not reach the Claude API. Check the network and try again.")
    return ConsultantError(str(e))


def _create(**params):
    """messages.create with server-side refusal fallbacks; retried without them if rejected."""
    c = _client()
    try:
        try:
            return c.beta.messages.create(betas=[FALLBACK_BETA], fallbacks="default", **params)
        except anthropic.BadRequestError as e:
            if "fallback" not in str(e).lower():
                raise
            return c.messages.create(**params)
    except anthropic.APIError as e:
        raise _friendly(e) from e


def _json_call(system, prompt: str, schema: dict, effort: str, max_tokens: int = 16000) -> dict:
    r = _create(
        model=model(),
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": prompt}],
        output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
    )
    if r.stop_reason == "refusal":
        raise ConsultantError("The consultant declined this request. Try rephrasing it.")
    if r.stop_reason == "max_tokens":
        raise ConsultantError("The answer was cut off. Try again.")
    text = next((b.text for b in r.content if b.type == "text"), "")
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise ConsultantError("The consultant returned an unreadable answer. Try again.") from e


def _str_list(n: int) -> dict:
    return {"type": "array", "items": {"type": "string"}, "description": f"At most {n} items"}


def suggest_frameworks(problem: str) -> list[str]:
    catalogue = ", ".join(f'{f["id"]} ({f["n"]})' for f in FRAMEWORKS)
    schema = {
        "type": "object",
        "properties": {"ids": {"type": "array", "items": {"type": "string", "enum": [f["id"] for f in FRAMEWORKS]}}},
        "required": ["ids"],
        "additionalProperties": False,
    }
    out = _json_call(
        [{"type": "text", "text": PERSONA}],
        f'Client problem statement:\n"""{problem}"""\n\nPick the frameworks that apply from this '
        f"catalogue (id and name): {catalogue}.\nReturn the ids, most important first, at most 6. "
        "Only include a framework if the statement gives a reason it applies.",
        schema, effort="low", max_tokens=4000,
    )
    return [i for i in out.get("ids", []) if i in FW][:6]


def tailor_plan(problem: str, framework_ids: list[str]) -> dict:
    schema = {
        "type": "object",
        "properties": {
            "summary": {"type": "string", "description": "2 to 3 sentences: your read and the fastest credible path"},
            "priorities": _str_list(5),
            "overlaps": _str_list(4),
            "tasks": {
                "type": "object",
                "properties": {k: _str_list(n) for k, n in
                               [("scope", 3), ("gap", 3), ("remediation", 4), ("implement", 4), ("evidence", 4), ("audit", 2)]},
                "required": ["scope", "gap", "remediation", "implement", "evidence", "audit"],
                "additionalProperties": False,
            },
        },
        "required": ["summary", "priorities", "overlaps", "tasks"],
        "additionalProperties": False,
    }
    names = ", ".join(fw_name(f) for f in framework_ids)
    out = _json_call(
        _system(framework_ids),
        f'Client problem statement:\n"""{problem}"""\nSelected frameworks: {names}.\n\n'
        "Give your read of their situation. priorities: 3 to 5 short priorities. overlaps: 2 to 4 "
        "controls or artefacts that satisfy several of the selected frameworks at once, naming them "
        "(empty if only one framework). tasks: short imperative lines under 15 words, specific to this "
        "client's systems, deadline and drivers, never repeating generic framework steps. evidence "
        "tasks are documents the client can upload as proof.",
        schema, effort="medium",
    )
    clip = lambda a, n: [str(x)[:180] for x in (a or []) if str(x).strip()][:n]
    t = out.get("tasks") or {}
    return {
        "summary": str(out.get("summary", ""))[:800],
        "priorities": clip(out.get("priorities"), 5),
        "overlaps": clip(out.get("overlaps"), 4),
        "tasks": {k: clip(t.get(k), n) for k, n in
                  [("scope", 3), ("gap", 3), ("remediation", 4), ("implement", 4), ("evidence", 4), ("audit", 2)]},
    }


def ask(eng: dict, step_name: str, checklist: list[str], question: str) -> Iterator[str]:
    """Stream an answer to a question about one journey step."""
    prompt = (
        f'Client problem statement:\n"""{eng.get("problem", "")}"""\n'
        f"Frameworks: {', '.join(fw_name(f) for f in eng.get('frameworks', []))}.\n"
        f'They are on the journey step "{step_name}". Its checklist:\n'
        + "\n".join(f"- {c}" for c in checklist)
        + f"\n\nQuestion: {question}\n\nAnswer in under 200 words, concrete and specific to their frameworks."
    )
    params = dict(
        model=model(),
        max_tokens=16000,
        system=_system(eng.get("frameworks", [])),
        messages=[{"role": "user", "content": prompt}],
        output_config={"effort": "medium"},
    )
    c = _client()
    try:
        try:
            stream = c.beta.messages.stream(betas=[FALLBACK_BETA], fallbacks="default", **params)
            mgr = stream.__enter__()
        except anthropic.BadRequestError as e:
            if "fallback" not in str(e).lower():
                raise
            stream = c.messages.stream(**params)
            mgr = stream.__enter__()
        try:
            yield from mgr.text_stream
            final = mgr.get_final_message()
            if final.stop_reason == "refusal":
                yield "\n\n_The consultant declined to answer this. Try rephrasing the question._"
        finally:
            stream.__exit__(None, None, None)
    except anthropic.APIError as e:
        raise _friendly(e) from e
