# ShopScope local setup

This guide takes a fresh copy of the repository to a local development environment on Windows. It covers PostgreSQL, the Python backends, the frontend, environment files, database migrations, and the combined `npm run start:all` command.

## What runs locally

The combined development command starts three processes:

| Process label | Project | Local address |
| --- | --- | --- |
| `web` | Vite frontend | `http://localhost:5173` |
| `api` | Sales operations backend | `http://localhost:8000` |
| `ai` | Agentic backend | `http://localhost:8010` |

The catalog/procurement backend is a separate project and is not started by `npm run start:all`. Its dependencies, configuration, database migrations, and run command must be set up separately when you need that service.

## 1. Install the prerequisites

Install these tools before setting up the repository:

- **Git** to clone the repository.
- **Node.js with npm** to install and run the Vite frontend. Use a current Node.js LTS release.
- **Python 3.12 or newer** for the database-backed Python services.
- **uv** to manage the Python project environments and dependencies.
- **PostgreSQL** for the operational backend databases.
- **Google AI Studio API key** for live Gemini requests from the agentic backend. The AI service requires its own server-side key; do not put it in the frontend environment.

After installing the tools, open a new PowerShell window so the updated `PATH` is loaded. Confirm the commands are available:

```powershell
git --version
node --version
npm --version
python --version
uv --version
psql --version
```

If `python` or `psql` is not recognized, add its installation directory to `PATH` or reopen the installer and enable the option to add it to `PATH`.

## 2. Get the repository

Clone the repository using its Git URL, then enter the checkout directory:

```powershell
git clone <repository-url> integration
cd integration
```

If you already copied or cloned the repository, open PowerShell in the folder that contains `README.md`, `arslan-frontend`, and the backend directories. The commands below assume that folder is the repository root.

## 3. Install PostgreSQL and create databases

Install PostgreSQL using the official Windows installer. During installation, keep the default local port `5432` unless you have a reason to use another port, and choose a password for the `postgres` database user. Remember the password: both database-backed backend projects use it in their local connection strings.

Make sure the PostgreSQL service is running. You can manage the service from Windows Services (look for the PostgreSQL service) or through the PostgreSQL installation's Stack Builder/SQL Shell tools.

Create the two local databases used by the backend projects. Open SQL Shell (`psql`) or run `psql -U postgres` in PowerShell, enter the password, then run:

```sql
CREATE DATABASE shopscope;
CREATE DATABASE shopscope_test;
```

The application database is `shopscope`. The separate `shopscope_test` database is configured for backend tests so test setup can use a dedicated database. Do not point the test database URL at a database containing data you care about.

To leave the SQL prompt, enter `\q`.

## 4. Configure and prepare the sales operations backend

The combined start command expects the sales operations backend environment to exist at `haris-sales-operations-backend/.venv`. From the repository root, prepare its environment and dependencies:

```powershell
cd haris-sales-operations-backend
Copy-Item .env.example .env
uv sync --all-groups
```

Edit `haris-sales-operations-backend/.env` and replace the placeholder password in both database URLs with the PostgreSQL password you selected. The example file has these settings:

```dotenv
DATABASE_URL=postgresql+asyncpg://postgres:YOUR_PASSWORD@localhost:5432/shopscope
TEST_DATABASE_URL=postgresql+asyncpg://postgres:YOUR_PASSWORD@localhost:5432/shopscope_test
JWT_SECRET=replace-with-a-long-random-secret
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

Keep the same local PostgreSQL username, password, and port in both URLs, but retain the separate `shopscope` and `shopscope_test` database names. Replace the JWT secret with a long random local value. If your database password contains URL-reserved characters such as `@`, `:`, `/`, `#`, or `%`, URL-encode those characters in the connection string.

Apply the database migrations:

```powershell
uv run alembic upgrade head
```

This applies the schema already represented by the migration files. For normal setup, do not generate a new migration; migrations are generated when the schema changes during development.

Return to the repository root before continuing:

```powershell
cd ..
```

## 5. Configure and prepare the agentic backend

Prepare the AI service's Python environment and dependencies:

```powershell
cd arslan-agentic-backend
Copy-Item .env.example .env
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Edit `arslan-agentic-backend/.env` and set `GEMINI_API_KEY` to your Google AI Studio key. Keep this key in this backend `.env` file; never place it in a `VITE_*` frontend variable or commit it.

For the mock frontend workflow, leave `SHOPSCOPES_API_URL` blank. The frontend sends its current demo products, sales, expenses, categories, and purchases with AI requests, allowing the service to answer in the context of the demo data. The service can also use a configured ShopScope API URL in a non-mock arrangement.

Return to the repository root:

```powershell
cd ..
```

## 6. Configure and prepare the frontend

Install the frontend dependencies:

```powershell
cd arslan-frontend
npm install
```

The frontend example environment file contains the local API addresses. If the local `.env` file is not already present, copy the example:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

For local development, the relevant values are:

```dotenv
VITE_API_URL=http://localhost:8000/api
VITE_AGENTIC_API_URL=http://localhost:8010/api
VITE_MOCK_MODE=true
```

Keep `VITE_MOCK_MODE=true` for the documented demo-data workflow. In this mode, the frontend's normal data features stay mocked while AI requests can use the supplied demo snapshot. Restart Vite after changing frontend environment variables because Vite reads them when it starts.

Return to the repository root:

```powershell
cd ..
```

## 7. Start the application

From the repository root, run:

```powershell
cd arslan-frontend
npm run start:all
```

This script starts the frontend, sales operations API, and agentic API together and prefixes their output with `web`, `api`, and `ai`. It expects the frontend `node_modules` directory and both backend virtual environments to have been created in the earlier steps. Press **Ctrl+C** in that terminal to stop the services.

Open the frontend at [http://localhost:5173](http://localhost:5173). The sales operations API's interactive documentation is typically available at [http://localhost:8000/docs](http://localhost:8000/docs). The agentic service exposes its health route at [http://localhost:8010/health](http://localhost:8010/health).

To run just the frontend, use `npm run dev` from `arslan-frontend`. The frontend `package.json` also provides `npm run backend` and `npm run agentic` for starting the sales API or AI API individually, provided their environments are prepared.

## 8. Set up the catalog/procurement backend when needed

The `yousuf-catalog-procurement` service has its own Python project, environment template, migrations, and database settings. It is not included in the combined `start:all` process. From the repository root, prepare it separately:

```powershell
cd yousuf-catalog-procurement
Copy-Item .env.example .env
uv sync --all-groups
```

Edit its `.env` with the local PostgreSQL password and secret values, following the same pattern as the sales operations backend. Apply its existing migrations with:

```powershell
uv run alembic upgrade head
```

Start this service using its project-specific FastAPI entry point and instructions. Keep its local configuration independent from the sales operations service.

## 9. Common setup problems

### `npm run start:all` cannot find a backend executable

The start script uses the backend executables inside each project's `.venv`. Run the dependency setup steps for `haris-sales-operations-backend` and `arslan-agentic-backend` again, then retry from `arslan-frontend`.

### Database connection is refused

Check that PostgreSQL is running, that it is listening on port `5432`, and that both `shopscope` and `shopscope_test` exist. Confirm that the username and password in the backend `.env` files match the local PostgreSQL account.

### Password authentication fails

Check the password carefully in both database URLs. If it contains URL-reserved characters, encode them before placing the password in the URL. Avoid adding quotes around the URL value.

### The API starts but the browser cannot call it

Check that the frontend API URLs point to ports `8000` and `8010`, and that each backend's `CORS_ORIGINS` includes `http://localhost:5173` and `http://127.0.0.1:5173`. Restart the relevant server after changing its environment file.

### AI requests fail

Confirm that the agentic backend `.env` contains a valid `GEMINI_API_KEY`, that the AI service started on port `8010`, and that the frontend's `VITE_AGENTIC_API_URL` is `http://localhost:8010/api`. Keep the key server-side.

## 10. Keep local configuration private

Each service has its own `.env` file. These files contain machine-specific settings and secrets and should remain untracked. The repository `.gitignore` is set up to ignore `.env` files while allowing example templates. Never commit database passwords, JWT secrets, Gemini keys, local database dumps, or real store data.
