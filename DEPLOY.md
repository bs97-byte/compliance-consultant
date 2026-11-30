# Put "Your Compliance Consultant" online (about 10 minutes)

You need a free GitHub account and a free Streamlit Community Cloud account (you sign in to Streamlit with GitHub).

## Part 1: put the code on GitHub

1. Unzip `compliance-consultant.zip`. You get a folder called `compliance-consultant`.
2. **Show hidden files**, because the folder contains `.streamlit` and `.gitignore`:
   - Mac (Finder): press `Cmd + Shift + .`
   - Windows (File Explorer): View > Show > Hidden items
3. Go to https://github.com/new
   - Repository name: `compliance-consultant`
   - Choose **Private** (Streamlit can deploy private repos) or Public
   - Leave "Add a README" unticked, then click **Create repository**.
4. On the empty repo page, click the link **uploading an existing file**.
5. Open the `compliance-consultant` folder, select **everything inside it** (11 items: 8 files plus the folders `.streamlit`, `data` and `skills`; 64 files in all, under GitHub's 100-file upload limit), and drag them onto the GitHub page. Wait until every file is listed.
   - Drag the *contents*, not the folder itself, so `streamlit_app.py` ends up at the top level of the repo.
6. Click **Commit changes**.
7. Check: the repo's front page should show `streamlit_app.py`, `requirements.txt`, and folders `.streamlit`, `data`, `skills`.

## Part 2: deploy on Streamlit Community Cloud

1. Go to https://share.streamlit.io and click **Continue with GitHub**. Allow Streamlit to see your repositories (tick private repos if you made it private).
2. Click **Create app**, then **Deploy a public app from GitHub** (this wording means "from a GitHub repo"; you can restrict who sees it later).
3. Fill in:
   - Repository: `<your-github-name>/compliance-consultant`
   - Branch: `main`
   - Main file path: `streamlit_app.py`
   - App URL: pick a name, e.g. `your-compliance-consultant`
4. Click **Advanced settings**:
   - Python version: **3.12**
   - Secrets (optional, turns on the AI consultant). Paste one line with your own key from https://console.anthropic.com:
     ```
     ANTHROPIC_API_KEY = "sk-ant-..."
     ```
   - Click **Save**.
5. Click **Deploy**. The first build takes 2 to 4 minutes. The app opens on the Saffron Lane demo engagement at 100%.

## Part 3: try it

- Click **New engagement** in the sidebar, write a problem statement, pick frameworks (or click **Suggest frameworks** if the AI is on), and click **Start the journey**.
- Go to **6. Evidence** and upload a file. It shows "In review" and the bell shows 1.
- In the sidebar, switch **You are working as** to **Consultant**, open the 🔔, and approve or request changes.
- Tip: send your reviewer the app link with `?as=consultant` on the end so it opens in Consultant mode.

## Good to know

- **Who can use it:** there is no login. In Streamlit, open the app's **Share** button to make it private and invite people by email.
- **Saving your work:** Community Cloud can wipe the app's data when it restarts or sleeps after a few days without visits. Use **Download backup** in the sidebar regularly, and **Restore or reset > Restore** after a wipe.
- **Adding or changing the API key later:** app menu (⋮) > **Settings** > **Secrets**. Never put the key in a file in GitHub.
- **Updating the app:** edit or upload changed files in GitHub; Streamlit redeploys automatically.
