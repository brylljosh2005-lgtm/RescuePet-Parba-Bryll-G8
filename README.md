# Rescue Pet

Django account application for the Rescue Pet community animal rescue project. Phase 1 implements registration, login/logout, role-based dashboards, and profile management only.

## Requirements

- Python 3.12 or later
- Supabase PostgreSQL
- Django
- psycopg
- dj-database-url
- python-dotenv

## Setup on Windows

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Open `.env` and set `SECRET_KEY` and `DATABASE_URL`. Then run:

```powershell
python manage.py makemigrations
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open <http://127.0.0.1:8000/>.

Use Django administration at <http://127.0.0.1:8000/admin/> to assign the **Rescuer** role to an authorized account. Public registration always creates a Community Member.

## Test

```powershell
python manage.py test
```

Do not commit `.env` or database credentials.
