# VERUM

## Team

- Yeva Yefimova
- Anastasiia Dziuba

VERUM is a university web programming project that teaches people to recognize phishing. Visitors can read articles, take quizzes, and inspect suspicious URLs. Companies can manage employee accounts, run local learning exercises, and review training activity and risk scores.

## Features and access

- **Visitors** can browse the academy, take public quizzes, and check URLs. Quiz results are calculated on the server and are not stored.
- **Employees** can classify fictional messages in the Mode B training inbox, earn points and badges, and view their results.
- **Company administrators** can manage their own employees and run Mode A. Mode A displays inert examples in the app for fictional `@test.local` accounts. Explicit local demo actions record a simulated view or report. The first action counts, and a first report awards 20 points. The app does not deliver simulation email or request credentials through training messages.
- **Platform administrators** use Django Admin to manage learning content and block companies. Django Admin uses a separate login session.

Risk Score weights Mode A at 70% and Mode B at 30% when both scores are available for an employee. When only one mode has data, that score is used on its own. The company view shows the mean of available employee scores and their coverage. This is a teaching metric.

The URL checker never opens the submitted site. Its optional Safe Browsing integration sends the URL to the provider only when explicitly selected and configured. Leave the optional key empty for a fully local demo.

## Local setup

Use Python 3.12. On a fresh Windows checkout, run in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

If the virtual environment and `.env` already exist, reuse them and skip their creation. Set `SECRET_KEY` in `.env` to a unique, randomly generated value and keep the file private. Never commit `.env` or `db.sqlite3`.

```powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

The first seed prompts for local passwords for the company admin, the platform admin, and the training employee. The command adds missing articles, quizzes, training messages, and campaign templates. Reruns preserve existing records and passwords. On databases seeded by the earlier version, the existing training employee is also marked eligible for Mode A.

## Demo walkthrough

1. At `http://127.0.0.1:8000/`, open an academy article and take a quiz. Try a fictional address in the URL checker with external checking off.
2. Sign in at `/login/` as `company-admin@test.local`. Create a campaign including `training-employee@test.local` and two other fictional employees. Start it, use the local view action for the training employee, use the report action for a second employee, and leave the third untouched.
3. In Analytics, check the campaign counts and the training employee’s Mode A risk. Sign out and sign in as `training-employee@test.local`. Complete the inbox and open My Results.
4. Sign back in as the company admin. Analytics now shows both mode scores and the combined risk for the same employee.
5. Sign in directly at `/admin/` as `platform-admin@test.local`. Block the demo company, confirm its access is rejected, then unblock it if the demo will be repeated.

## Checks and tests

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py test
```

Django runs tests on a separate test database. External URL checker calls in tests are mocked.

If Node.js 20 or later is already available, run the separate browser-script regression tests with:

```powershell
node --test tests/frontend.test.mjs
```
