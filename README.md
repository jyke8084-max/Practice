# JobTracker

Flask web application for vacancy discovery, applications, employer review, messaging and an AI assistant.

## Requirements
- Python 3.12+
- PostgreSQL 14+

## Windows setup
1. Install Python and PostgreSQL. Create a database named `jobtracker`.
2. Copy `.env.example` to `.env` and edit database credentials. Set a random `SECRET_KEY`.
3. Create and activate a virtual environment:
   ```powershell
   python -m venv venv
   venv\Scripts\activate
   ```
4. Install packages: `pip install -r requirements.txt`
5. Apply migrations: `flask --app app db upgrade`
6. Start: `python app.py`
7. Open `http://127.0.0.1:5000`.

## Optional integrations
- Email is suppressed by default (`MAIL_SUPPRESS_SEND=true`). To send real messages, configure Mail credentials and set this to `false`.
- AI helper requires `OPENROUTER_API_KEY`. Without a key, core application functions remain available.

## Migration management
- Apply: `flask --app app db upgrade`
- Create a migration after model changes: `flask --app app db migrate -m "describe changes"`
- Review generated migration before applying it.

## REST API
- `GET /api/vacancies` — public list of open vacancies
- `GET /api/me` — authenticated current-user details
- `GET /api/applications` — authenticated applications filtered by role
- `GET /health/` — service health

## Security notes
Do not commit `.env`, credentials, database dumps or private tokens. Use a random secret key and keep `DEBUG=false` in production. Password reset links are one-time and expire after one hour.
