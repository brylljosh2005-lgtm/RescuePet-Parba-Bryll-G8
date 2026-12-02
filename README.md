# Rescue Pet

Rescue Pet is a Django full-stack community animal rescue and adoption coordination application. It uses Django Authentication, Django templates, and Supabase PostgreSQL. This phase implements account management and F-03 Animal Report Management.

## Requirements

- Python 3.12 or later
- Supabase PostgreSQL
- Django
- psycopg
- dj-database-url
- python-dotenv
- Pillow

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

## Animal Report Management

Authenticated Community Members can create, view, edit, and cancel their own animal reports. A report contains an animal category, optional breed or appearance, condition, description, barangay, location detail, and one to five JPG, PNG, or WebP photos (maximum 5 MB each).

The application automatically creates exactly one rescue case with the `Reported` status when a report is submitted. A Community Member may edit or cancel a report only while that case remains `Reported`. Ownership and role checks are enforced in Django views and database queries.

The pilot lookup migration preloads:

- Animal categories: Dog, Cat, Other
- Placeholder barangays: three clearly labeled `Barangay Placeholder` entries until the real pilot barangays are added
- Case statuses: Reported, Rescued, Fostered, Adopted

Uploaded images are stored under `media/animal_reports/` in the local Django media directory. Update the media storage backend and environment configuration when moving files to Supabase Storage. Database records and photo relationships remain in PostgreSQL.

## Supabase PostgreSQL

Set `DATABASE_URL` to the Supabase PostgreSQL connection string, for example:

```text
postgresql://postgres.PROJECT_REF:DATABASE_PASSWORD@POOLER_HOST:5432/postgres
```

Do not commit `.env`. The settings use PostgreSQL only; the project does not define or require a SQLite database.

After updating `.env`, apply migrations and run the server:

```powershell
venv\Scripts\python.exe manage.py migrate
venv\Scripts\python.exe manage.py runserver
```

Open <http://127.0.0.1:8000/reports/> after logging in as a Community Member.

## Git Branching Strategy

- `main` is stable and must not receive direct commits.
- `develop` integrates completed work before release.
- `feature/animal-report-backend` contains models, migrations, forms, and report views.
- `feature/animal-report-frontend` contains templates, navigation, styling, and frontend integration.
- Merge feature branches into `develop` through pull requests.
- Merge tested `develop` work into `main` through a pull request.

## Running tests

Run the test suite from the repository root with the virtual environment active and a valid `DATABASE_URL` configured in `.env`:

```powershell
python manage.py test
```

On Windows, you can invoke the virtual-environment interpreter directly:

```powershell
.\venv\Scripts\python.exe manage.py test
```

Django creates a PostgreSQL test database, so the configured database user must be allowed to create databases. If the test database already exists and you want to reuse it, run `python manage.py test --keepdb`.

Do not commit `.env` or database credentials.
