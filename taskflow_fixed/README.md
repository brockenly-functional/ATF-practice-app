# TaskFlow — Multi-User To-Do List Web App

## What Was Built
TaskFlow is a responsive, multi-user to-do list web application built for the ATF Warm Up Exercise.

### Core Features
- **Authentication:** Email/password sign-up, login, logout, persistent sessions across page refreshes, route protection for signed-out visitors, and clear validation errors for empty fields, wrong credentials, and duplicate accounts.
- **Lists:** Create, rename, and delete lists (with a confirmation modal), showing open item counts per list.
- **Items:** Add, inline-edit, toggle done/open (completed items are struck through and moved to the bottom), and delete items.
- **Stretch Features:** Filter items by All / Open / Done and one-click "Clear completed".
- **Security & Data Isolation:** Hashed passwords (`werkzeug.security`), CSRF protection (`Flask-WTF`), `HttpOnly`/`SameSite`/`Secure` cookies, environment-based secrets, and server-side ownership checks on every list and item query so users can never view or modify another user's data.

## Live Demo & Test Account
- **Live URL:** `https://<your-app-name>.onrender.com`  <!-- 👈 REPLACE with your real Render URL -->
- **Test Account Email:** `judge@example.com`
- **Test Account Password:** `JudgePass123!`

## Tech Stack & Hosting
- **Backend:** Python 3, Flask, Flask-SQLAlchemy, Flask-Login, Flask-WTF, Gunicorn
- **Frontend:** Server-rendered Jinja2 templates, semantic HTML5, responsive CSS3, minimal vanilla JS
- **Database:** PostgreSQL (Neon) in production; SQLite for zero-config local development
- **Hosting:** Render Web Service (public HTTPS)

## Local Setup
1. Clone the repository:

    git clone https://github.com/<your-username>/<your-repo>.git   # 👈 REPLACE with your real repository URL
    cd <your-repo>

2. Create and activate a virtual environment:

    python -m venv .venv
    # Windows:
    .venv\Scripts\activate
    # macOS/Linux:
    source .venv/bin/activate

3. Install dependencies:

    pip install -r requirements.txt

4. Copy `.env.example` to `.env` (optional locally; defaults to SQLite):

    cp .env.example .env

5. Seed the sample test account (optional):

    python seed.py

6. Run the app:

    python app.py

   Open `http://127.0.0.1:5000` in your browser.

## Deployment (Render + Neon, free tier)
1. **Database (Neon):** create a free project at https://neon.com and copy its connection string (it starts with `postgresql://` and ends with `?sslmode=require`).
2. **Push the code** to GitHub (or GitLab).
3. **Web service (Render):** New → Web Service → connect the repository and choose the **Free** plan, then set:
   - **Build command:** `pip install -r requirements.txt`
   - **Start command:** `gunicorn app:app`
   - **Environment variables:**
     - `SECRET_KEY` – a long random string (generate one with `python -c "import secrets; print(secrets.token_hex(32))"`)
     - `DATABASE_URL` – the Neon connection string from step 1
4. **Create the test account on the live database.** From your own machine (with the dependencies installed), run once:

    # macOS/Linux
    DATABASE_URL="<your-neon-connection-string>" python seed.py
    # Windows PowerShell
    $env:DATABASE_URL="<your-neon-connection-string>"; python seed.py

   This creates `judge@example.com` with one list containing a mix of open and done items.
5. Open the Render URL, log in with the test account, and confirm it works.

Do not use Render's own free Postgres: it expires after 30 days. Never commit `.env` or the real `DATABASE_URL`; both are kept out of the repository.

## Known Issues & Limitations
- **Cold start on free tier:** Render's free web service sleeps after 15 minutes without traffic, so the first request after a quiet period can take about a minute to wake the server. Neon's free database also pauses after 5 minutes of inactivity, which adds a brief delay to the first database request. Open the site once before testing to warm it up.
- **No password reset flow:** Password reset by email is not implemented in this version.
