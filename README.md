# Your Compliance Consultant (Streamlit)

From problem statement to a passed audit, one framework or many.

- Write a problem statement and pick from **36 frameworks** (SOC 2, ISO 27001, GDPR, India DPDPA, HIPAA, PCI DSS, DORA, NIS2, EU AI Act and more).
- Follow a **7-step journey**: problem statement, scope, gap assessment, remediation plan, controls, evidence, audit and go-live.
- Track progress on a **donut** and per-step bars.
- **Upload evidence** against each request. Every upload lands in the **🔔 bell** for review, where a consultant approves it or requests changes. Evidence counts only once approved.
- Read each framework's **playbook** in the app.
- Optional **AI consultant** (Claude API): suggests frameworks, tailors the plan to your statement, and answers questions about each step, grounded in the playbooks.
- Comes with a fictional demo engagement, **Saffron Lane Retail (DPDPA)**, with 13 sample evidence files, so you can see a finished journey straight away.

## Run it locally

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run streamlit_app.py
```

To turn on the AI consultant locally, copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and put your key in it. That file is git-ignored; never commit it.

## Deploy on Streamlit Community Cloud

1. Push this folder to a GitHub repository (it can be private).
2. Go to https://share.streamlit.io, sign in with GitHub, and click **Create app** then **Deploy a public app from GitHub**.
3. Pick the repository, branch `main`, and main file `streamlit_app.py`. Under **Advanced settings**, choose Python 3.12.
4. Optional: in **Advanced settings > Secrets**, paste:
   ```toml
   ANTHROPIC_API_KEY = "sk-ant-..."
   ```
5. Click **Deploy**.

## Things to know

- **Roles.** Use the sidebar switch to act as the Client (uploads evidence) or the Consultant (reviews from the bell). There are no logins: anyone with the link can use the app, so share the link only with people you trust, or make the app private in its Community Cloud settings.
- **Storage.** Data lives in a SQLite file (`data/app.db`). Community Cloud can wipe it when the app restarts or sleeps, so use **Download backup** in the sidebar and **Restore** after a reset. For lasting storage, point the app at a hosted database.
- **AI costs.** The consultant calls `claude-opus-5-5` by default, with server-side refusal fallbacks turned on. Set `ANTHROPIC_MODEL` in secrets to change it.

## Credits

Framework playbooks in `skills/` come from [Claude Skills for Governance, Risk and Compliance](https://github.com/Sushegaad/Claude-Skills-Governance-Risk-and-Compliance) by Hemant Naik, MIT licence (see `skills/LICENSE`). Saffron Lane Retail and all its documents are fictional.
