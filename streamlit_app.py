"""Your Compliance Consultant: from problem statement to a passed audit."""
from __future__ import annotations

import html
import time

import plotly.graph_objects as go
import streamlit as st

import consultant
import store
from frameworks import (CATEGORIES, FRAMEWORKS, FW, STATUS_LABEL, STEPS, fw_name,
                        latest_evidence, overall, skill_text, step_progress, tasks)

st.set_page_config(page_title="Your Compliance Consultant", page_icon="🧭", layout="wide")

ACC, OK, WARN, TRACK = "#c8371e", "#2d7a4c", "#a86a00", "#d6d1c9"
MAX_UPLOAD_MB = 20

st.markdown(f"""
<style>
.block-container {{padding-top: 2rem; max-width: 1240px;}}
h1.ycc {{font-size: clamp(28px, 4vw, 44px); font-weight: 800; letter-spacing: -.02em; margin: 0; line-height: 1.05;}}
.ycc-sub {{color: #5d5850; margin: 4px 0 0;}}
.pill {{display:inline-block; font-size:13px; font-weight:700; border-radius:20px; padding:2px 10px; white-space:nowrap;}}
.pill.none {{background:#ece9e4; color:#5d5850;}}
.pill.pending {{background:#f3e5c7; color:{WARN};}}
.pill.approved {{background:#d5e9dc; color:{OK};}}
.pill.changes {{background:#f6d9d3; color:{ACC};}}
.chip {{display:inline-block; background:#f3f1ed; border:1px solid #cfcac2; border-radius:20px; padding:2px 10px; font-size:14px; font-weight:600; margin:0 6px 6px 0;}}
.tag {{font-size:11px; font-weight:700; border-radius:4px; padding:1px 6px; margin-left:6px; background:{ACC}; color:#fff; vertical-align:1px;}}
.sbar {{display:flex; gap:4px; margin-top:6px;}}
.seg {{flex:1; min-width:0;}}
.seg .tr {{height:14px; background:{TRACK}; border-radius:3px; overflow:hidden;}}
.seg .fl {{height:100%; background:{ACC};}}
.seg.done .fl {{background:{OK};}}
.seg.cur .tr {{outline:2px solid #121110; outline-offset:2px;}}
.seg .lb {{font-size:12px; margin-top:6px; line-height:1.25;}}
.seg .lb b {{display:block;}}
.seg .lb span {{color:#5d5850;}}
.stats {{display:flex; gap:28px; flex-wrap:wrap; margin-top:14px;}}
.stat b {{font-size:24px; display:block; line-height:1.1;}}
.stat span {{font-size:13px; color:#5d5850;}}
.etitle {{font-size: clamp(20px, 2.4vw, 28px); font-weight:700; letter-spacing:-.015em; margin:0 0 6px; line-height:1.15;}}
.ai {{background:#f3f1ed; border-left:4px solid {ACC}; border-radius:0 8px 8px 0; padding:12px 16px; margin:10px 0;}}
.ai ul {{margin:6px 0 0; padding-left:20px;}}
.fwh {{font-size:14px; font-weight:700; margin:16px 0 2px;}}
.fwh::before {{content:""; display:inline-block; width:10px; height:10px; background:{ACC}; border-radius:2px; margin-right:8px;}}
.meta {{font-size:13px; color:#5d5850; overflow-wrap:anywhere;}}
@media (max-width: 720px) {{ .seg .lb b, .seg .lb span {{display:none;}} }}
</style>
""", unsafe_allow_html=True)

esc = html.escape


# ---------- state ----------
store.init()  # cheap: creates tables and seeds the demo only on a fresh database

ss = st.session_state
ss.setdefault("view", None)          # "intake" | "journey"
ss.setdefault("cur", None)
ss.setdefault("step", 0)
ss.setdefault("sel", [])
ss.setdefault("upn", {})             # uploader key counters
ss.setdefault("answers", {})
ss.setdefault("flash", None)

engs = store.list_engagements()
evidence = store.list_evidence()
if ss.cur not in {e["id"] for e in engs}:
    ss.cur = engs[-1]["id"] if engs else None
if ss.view is None or (ss.view == "journey" and not ss.cur):
    ss.view = "journey" if ss.cur else "intake"
ss.setdefault("seen_pending", {v["id"] for v in evidence if v["status"] == "pending"})


def flash(msg: str):
    ss.flash = msg


if ss.flash:
    st.toast(ss.flash)
    ss.flash = None


def ago(ms: int | None) -> str:
    if not ms:
        return ""
    s = time.time() - ms / 1000
    if s < 0:
        return time.strftime("%d %b %Y", time.localtime(ms / 1000))
    if s < 60:
        return "just now"
    if s < 3600:
        return f"{int(s // 60)} min ago"
    if s < 86400:
        return f"{int(s // 3600)} h ago"
    if s < 86400 * 30:
        return f"{int(s // 86400)} d ago"
    return time.strftime("%d %b %Y", time.localtime(ms / 1000))


def pill(status: str) -> str:
    return f'<span class="pill {status}">{STATUS_LABEL[status]}</span>'


# ---------- sidebar ----------
with st.sidebar:
    st.subheader("Workspace")
    if "role" not in ss:  # the role is kept in the link (?as=consultant) so it survives a reload
        ss.role = "Consultant" if st.query_params.get("as") == "consultant" else "Client"
    role = st.radio(
        "You are working as", ["Client", "Consultant"], key="role", horizontal=True,
        help="Clients upload evidence. Consultants review it from the bell. "
             "Tip: share a link ending in ?as=consultant with your reviewer.",
    )
    if st.query_params.get("as", "client") != role.lower():
        st.query_params["as"] = role.lower()
    if engs:
        ids = [e["id"] for e in engs]
        titles = {e["id"]: e["title"] or "Untitled engagement" for e in engs}
        pick = st.selectbox("Engagement", ids, index=ids.index(ss.cur) if ss.cur in ids else 0,
                            format_func=lambda i: titles[i])
        if pick != ss.cur:
            ss.cur, ss.view, ss.step = pick, "journey", 0
            st.rerun()
        if ss.view == "journey" and st.button("New engagement", width="stretch"):
            ss.view, ss.sel = "intake", []
            st.rerun()

    st.divider()
    st.subheader("AI consultant")
    if consultant.available():
        st.success(f"On, using {consultant.model()}", icon="✨")
    else:
        st.info("Off. Add ANTHROPIC_API_KEY in the app's secrets to get tailored plans, "
                "framework suggestions and answers to questions.", icon="💡")

    st.divider()
    st.subheader("Backup")
    st.caption("Community Cloud can reset the app's storage when it restarts. "
               "Download a backup now and then, and restore it after a reset.")
    st.download_button("Download backup", store.export_db(), file_name="compliance-consultant-backup.db",
                       mime="application/octet-stream", width="stretch")
    with st.expander("Restore or reset"):
        up = st.file_uploader("Restore from a backup file", type=["db"], key="restore")
        if up is not None and st.button("Restore this backup", type="primary"):
            try:
                store.import_db(up.getvalue())
                ss.cur, ss.view = None, None
                flash("Backup restored.")
                st.rerun()
            except ValueError as e:
                st.error(str(e))
        if st.button("Reload the Saffron Lane demo"):
            store.seed_demo()
            ss.cur, ss.view, ss.step = "saffron-dpdpa", "journey", 0
            flash("Demo engagement reloaded.")
            st.rerun()


# ---------- bell ----------
def bell():
    pending = [v for v in evidence if v["status"] == "pending"]
    eng_title = {e["id"]: e["title"] for e in engs}
    label = f"🔔 {len(pending)}" if pending else "🔔"
    with st.popover(label, help="Evidence notifications", width="stretch"):
        st.markdown("**Evidence notifications**")
        t1, t2 = st.tabs([f"To review ({len(pending)})", f"All activity ({len(evidence)})"])
        with t1:
            if not pending:
                st.caption("Nothing waiting. Uploaded evidence appears here for review.")
            for v in sorted(pending, key=lambda x: -x["at"]):
                bell_item(v, eng_title, review=True)
        with t2:
            if not evidence:
                st.caption("No evidence uploaded yet.")
            for v in sorted(evidence, key=lambda x: -x["at"])[:60]:
                bell_item(v, eng_title, review=False)


def bell_item(v: dict, eng_title: dict, review: bool):
    with st.container(border=True):
        st.markdown(f"**{esc(v['label'])}**  \n"
                    f"<span class='meta'>{esc(fw_name(v['fw']))} · {esc(eng_title.get(v['eng'], 'Engagement'))}<br>"
                    f"{esc(v['name'])} · from {esc(v['by'] or 'client')} · {ago(v['at'])}</span>",
                    unsafe_allow_html=True)
        data = store.evidence_file(v["id"])
        k = ("r" if review else "a") + v["id"]
        if data:
            st.download_button("Open file", data, file_name=v["name"], mime=v["type"] or None,
                               key="dl" + k)
        if review and v["status"] == "pending":
            if role != "Consultant":
                st.caption("Switch to Consultant in the sidebar to review this.")
                return
            note = st.text_input("What needs changing?", key="note" + k, placeholder="Optional for approval")
            if st.button("Approve", key="ap" + k, type="primary", width="stretch"):
                store.review_evidence(v["id"], "approved", note, "Consultant")
                flash("Evidence approved.")
                st.rerun()
            if st.button("Request changes", key="ch" + k, width="stretch"):
                if not note.strip():
                    st.warning("Say what needs changing first.")
                else:
                    store.review_evidence(v["id"], "changes", note, "Consultant")
                    flash("Changes requested.")
                    st.rerun()
        elif not review:
            extra = f" <span class='meta'>“{esc(v['note'])}”</span>" if v.get("note") else ""
            st.markdown(pill(v["status"]) + extra, unsafe_allow_html=True)


@st.fragment(run_every="20s")
def watch_new_evidence():
    """Pick up evidence uploaded in other sessions and refresh the bell."""
    now = {v["id"] for v in store.list_evidence() if v["status"] == "pending"}
    new = now - ss.seen_pending
    ss.seen_pending = now
    if new:
        flash(f"{len(new)} new evidence item{'s' if len(new) > 1 else ''} to review.")
        st.rerun(scope="app")


hc1, hc2 = st.columns([6, 1], vertical_alignment="bottom")
with hc1:
    st.markdown('<h1 class="ycc">Your Compliance Consultant</h1>'
                '<p class="ycc-sub">From problem statement to a passed audit, one framework or many.</p>',
                unsafe_allow_html=True)
with hc2:
    bell()
watch_new_evidence()
st.markdown("<hr style='border:0;border-top:3px solid #121110;margin:12px 0 20px'>", unsafe_allow_html=True)


# ---------- intake ----------
def intake():
    left, right = st.columns([1.25, 1], gap="large")
    with left:
        with st.container(border=True):
            st.subheader("Start an engagement")
            st.caption("Tell the consultant what you are trying to achieve. It builds a step-by-step "
                       "journey for every framework you pick.")
            title = st.text_input("Engagement name", placeholder="e.g. SOC 2 and ISO 27001 for enterprise sales")
            problem = st.text_area(
                "Problem statement", height=180,
                help="What you want to achieve, who is asking for it, what you have today, and your deadline.",
                placeholder="We are a 60-person B2B SaaS company. Two enterprise prospects in the EU require "
                            "SOC 2 Type 2 and evidence of DORA alignment before signing. We have an informal "
                            "security policy, Okta SSO and AWS, but no risk register. We need to be audit-ready by Q3.",
            )
            ids = [f["id"] for c in CATEGORIES for f in FRAMEWORKS if f["cat"] == c]
            if "sel_add" in ss:  # suggestions are applied before the widget exists
                ss.sel = list(ss.sel) + [i for i in ss.pop("sel_add") if i not in ss.sel]
            st.multiselect(
                f"Compliance frameworks ({len(FRAMEWORKS)} available)", ids, key="sel",
                format_func=lambda i: f"{FW[i]['n']}  ·  {FW[i]['cat']}",
                placeholder="Search, e.g. SOC, privacy, AI, DPDPA, HIPAA",
            )
            if consultant.available():
                if st.button("Suggest frameworks from my statement"):
                    if not problem.strip():
                        st.warning("Write your problem statement first.")
                    else:
                        try:
                            with st.spinner("Thinking…"):
                                got = consultant.suggest_frameworks(problem)
                            added = [i for i in got if i not in ss.sel]
                            ss.sel_add = added
                            flash(f"Added {len(added)} suggested framework{'s' if len(added) != 1 else ''}."
                                  if added else "No new frameworks to add.")
                            st.rerun()
                        except consultant.ConsultantError as e:
                            st.error(str(e))
            b1, b2 = st.columns([1, 1])
            if b1.button("Start the journey", type="primary", width="stretch"):
                if not problem.strip():
                    st.error("Add a problem statement so the consultant knows what you want to achieve.")
                elif not ss.sel:
                    st.error("Pick at least one framework.")
                else:
                    fws = list(ss.sel)
                    eid = store.create_engagement(title.strip() or " + ".join(fw_name(f) for f in fws),
                                                  problem.strip(), fws)
                    ss.cur, ss.view, ss.step = eid, "journey", 0
                    del ss["sel"]
                    flash("Journey created. Start with step 1.")
                    st.rerun()
            if engs and b2.button("Back to my engagement", width="stretch"):
                ss.view = "journey"
                st.rerun()
    with right:
        with st.container(border=True):
            st.subheader("Your journey")
            st.caption("Seven stations. Progress fills as tasks are ticked and evidence is approved.")
            for i, s in enumerate(STEPS, 1):
                st.markdown(f"**{i}. {s['n']}**  \n<span class='meta'>{esc(s['d'])}</span>",
                            unsafe_allow_html=True)


# ---------- journey ----------
def donut(eng) -> go.Figure:
    labels, values, colors, hover = [], [], [], []
    share, gap = 100 / len(STEPS), 0.9
    for i, s in enumerate(STEPS):
        d, t = step_progress(eng, s["k"], evidence)
        f = d / t if t else 0
        body = share - gap
        name = f"{i + 1}. {s['n']}"
        tip = f"{name}<br>{d} of {t} done"
        for part, col in ((body * f, OK if f >= 1 else ACC), (body * (1 - f), TRACK), (gap, "rgba(0,0,0,0)")):
            labels.append(f"{name} {len(labels)}")
            values.append(max(part, 0.0001))
            colors.append(col)
            hover.append(tip if col != "rgba(0,0,0,0)" else "")
    d, t = overall(eng, evidence)
    pct = round(100 * d / t) if t else 0
    fig = go.Figure(go.Pie(
        labels=labels, values=values, hole=0.68, sort=False, direction="clockwise", rotation=0,
        marker=dict(colors=colors, line=dict(width=0)), textinfo="none",
        customdata=hover, hovertemplate="%{customdata}<extra></extra>", showlegend=False,
    ))
    fig.update_layout(
        margin=dict(l=0, r=0, t=0, b=0), height=220, paper_bgcolor="rgba(0,0,0,0)",
        annotations=[dict(text=f"<b style='font-size:40px'>{pct}%</b><br><span style='font-size:12px;color:#5d5850'>"
                                f"{d} of {t} done</span>", showarrow=False, font=dict(color="#121110"))],
    )
    return fig


def progress_header(eng):
    c1, c2 = st.columns([1, 3], gap="large", vertical_alignment="center")
    with c1:
        st.plotly_chart(donut(eng), width="stretch", config={"displayModeBar": False},
                        key=f"donut-{eng['id']}")
    with c2:
        chips = "".join(f"<span class='chip'>{esc(fw_name(f))}</span>" for f in eng["frameworks"])
        segs = []
        for i, s in enumerate(STEPS):
            d, t = step_progress(eng, s["k"], evidence)
            f = d / t if t else 0
            cls = "seg" + (" done" if t and f >= 1 else "") + (" cur" if i == ss.step else "")
            segs.append(f"<div class='{cls}' title='{esc(s['n'])}: {d} of {t}'><div class='tr'>"
                        f"<div class='fl' style='width:{f * 100:.1f}%'></div></div>"
                        f"<div class='lb'><b>{i + 1}. {esc(s['n'])}</b><span>{d}/{t}</span></div></div>")
        now = next((s["n"] for s in STEPS if (lambda p: p[0] < p[1])(step_progress(eng, s["k"], evidence))), "Done")
        mine = [v for v in evidence if v["eng"] == eng["id"]]
        pend = sum(v["status"] == "pending" for v in mine)
        ev_done, ev_t = step_progress(eng, "evidence", evidence)
        st.markdown(
            f"<p class='etitle'>{esc(eng['title'] or 'Untitled engagement')}</p><div>{chips}</div>"
            f"<div class='sbar'>{''.join(segs)}</div>"
            f"<div class='stats'><div class='stat'><b>{esc(now)}</b><span>Current station</span></div>"
            f"<div class='stat'><b>{ev_done}/{ev_t}</b><span>Evidence approved</span></div>"
            f"<div class='stat'><b style='color:{WARN if pend else 'inherit'}'>{pend}</b>"
            f"<span>Waiting for review</span></div></div>",
            unsafe_allow_html=True,
        )


def toggle_task(eid: str, tid: str, key: str):
    eng = store.get_engagement(eid)
    done = dict(eng["done"] or {})
    if ss[key]:
        done[tid] = True
    else:
        done.pop(tid, None)
    store.update_engagement(eid, done=done)


def save_upload(eng_id: str, t: dict, key: str, counter_key: str):
    f = ss.get(key)
    if f is None:
        return
    data = f.getvalue()
    if len(data) > MAX_UPLOAD_MB * 1024 * 1024:
        flash(f"That file is over {MAX_UPLOAD_MB} MB.")
        return
    store.add_evidence(eng_id, t["id"], t["fw"], t["label"], f.name, data, f.type or "",
                       by=ss.get("role", "Client"))
    ss.upn[counter_key] = ss.upn.get(counter_key, 0) + 1   # fresh uploader next run
    flash("Uploaded. Sent to the bell for review.")


def task_row(eng, t):
    key = f"cb-{eng['id']}-{t['id']}"
    ss[key] = bool((eng["done"] or {}).get(t["id"]))
    label = t["label"] + ("  :red-background[Tailored]" if t["src"] == "ai" else "")
    st.checkbox(label, key=key, on_change=toggle_task, args=(eng["id"], t["id"], key))


def evidence_row(eng, t):
    v = latest_evidence(evidence, eng["id"], t["id"])
    status = v["status"] if v else "none"
    with st.container(border=True):
        c1, c2 = st.columns([3, 2], vertical_alignment="center")
        tag = "<span class='tag'>Tailored</span>" if t["src"] == "ai" else ""
        if v:
            meta = f"{esc(v['name'])} · uploaded {ago(v['at'])}"
            if v.get("note") and status in ("changes", "approved"):
                meta += f" · “{esc(v['note'])}”"
        else:
            meta = "Not uploaded yet"
        c1.markdown(f"{esc(t['label'])}{tag}<br><span class='meta'>{meta}</span>", unsafe_allow_html=True)
        with c2:
            st.markdown(pill(status), unsafe_allow_html=True)
            if v:
                data = store.evidence_file(v["id"])
                if data:
                    st.download_button("Download", data, file_name=v["name"], mime=v["type"] or None,
                                       key=f"edl-{v['id']}")
        if status != "approved":
            ck = f"{eng['id']}:{t['id']}"
            key = f"up-{ck}-{ss.upn.get(ck, 0)}"
            st.file_uploader(
                "Replace file" if v else "Upload evidence", key=key, label_visibility="collapsed",
                on_change=save_upload, args=(eng["id"], t, key, ck),
                help=f"PDF, image, spreadsheet or document, up to {MAX_UPLOAD_MB} MB.",
            )


def detail(eng):
    s = STEPS[ss.step]
    ts = tasks(eng, s["k"])
    d, t = step_progress(eng, s["k"], evidence)
    h1, h2 = st.columns([4, 1], vertical_alignment="center")
    h1.subheader(f"{ss.step + 1}. {s['n']}")
    h1.caption(s["d"])
    h2.markdown(f"<span class='pill {'approved' if t and d >= t else 'none'}'>{d} of {t} complete</span>",
                unsafe_allow_html=True)

    ai = eng.get("ai") or {}
    if s["k"] == "problem":
        ps = st.text_area("Problem statement", value=eng["problem"] or "", height=160, key=f"ps-{eng['id']}")
        b1, b2 = st.columns([1, 2])
        if b1.button("Save statement"):
            store.update_engagement(eng["id"], problem=ps.strip())
            flash("Statement saved.")
            st.rerun()
        if consultant.available():
            if b2.button(("Re-tailor" if ai.get("summary") else "Tailor") + " the plan to my statement",
                         type="primary"):
                try:
                    with st.spinner("Your consultant is reading the statement and the framework playbooks…"):
                        plan = consultant.tailor_plan(ps.strip(), eng["frameworks"])
                    plan["notes"] = ai.get("notes") or {}
                    plan["at"] = int(time.time() * 1000)
                    store.update_engagement(eng["id"], ai=plan, problem=ps.strip())
                    flash("Plan tailored to your statement.")
                    st.rerun()
                except consultant.ConsultantError as e:
                    st.error(str(e))
        if ai.get("summary"):
            pr = "".join(f"<li>{esc(x)}</li>" for x in ai.get("priorities") or [])
            ov = "".join(f"<li>{esc(x)}</li>" for x in ai.get("overlaps") or [])
            st.markdown(
                f"<div class='ai'><b>Consultant's read</b><p style='margin:4px 0 0'>{esc(ai['summary'])}</p>"
                + (f"<b style='display:block;margin-top:10px'>Priorities</b><ul>{pr}</ul>" if pr else "")
                + (f"<b style='display:block;margin-top:10px'>Do once, satisfy several</b><ul>{ov}</ul>" if ov else "")
                + "<p class='meta' style='margin:8px 0 0'>Tailored tasks were added to the relevant steps.</p></div>",
                unsafe_allow_html=True)

    notes = (ai.get("notes") or {}).get(s["k"])
    if notes:
        st.markdown("<div class='ai'><b>Consultant's notes</b><ul>"
                    + "".join(f"<li>{esc(x)}</li>" for x in notes) + "</ul></div>", unsafe_allow_html=True)

    groups: dict[str, list] = {}
    for tk in ts:
        groups.setdefault(tk["fw"] or "", []).append(tk)
    for g, items in groups.items():
        st.markdown(f"<div class='fwh'>{esc(fw_name(g or None))}</div>", unsafe_allow_html=True)
        for tk in items:
            (evidence_row if s["k"] == "evidence" else task_row)(eng, tk)
    if not ts:
        st.caption("No tasks for this step.")
    if s["k"] == "evidence" and ss.get("role") == "Consultant":
        st.caption("Uploads made here go to the bell. Reviews count once approved.")

    n1, n2 = st.columns(2)
    if ss.step > 0 and n1.button(f"← {STEPS[ss.step - 1]['n']}", width="stretch"):
        ss.step -= 1
        st.rerun()
    if ss.step < len(STEPS) - 1 and n2.button(f"{STEPS[ss.step + 1]['n']} →", width="stretch"):
        ss.step += 1
        st.rerun()

    with st.expander("Framework playbooks"):
        for fid in eng["frameworks"]:
            txt = skill_text(fid)
            if txt:
                st.markdown(f"#### {fw_name(fid)}")
                st.markdown(txt)

    if consultant.available():
        st.divider()
        akey = f"{eng['id']}:{ss.step}"
        with st.form(f"ask-{akey}", clear_on_submit=False, border=False):
            q = st.text_input("Ask the consultant about this step",
                              placeholder="e.g. What does a good access review look like?")
            sent = st.form_submit_button("Ask", type="primary")
        if sent and q.strip():
            try:
                out = st.write_stream(consultant.ask(eng, s["n"], [x["label"] for x in ts], q.strip()))
                ss.answers[akey] = out if isinstance(out, str) else "".join(map(str, out))
            except consultant.ConsultantError as e:
                st.error(str(e))
        elif ss.answers.get(akey):
            st.markdown(ss.answers[akey])


def journey():
    eng = store.get_engagement(ss.cur)
    if not eng:
        ss.view = "intake"
        st.rerun()
    with st.container(border=True):
        progress_header(eng)
    nav, body = st.columns([1, 3], gap="large")
    with nav:
        with st.container(border=True):
            for i, s in enumerate(STEPS):
                d, t = step_progress(eng, s["k"], evidence)
                mark = "✓" if t and d >= t else str(i + 1)
                if st.button(f"{mark}  {s['n']}  ·  {d}/{t}", key=f"nav-{i}", width="stretch",
                             type="primary" if i == ss.step else "secondary"):
                    ss.step = i
                    st.rerun()
    with body:
        with st.container(border=True):
            detail(eng)


if ss.view == "intake":
    intake()
else:
    journey()
