# ShopScope

ShopScope is a retail operations platform organized around the work that keeps a store running: maintaining a product catalog, procuring stock, recording sales activity, and making sense of store data. A web frontend brings those workflows together, while separate backend workstreams provide focused foundations for sales operations, catalog and procurement, and AI-assisted analysis.

The repository is split into independently organized application areas rather than one large service. This makes it easier to work on a specific part of the product while keeping the overall experience connected.

## Product overview

ShopScope is intended to help a retail team move from scattered operational tasks to a clearer view of its business. Product and procurement information establish what is available and how it enters the business. Sales operations capture activity on the selling side. The frontend provides the working surface for these capabilities, and the agentic backend adds a way to ask questions about store data and receive useful, structured responses.

The AI service is designed to work with store context rather than operate as a separate, disconnected chatbot. In the current mock setup, the frontend can provide its in-memory demo data with a request. In a later or non-mock setup, the service can be configured to read through the ShopScope API. Its projection endpoint returns structured insight data for topics recognized by the frontend.

## Repository map

| Path | Responsibility | Contents |
| --- | --- | --- |
| `arslan-frontend/` | ShopScope web application | Vite application source, static public assets, scripts, and frontend configuration. |
| `arslan-agentic-backend/` | AI chat and projections | FastAPI application and server-side Gemini integration. |
| `haris-sales-operations-backend/` | Sales operations service | Application code, database migrations, tests, uploads, and workspace data. |
| `yousuf-catalog-procurement/` | Catalog and procurement service | Application code, database migrations, tests, uploads, and workspace data. |
| `stock_manager.py` | Stock management utility | A Python utility kept at the repository root. |

The two operational backends are separate workspaces with their own app code and database setup. Their directory names indicate their primary focus; refer to their local project documentation and configuration for the details of the implementation and available commands.

## Architecture at a glance

```text
ShopScope user
     │
     ▼
arslan-frontend/ ───────────────► operational backend services
     │                            ├── haris-sales-operations-backend/
     │                            └── yousuf-catalog-procurement/
     │
     └── AI requests ───────────► arslan-agentic-backend/
                                      │
                                      └── Gemini (server-side)
```

The frontend is the main user-facing entry point. Operational data capabilities are split into focused backend projects. AI requests are routed to the agentic service, which keeps Gemini credentials on the server. In mock mode, the frontend can send its current demo snapshot to the AI service; outside that setup, the service can use the configured ShopScope API root to read store data.

## Getting started

### Prerequisites

- Node.js and npm for the frontend.
- Python for the backend services.
- PostgreSQL for backend projects that use the shared database foundation.
- A Gemini API key if you want to run the agentic backend's model-backed features.

The frontend and each backend have their own dependencies and configuration. Set them up from the corresponding project directory rather than assuming one root-level install command covers the whole repository.

### Frontend

From the repository root, install the frontend dependencies and start the Vite development server:

```powershell
cd arslan-frontend
npm install
npm run dev
```

Use the scripts listed in `arslan-frontend/package.json` as the definitive reference for additional frontend commands. Configure local settings in an untracked `.env` file, using a checked-in example file if one is provided.

### Sales operations and catalog/procurement backends

Each backend has its own Python project directory and its own README. Follow the relevant local README for its environment, database, migration, and server instructions. The existing setup notes describe a FastAPI and SQLAlchemy stack, PostgreSQL configuration, Alembic migrations, and service-specific test commands. Keep the setup for each service isolated to its own folder and environment.

For the database-backed foundation projects, the general setup flow is to create a Python environment, install that project's dependencies, copy its environment template to a local `.env`, configure the database connection, apply migrations, and start the service using the documented command. Use the project-specific instructions for exact dependency and command names.

### Agentic backend

The agentic backend has a dedicated README with its configuration and run instructions. Its documented API includes:

- `POST /api/ai/chat` for chat requests with conversation history.
- `POST /api/ai/projections/{topic_id}` for structured projection insights.
- `GET /health` for service status and model configuration without exposing credentials.

The service runs on port `8010` in the documented local setup. Set `GEMINI_API_KEY` in the backend's private `.env` file. For mock frontend integration, leave `SHOPSCOPES_API_URL` blank, keep `VITE_MOCK_MODE=true`, and configure the frontend's `VITE_AGENTIC_API_URL` to point to the local AI API. The frontend should be restarted after changing Vite environment variables.

Gemini credentials belong only in the server-side backend configuration. Do not place them in frontend variables such as `VITE_*`, and do not commit `.env` files.

## Development notes

### Work by project boundary

Make changes in the project that owns the feature: UI and browser behavior in `arslan-frontend`, AI request handling in `arslan-agentic-backend`, sales-oriented service work in `haris-sales-operations-backend`, and catalog or procurement work in `yousuf-catalog-procurement`. A change that crosses boundaries may require coordinated configuration or API expectations, so consult the relevant local documentation before adjusting an integration.

### Database-backed services

The service directories contain migration and test folders, indicating that database changes and service behavior have dedicated project-level workflows. Keep schema changes with the backend that owns the schema and use that project's documented migration process. The local README files are the source of truth for database setup and commands.

### AI integration

The AI backend is a server-side integration. It receives a chat message and history, and can use store data to answer questions. In the mock workflow, the frontend sends an in-memory snapshot of demo products, sales, expenses, categories, and purchases. The service does not write store data as part of its AI analysis. For a configured API workflow, the service can read supported resources from the ShopScope API.

## Local files and secrets

The root `.gitignore` excludes private environment files, Python virtual environments and caches, frontend dependencies and build output, local uploads, logs, database exports, and common editor or operating system files. Example environment templates are allowed to be committed, but local `.env` files are not.

Before committing, ensure that a change does not include credentials, real customer or store data, generated databases, or local upload contents. Keep dependency environments and build artifacts local to your machine.

## Collaboration

The project workstreams and their intended areas are described in [COLLABORATION.md](COLLABORATION.md). It maps the named frontend, AI, sales operations, and catalog/procurement folders to the contributors associated with each area.

## Project documentation

- [Agentic backend setup and API](arslan-agentic-backend/README.md)
- [Sales operations backend notes](haris-sales-operations-backend/README.md)
- [Catalog and procurement backend notes](yousuf-catalog-procurement/README.md)
- [Contributor workstreams](COLLABORATION.md)
