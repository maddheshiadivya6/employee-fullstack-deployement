# FastAPI + TiDB Employee API

A small synchronous CRUD API for your `emp_db.employees` table. TiDB uses the MySQL protocol, so this app connects with PyMySQL. Python 3.10+ is required.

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

Edit `.env` using the host, port, username, and password from your TiDB cluster's connection dialog. Do not commit credentials. TLS certificate and hostname verification are enabled by default using your system's trusted CAs. Set `TIDB_SSL_CA` only if your cluster needs a custom CA. `TIDB_SSL=false` is only for a trusted local development database without TLS.

Use the existing TiDB database and table described above. The app does not create or alter tables on startup.

Browser access is allowed from `http://localhost:5173` and `http://127.0.0.1:5173`. To change this, set `CORS_ORIGINS` in `.env` to a comma-separated list of exact frontend origins. Restart the server after changing `.env`.

```bash
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/docs for Swagger UI. The API can start without credentials, but database requests return HTTP 503 until configured.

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