# Food Delivery API

![Orders page listing each order’s customer, restaurant, status, total, and delivery address](assets/screenshots/orders-page.png)

This is my practice project for managing restaurants and food delivery orders. It has an async JSON API backed by PostgreSQL, plus a small read-only web interface rendered with Jinja2.

I built it to get hands-on with FastAPI, async database work, and a layered app structure. API routes pass work to service classes, which use SQLModel and an async database session. Pydantic schemas handle request and response data. The bulk-order endpoint is a chance to practice running async database lookups concurrently.

## Features

- Create, view, update, and delete restaurants and orders through the JSON API.
- Filter restaurants by cuisine, whether they’re open, or a case-insensitive name search.
- Filter orders by status, restaurant, or price range.
- Paginate collection endpoints and the website’s list pages.
- View a restaurant’s orders through a nested endpoint.
- Validate ratings, prices, ID ranges, page sizes, and required text fields.
- Enforce business rules, like keeping order statuses on the delivery flow, refusing orders for closed restaurants, and preventing deletion of restaurants with orders.
- Fetch multiple orders concurrently with `asyncio.TaskGroup`.
- Browse read-only restaurant and order pages rendered with Jinja2, with HTML error pages for the website.
- Explore the API with FastAPI’s docs or Scalar.
- Check the order status rules, pagination, and error pages with a pytest suite.

## Screenshots

**Restaurants page**

![Restaurants page showing each restaurant’s cuisine, open state, and rating](assets/screenshots/restaurants-page.png)

**API reference in Scalar**

![Scalar API reference showing the restaurant and order endpoints](assets/screenshots/api-reference.png)

**A business rule in action:** deleting a restaurant that still has orders returns `400`.

![A delete request for a restaurant with orders, answered with 400 Bad Request](assets/screenshots/delete-blocked.png)

## Technology

- Python 3.12+
- FastAPI
- SQLModel and SQLAlchemy's asyncio support
- PostgreSQL with `asyncpg`
- Pydantic Settings
- Jinja2
- `uv` for dependency and virtual-environment management
- pytest and aiosqlite for the tests (development dependencies)

## Get started

### What you’ll need

- Python 3.12 or newer
- [`uv`](https://docs.astral.sh/uv/)
- A running PostgreSQL server and a database for this application

### Install the dependencies

Clone the repo, move into its folder, and install the dependencies:

```bash
uv sync
```

### Set up PostgreSQL

Copy the example settings file to `.env` in the project root:

```bash
cp .env.example .env
```

Then fill in your PostgreSQL connection details. `POSTGRES_URL` has to be built manually from your database user and password. The file looks like this:

```dotenv
POSTGRES_SERVER=localhost
POSTGRES_PORT=5432
POSTGRES_USER=your_database_user
POSTGRES_PASSWORD=your_database_password
POSTGRES_DB=fooddelivery
POSTGRES_URL=postgresql+asyncpg://your_database_user:your_database_password@localhost:5432/fooddelivery
```

Replace the example values with your own. If your password contains characters that have a special meaning in a URL, encode them in `POSTGRES_URL`. Keep your real credentials in `.env` and out of Git.

### Run the application

```bash
uv run fastapi dev backend/main.py
```

When the app starts, it creates the SQLModel tables if they don’t exist. That’s handy while developing. For a production app, I’d use a migration tool like Alembic to manage database changes.

### Add demo data

The seed script adds 12 sample orders. It doesn’t create restaurants, so with the app running, first create these with `POST /api/restaurant` (from <http://127.0.0.1:8000/docs> or <http://127.0.0.1:8000/scalar>) and leave them open:

- Basil & Ember
- Nori Corner
- Casa Paprika
- Little Saffron
- Crumb & Kettle

For example:

```json
{"name": "Basil & Ember", "cuisine_type": "Italian", "is_open": true, "rating": 4.7}
```

Then, from the project root, run:

```bash
uv run python -m scripts.seed_demo_orders
```

The script writes to the database in your `.env` and creates orders through the same service as the API. If a restaurant is missing or closed, it says which one and creates nothing. Running it again won’t duplicate orders.

### Run the tests

```bash
uv run pytest
```

The tests run the real app against a temporary SQLite database, so they don’t need PostgreSQL or a `.env` file and never touch the data.

## Using the application

Once the server is running, you can visit:

- Home page (redirects to the restaurant list): <http://127.0.0.1:8000/>
- Interactive OpenAPI documentation: <http://127.0.0.1:8000/docs>
- Scalar API reference: <http://127.0.0.1:8000/scalar>
- Health check: <http://127.0.0.1:8000/health>
- Restaurant pages: <http://127.0.0.1:8000/restaurants>
- Orders page: <http://127.0.0.1:8000/orders>

The JSON API lives under `/api`. The HTML pages have their own paths and call the services directly, without making an HTTP request back to the API.

The list pages show 25 rows at a time, with Previous and Next links; you can also add `?page=2` to the address yourself. Errors on the website, like a restaurant that doesn’t exist, show an HTML error page, while the `/api` routes return JSON.

## API overview

The endpoints below use the local server address, `http://127.0.0.1:8000`.

### Restaurants

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/restaurant` | List restaurants; optionally filter by `cuisine_type`, `is_open`, or `name_search`, with `limit` (1 to 100, default 50) and `offset` (0 or more) pagination. |
| `GET` | `/api/restaurant/{id}` | Retrieve a restaurant by ID. |
| `POST` | `/api/restaurant` | Create a restaurant. |
| `PATCH` | `/api/restaurant/{id}` | Partially update a restaurant. |
| `DELETE` | `/api/restaurant/{id}` | Delete a restaurant that has no orders. |
| `GET` | `/api/restaurant/{id}/orders` | List a restaurant's orders; optionally filter by `status`, `min_price`, or `max_price`, with pagination. |

### Orders

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/order` | List orders; optionally filter by `status`, `restaurant_id`, `min_price`, or `max_price`, with `limit` (1 to 100, default 50) and `offset` (0 or more) pagination. |
| `GET` | `/api/order/latest` | Retrieve the most recently created order. |
| `GET` | `/api/order/{id}` | Retrieve an order by ID. |
| `GET` | `/api/order/bulk?ids=1&ids=2&ids=3` | Retrieve existing orders for 1 to 50 repeated `ids` query parameters. Lookups run concurrently and use separate database sessions. |
| `POST` | `/api/order` | Create an order for an existing restaurant that’s open. |
| `PATCH` | `/api/order/{id}` | Update an order's status or delivery address. Status changes have to follow the delivery flow described below. |
| `DELETE` | `/api/order/{id}` | Delete an order that isn't out for delivery. |

The `/latest` and `/bulk` routes come before `/{id}` in the router so FastAPI doesn’t mistake those words for order IDs.

### Rules the API enforces

- **IDs and paging:** IDs have to be positive 32-bit integers, `limit` has to be from 1 to 100, and `offset` can’t be negative. Anything else gets a `422` response.
- **Required fields:** Restaurant names, cuisine types, customer names, item summaries, and delivery addresses can’t be blank when you create them. Ratings run from 0 to 5, order totals from 0 to 500, and item summaries are limited to 100 characters.
- **Orders need an open restaurant:** Creating an order for a restaurant that doesn’t exist returns `404`, and for one that’s closed, `409`.
- **Order statuses follow the delivery flow:** `placed` → `preparing` → `out_for_delivery` → `delivered`. An order can also be cancelled while it’s `placed` or `preparing`. Repeating the current status is fine, but any other change returns `409`, and so does editing a cancelled order.
- **Some deletes are blocked:** You can’t delete a restaurant that has orders, or an order that’s out for delivery. Both return `400`.

## Architecture

```text
backend/
├── api/        # JSON API endpoints and dependency wiring
├── core/       # Application configuration
├── db/         # Async engine, sessions, and table initialization
├── models/     # SQLModel database models and relationships
├── schemas/    # API request and response schemas
├── services/   # Database operations and application rules
├── web/        # Jinja2 page routes, pagination, and error pages
└── main.py     # FastAPI app, lifespan, and router registration

templates/      # Jinja2 HTML templates
static/         # CSS and other static assets
scripts/        # Seed script for demo orders
tests/          # pytest suite (runs against a temporary SQLite database)
```

The API and web routes share the same service dependencies. The web pages are read-only for now, and the API is kept separate so the page layer can be replaced later without reworking the core application.

## Scope and next steps

This is a learning project, not a production-ready ordering system. There’s no authentication, authorization, HTML form submissions, or database migration setup yet. Orders store their items as a summary string rather than as separate menu items or order lines.

The test suite covers the order status rules, pagination, and the error pages. It runs against SQLite, so it doesn’t exercise PostgreSQL-specific behavior, and it doesn’t cover every endpoint yet.

Things I’d like to explore next include widening the tests (including running them against PostgreSQL), adding migrations, building out authentication, and giving orders proper line items.
