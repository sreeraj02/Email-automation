# Django + Celery Automatic Post-Login Email Notification

Schedules an email notification 1 hour (`3600` seconds) after a successful login without blocking the login API response.

## Project Structure

```text
myproject/
├── .env
├── .env.example
├── manage.py
├── requirements.txt
├── myproject/
│   ├── __init__.py
│   ├── celery.py
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
└── notifications/
    ├── admin.py
    ├── models.py
    ├── serializers.py
    ├── tasks.py
    ├── tests.py
    └── views.py
```

## Running Locally

### 1. Start Redis (Broker)
Using Docker:
```powershell
docker run -d --name redis-broker -p 6379:6379 redis:7-alpine
```

### 2. Apply Migrations
From `myproject/`:
```powershell
..\.venv\Scripts\python.exe manage.py migrate
```

### 3. Start Celery Worker (Terminal 1)
On Windows, Celery requires `--pool=solo`:
```powershell
cd myproject
..\.venv\Scripts\celery.exe -A myproject worker -l info --pool=solo
```

### 4. Start Django Server (Terminal 2)
```powershell
cd myproject
..\.venv\Scripts\python.exe manage.py runserver
```

## API Endpoints

- `POST /api/register/` — Create a user (`username`, `email`, `password`).
- `POST /api/login/` — Authenticate user, create `LoginNotification`, schedule Celery task (`countdown=3600`), and respond immediately.
- `GET /api/login-notifications/` — Authenticated endpoint returning only the logged-in user's notifications (`Authorization: Token <token>` or session cookie).

## Quick 30-Second Local Test

In `myproject/.env`, temporarily set:
```env
LOGIN_NOTIFICATION_COUNTDOWN=30
```
Restart the Django server and Celery worker, log in via `POST /api/login/`, watch the Celery terminal print the console email after 30 seconds, verify `is_sent: true` in `GET /api/login-notifications/`, then change `LOGIN_NOTIFICATION_COUNTDOWN` back to `3600`.

## Switching to Real SMTP Email

Update `myproject/.env`:
```env
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=your-app-password
DEFAULT_FROM_EMAIL=your-email@gmail.com
```
