# PeopleDesk: React + FastAPI + TiDB

A small synchronous CRUD API for your `emp_db.employees` table. TiDB uses the MySQL protocol, so this app connects with PyMySQL. Python 3.10+ is required.

The React frontend is adapted from the cloned EmployeeManagement project. It includes employee search, directory totals, add/edit forms, refresh, delete-one, and confirmed delete-all actions.

The API follows the EmployeeManagement reference: employee fields are `eid`, `name`, `age`, `salary`, and `designation`. Database connectivity lives in [database.py](database.py); routes and models live in [main.py](main.py). The existing lowercase `employees` table name and `TIDB_*` settings are retained.

## Six Endpoints

| Method | Path | Action |
| --- | --- | --- |
| GET | `/employees` | List employees |
| GET | `/employees/{eid}` | Get one employee |
| POST | `/employees` | Add an employee |
| PUT | `/employees/{eid}` | Update an employee |
| DELETE | `/employees/{eid}` | Delete an employee |
| DELETE | `/employees` | Delete all employees |

There is no welcome or `/test-db` endpoint. Swagger documentation remains at `/docs`. Create returns 201 with a success message; update and delete return 200 with success messages. Delete-all also returns `deleted_count`, including zero for an empty table.

## Database Requirements

The API expects an existing `emp_db.employees` table with `eid INT PRIMARY KEY`, `name VARCHAR(50)`, `age INT NULL`, `salary FLOAT`, and `designation VARCHAR(50)`.

Existing records may return `age: null`. New POST and PUT requests require a non-null age.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` using the host, port, username, and password from your TiDB cluster's connection dialog. Do not commit credentials. TLS certificate and hostname verification are enabled by default using certifi's CA bundle for consistent local and serverless behavior. Set `TIDB_SSL_CA` only if your cluster needs a custom CA. `TIDB_SSL=false` is only for a trusted local development database without TLS.

Use the existing TiDB database and table described above. The app does not create or alter tables on startup.

Browser access is allowed from `http://localhost:5173` and `http://127.0.0.1:5173`. To change this, set `CORS_ORIGINS` in `.env` to a comma-separated list of exact frontend origins. Restart the server after changing `.env`.

```bash
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/docs for Swagger UI. The API can start without credentials, but database requests return HTTP 503 until configured.

## Local Frontend

Install Node.js 22 LTS, then build the frontend from the repository root:

```bash
npm --prefix frontend ci
npm --prefix frontend run build
```

Start or restart FastAPI after the build. Open http://127.0.0.1:8000/ for the employee app. FastAPI serves the compiled frontend without changing the six API operations. For frontend development, run `npm --prefix frontend run dev` in a second terminal and open http://127.0.0.1:5173/. Vite proxies `/employees` requests to FastAPI on port 8000.

## Task 2: Render to TiDB, Without Docker

```text
Browser -> Render native Python service -> TiDB Cloud
        React frontend + FastAPI        employees table
```

Render builds React with Node/npm, then FastAPI serves the frontend and API on the same HTTPS origin. No Docker, separate frontend service, or `VITE_API_URL` setting is required. TiDB credentials must only be configured on the backend, never in frontend code or any `VITE_*` variable.

This is an unauthenticated learning/demo app. Anyone who can reach the deployed URL can read, add, update, and delete employees, including delete-all. Use only disposable sample data. Add authentication and authorization before a deployment with real employee or salary data. CORS is not access control.

### Deploy Using the Render Dashboard

1. Commit and push the frontend and backend changes to GitHub. Include `frontend/package-lock.json`. Do not commit `.env`, `.venv`, `node_modules`, or `dist`.
2. Sign in at https://dashboard.render.com/ and choose **New > Web Service**. Connect the GitHub repository and select the `main` branch.
3. Select **Python 3**, leave **Root Directory** empty, choose **Singapore** if available near your TiDB cluster, and choose the **Free** plan if available. Review pricing before creating anything paid.
4. Set the build command:

  ```bash
  python -m pip install -r requirements.txt && npm --prefix frontend ci && npm --prefix frontend run build
  ```

5. Set the start command (do not use `--reload` on Render):

  ```bash
  python -m uvicorn main:app --host 0.0.0.0 --port $PORT
  ```

6. Add the environment variables below in Render. Enter credential values privately in the dashboard, not in Git or chat.

  | Key | Value |
  | --- | --- |
  | `PYTHON_VERSION` | `3.12.12` |
  | `NODE_VERSION` | `22` |
  | `TIDB_HOST` | Your TiDB connection host |
  | `TIDB_PORT` | `4000`, or your cluster's port |
  | `TIDB_USER` | Your complete TiDB username |
  | `TIDB_PASSWORD` | Your TiDB database password |
  | `TIDB_DATABASE` | `emp_db` |
  | `TIDB_SSL` | `true` |

7. Leave `TIDB_SSL_CA` unset to use certifi's CA bundle. If your cluster specifically requires a custom CA, supply it as a Render secret file and set `TIDB_SSL_CA` to that file's path. Set **Health Check Path** to `/docs`; this confirms HTTP availability, not database connectivity.
8. Create the web service. On its details page, open **Connect > Outbound** and copy every outbound IP range.
9. In TiDB Cloud, open your cluster's **Settings > Networking**, then add those Render outbound ranges to the IP access list. Keep your local IP too if local access is still needed. Do not rely on allowing your own IP to permit Render, and avoid allowing all IPs.
10. Wait for the deployment to become live. Open the assigned `https://your-service.onrender.com/` URL for the frontend and `/docs` for Swagger. Use `GET /employees` to confirm Render can reach TiDB; it should return your existing sample employees. No new database, migration, or seed operation is needed.

Configure deployment entirely through **New > Web Service** in the Render dashboard; no Blueprint configuration file is needed.

Render free services may spin down after inactivity, so the first request can take longer. If a request times out while the service starts, wait for the service to be live and retry. A successful deployment or `/docs` response does not itself prove the database is reachable.

### Troubleshooting

- Database failures log only the exception type, numeric MySQL error code, and underlying exception type; credentials and server error text are not logged. Check runtime logs after redeploying: code `1045` usually indicates authentication failure, `1049` a missing database, `1146` a missing table, and `2003` a connection failure. An underlying `SSLCertVerificationError` identifies certificate verification failure. The public response remains a generic 503.
- **503 from `/employees`:** check Render environment variables, TiDB outbound IP allowlisting, database/table names, and TLS. Your local `.env` is not uploaded to Render.
- **404 at `/`:** check that the frontend build succeeded and `frontend/dist/index.html` exists at startup.
- **Frontend calls localhost after deployment:** leave `VITE_API_URL` unset and rebuild. Same-origin API calls are the default.
- **Changes not visible:** commit and push them, then deploy the latest commit in Render. Save/redeploy after environment variable changes.

## Your SQL Workflow as API Requests

```bash
# INSERT Aarav
curl -X POST http://127.0.0.1:8000/employees \
  -H 'Content-Type: application/json' \
  -d '{"eid":101,"name":"Aarav","age":25,"designation":"Developer","salary":65000}'

# SELECT all employees
curl http://127.0.0.1:8000/employees

# SELECT employee 101
curl http://127.0.0.1:8000/employees/101

# INSERT Priya
curl -X POST http://127.0.0.1:8000/employees \
  -H 'Content-Type: application/json' \
  -d '{"eid":102,"name":"Priya","age":26,"designation":"Developer","salary":65000}'

# UPDATE Aarav (PUT requires all five fields; body eid must match the URL)
curl -X PUT http://127.0.0.1:8000/employees/101 \
  -H 'Content-Type: application/json' \
  -d '{"eid":101,"name":"Aarav","age":25,"designation":"Senior Developer","salary":72000}'

# DELETE Priya
curl -X DELETE http://127.0.0.1:8000/employees/102
```

The example ages are sample inputs, not inferred ages for your existing employees. To delete every employee, use `DELETE /employees` deliberately; it permanently removes all rows and is not included in the example workflow.

Duplicate IDs return 409, missing employees return 404, mismatched update IDs return 400, and invalid input returns 422. IDs must be positive signed 32-bit integers, names and designations must contain 1-50 characters, ages must be 0-150, and salaries must be finite and nonnegative. SQL values are parameterized.

The schema preserves your `FLOAT` salary type; use `DECIMAL` instead for production payroll calculations that need exact currency arithmetic. This is a local learning API without authentication or pagination. Add access control before exposing employee and salary data publicly.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

Tests mock the database connection and do not require or modify a live TiDB cluster. To verify the real connection, configure `.env`, ensure the required table exists, and run the requests above.