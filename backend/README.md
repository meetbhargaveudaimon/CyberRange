# CyberRange backend

FastAPI, SQLAlchemy 2, Alembic and PostgreSQL, managed with [uv](https://docs.astral.sh/uv/).
Python 3.13 or newer is required (uv installs it for you if it is missing).

## Set up from a fresh clone

Run these steps in this order. Steps 3 to 7 run from the `backend/` folder.

### 1. Create your settings file

From the repository root:

```bash
cp .env.example .env
```

Open `.env` and replace both placeholders: `POSTGRES_PASSWORD` and
`JWT_SECRET_KEY` (the file explains how to generate a value). `.env` is ignored
by git and must never be committed or shared.

The settings file is read from the **repository root**, by both the backend and
docker compose.

### 2. Start the database

From the repository root:

```bash
docker compose up -d db
docker compose ps        # wait until the db service shows "healthy"
```

This starts PostgreSQL 17 on `localhost:5432`.

### 3. Install the dependencies

```bash
cd backend
uv sync
```

### 4. Create the tables

```bash
uv run alembic upgrade head
```

Migrations are always run by hand, never automatically.

### 5. Load the learning content

```bash
uv run python -m app.services.seed_all
```

This runs four seeds in order: learning paths, curriculum (courses and
modules), lessons and assessments. It is safe to run again at any time: it
only **adds what is missing** and never edits or deletes anything that already
exists. If you change seed content later, edit the database (or the admin API)
for rows that already exist, because the seeds will not overwrite them.

Each seed can also be run on its own, in the same order:
`seed_learning`, `seed_curriculum`, `seed_lessons`, `seed_assessments`
(for example `uv run python -m app.services.seed_lessons`).

**Only one seed command runs at a time.** The database has no unique
constraints on these tables, so two overlapping runs could both decide a row is
missing and both add it. Every seed command therefore takes a PostgreSQL
advisory lock first (no table and no migration involved). If another seed
command is already running, the second one stops straight away with
"another seed command is already running" and changes nothing; run it again
when the first has finished. The lock is released automatically when the
command ends, including if it crashes. Importing and calling a seed function
from your own code does not take the lock.

### 6. Create the first administrator

```bash
uv run python -m app.services.create_admin --email you@example.com --full-name "Your Name"
```

You are asked for a password twice. It is hidden as you type and is never
written to a file. For scripts you can set the `CYBERRANGE_ADMIN_PASSWORD`
environment variable instead. The password cannot be passed as a command-line
argument, because arguments can be read from shell history and the process list.

The command refuses to run if the email is already registered or if an
administrator already exists. Further administrators are managed through the
admin API by an existing administrator. Two copies started at the same moment
cannot both succeed: a PostgreSQL advisory lock makes the second wait (up to 30
seconds), then see the first administrator and refuse.

### 7. Run the API

```bash
uv run uvicorn app.main:app --reload
```

Check it:

- http://localhost:8000/api/v1/health returns `{"status": "healthy", ...}`
- http://localhost:8000/api/v1/health/database confirms the database connection
- http://localhost:8000/api/v1/learning-paths/ lists the seeded learning paths
- http://localhost:8000/docs shows the interactive API documentation

### 8. Run the frontend (optional)

In another terminal, from the repository root:

```bash
cd frontend
npm ci
npm run dev
```

## Tests

```bash
cd backend
uv run pytest
```

Tests that need no database always run. The database tests delete **every
row** in the application tables, so they run only when **all three** of these
are true, and are reported as skipped (with the reason) otherwise:

1. `POSTGRES_DB` ends in `_test`;
2. the database is on your own machine (`localhost`, `127.0.0.1` or `::1`);
3. you have opted in with `CYBERRANGE_ALLOW_DESTRUCTIVE_TESTS=1`. Exactly `1`:
   `true` or `yes` do not count.

To run them, create a separate test database, migrate it, and set the variables
for that command only:

```bash
docker compose exec db createdb -U cyberrange_user cyberrange_test
POSTGRES_DB=cyberrange_test uv run alembic upgrade head
POSTGRES_DB=cyberrange_test CYBERRANGE_ALLOW_DESTRUCTIVE_TESTS=1 uv run pytest
```

Do not put `CYBERRANGE_ALLOW_DESTRUCTIVE_TESTS=1` in `.env` or in your shell
profile: setting it on the command line each time is the point. Never point the
tests at the `cyberrange` database that holds your real data. Before every
cleanup the tests also check, on the same connection that then deletes, that the
database is migrated to the project's current head (an empty, outdated or
unknown migration state is refused) and ask the server which database it really
is, stopping if the name does not end in `_test`. After each cleanup they check
that every table is empty.

## Troubleshooting

| Symptom | Likely cause |
| --- | --- |
| `Field required` for `POSTGRES_PASSWORD` or `JWT_SECRET_KEY` | `.env` is missing, or is not in the repository root |
| `connection refused` on port 5432 | the database is not running: repeat step 2 |
| `password authentication failed` | `POSTGRES_PASSWORD` was changed after the database volume was first created. The volume keeps the old password: either put the old value back, or remove the volume with `docker compose down -v` (this deletes the database) and start again |
| `Module '...' was not found` when seeding | the curriculum seed has not run: use `seed_all`, which runs everything in order |
| `relation "users" does not exist` | the migrations have not been applied: repeat step 4 |
| "another seed command is already running" | another seed process holds the lock: wait for it to finish and run again |
| "Another administrator is being created" | another `create_admin` run is in progress (or stuck): try again shortly |
| every database test is skipped | check the reason with `uv run pytest -rs`: the database name, the host and `CYBERRANGE_ALLOW_DESTRUCTIVE_TESTS=1` must all be right |
