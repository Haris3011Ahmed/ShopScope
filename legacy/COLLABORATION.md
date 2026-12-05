# Collaboration

ShopScope is divided into focused workstreams that come together as one retail operations product. The repository names make those areas visible: frontend experience, AI assistance, sales operations, and catalog/procurement. The descriptions below expand on what those folder names suggest and how the pieces fit together. They are contributor summaries inferred from the repository layout, rather than a file-by-file audit of individual commits.

## Arslan — frontend experience

**Workstream:** `arslan-frontend/`

Arslan owns the part of ShopScope that people see and interact with. The frontend folder's `src`, `public`, and `scripts` structure reflects a complete application work area: source code for the product experience, static resources for the interface, and scripts that support the project's development workflow. The package and Vite configuration round out that workspace, giving the application a clear place to grow as the product adds more retail workflows.

The frontend is the connective tissue of ShopScope. It gives a store operator a place to move between the product and operational tasks the system supports, and it provides the surface through which backend capabilities become understandable and useful. Rather than treating each service as a separate tool, the application can present them as parts of a coherent day-to-day workspace.

The frontend also plays an important role in the AI workflow. It can send a user's question and conversation context to the agentic backend, along with the relevant demo data while the project is running in mock mode. This lets the interface demonstrate AI answers in the context of the same store data shown in the app.

**In brief:** Arslan's frontend work gives ShopScope its user-facing home and ties the product's separate capabilities into one experience.

## Arslan — agentic backend

**Workstream:** `arslan-agentic-backend/`

Alongside the frontend, Arslan owns the agentic backend: the server-side home for ShopScope's AI capabilities. The service is organized as a FastAPI application and handles the integration with Gemini, keeping model access behind the server boundary. That design lets the frontend make product-level AI requests without embedding model credentials in browser code.

The service is shaped around two complementary capabilities. Chat gives the user a conversational route into store information: it accepts a message and conversation history and can use current store context to formulate a response. Projections provide a more structured path, returning insight objects for topics the frontend understands. The health endpoint offers a lightweight way to check the service and its model configuration without revealing secrets.

The service can adapt to the project's data setup. In the mock workflow, it receives the frontend's in-memory demo snapshot so the AI features can discuss the same sample products, sales, expenses, categories, and purchases displayed by the application. When connected to a configured ShopScope API, it can read supported operational data there instead. The AI service analyzes data; it does not write store records as part of that analysis.

**In brief:** Arslan's agentic backend turns AI from a generic add-on into a server-side capability connected to ShopScope's operational context.

## Haris — sales operations backend

**Workstream:** `haris-sales-operations-backend/`

Haris leads the backend workstream focused on sales operations. The dedicated service directory gives this area a clear home for application code and its supporting infrastructure. Its `app` folder is the natural center for sales-oriented backend behavior; `migrations` provides a place to evolve the database structure alongside that behavior; and `tests` gives the service a focused space for checking its rules and workflows.

The surrounding `uploads` and `workspaces` folders suggest that the service is prepared to support the practical context around operations as well as its core application code. Together, those pieces form more than a collection of routes: they establish a dedicated operational foundation that can grow with the needs of store activity and the people responsible for managing it.

In the larger ShopScope picture, sales operations complement the catalog and procurement workstream. A well-organized sales service gives the application a place to handle the selling side of retail operations while other service areas support the products and supplies behind that activity.

**In brief:** Haris's workstream establishes a focused, structured backend foundation for ShopScope's sales operations.

## Yousuf — catalog and procurement backend

**Workstream:** `yousuf-catalog-procurement/`

Yousuf leads the backend workstream dedicated to catalog and procurement. The name captures two closely related concerns: maintaining an organized view of the products a business works with, and supporting the process of bringing those products into the business. Giving this work its own service directory keeps those responsibilities visible and lets the area evolve with a clear focus.

The project's `app` folder contains the service's application area, while `migrations` provides a structured path for its data model to evolve. The dedicated `tests` directory makes room for focused checks of catalog and purchasing behavior. `uploads` and `workspaces` round out the service layout with supporting areas for the wider workflow.

This workstream is foundational to the retail lifecycle represented in ShopScope. Before a store can reason about its assortment or coordinate supply, product and procurement information needs a well-defined home. Yousuf's service gives that side of the product its own backend foundation and a clear point of connection to the frontend and other operational capabilities.

**In brief:** Yousuf's workstream gives ShopScope a dedicated foundation for the product catalog and procurement side of retail.

## Root-level stock management utility

**Path:** `stock_manager.py`

The repository also includes a stock management utility at its root. Its placement makes it a shared, easy-to-find piece of the project alongside the service directories. The name points to a practical inventory concern that complements the larger catalog and sales workstreams: keeping attention on stock as a core part of store operations.

## How the workstreams fit together

The four main areas form a practical chain through the retail workflow. The catalog and procurement service provides a home for product and supply concerns. Sales operations provides a backend area for the selling side of the business. The frontend brings these capabilities into a user-facing workspace. The agentic backend adds a conversational and structured insight layer that can use store context to help users explore what is happening.

```text
Catalog & procurement ──┐
                        ├──► ShopScope frontend ──► people running the store
Sales operations ──────┘              │
                                       └──► Agentic backend ──► AI-assisted answers
```

Each workstream has a distinct responsibility, but the value comes from their connection. Store data becomes more useful when it can be managed through operational services, surfaced in a coherent interface, and explored through questions that make sense in the context of the business.

## At a glance

| Contributor | Repository area | Contribution represented by the project structure |
| --- | --- | --- |
| Arslan | `arslan-frontend/` | User-facing application, interface assets, and supporting frontend scripts. |
| Arslan | `arslan-agentic-backend/` | Server-side AI chat, structured projections, and model integration. |
| Haris | `haris-sales-operations-backend/` | Dedicated backend foundation for sales operations, with migrations, tests, and supporting workflow folders. |
| Yousuf | `yousuf-catalog-procurement/` | Dedicated backend foundation for catalog and procurement, with migrations, tests, and supporting workflow folders. |
| Shared project utility | `stock_manager.py` | Root-level stock management utility. |

Together, these contributions make ShopScope a product with a clear frontend, focused operational service areas, and an AI layer designed to work with the store context those services represent.
