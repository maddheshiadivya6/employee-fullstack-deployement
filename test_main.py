import ssl
from unittest.mock import MagicMock

import pymysql
import pytest
from fastapi.testclient import TestClient

from main import app, frontend_dist, get_connection


@pytest.fixture
def database():
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    app.dependency_overrides[get_connection] = lambda: connection
    with TestClient(app) as client:
        yield client, connection, cursor
    app.dependency_overrides.clear()


EMPLOYEE = {"eid": 101, "name": "Aarav", "age": 25, "designation": "Developer", "salary": 65000}


def test_six_simple_endpoints():
    with TestClient(app) as client:
        paths = client.get("/openapi.json").json()["paths"]
    assert {(method, path) for path, methods in paths.items() for method in methods} == {
        ("delete", "/employees"),
        ("get", "/employees"),
        ("get", "/employees/{eid}"),
        ("post", "/employees"),
        ("put", "/employees/{eid}"),
        ("delete", "/employees/{eid}"),
    }


@pytest.mark.skipif(not frontend_dist.is_dir(), reason="Build frontend before testing static hosting")
def test_built_frontend_and_api_docs():
    with TestClient(app) as client:
        response = client.get("/")
        assert response.status_code == 200
        assert "Employee Directory | PeopleDesk" in response.text
        assert response.headers["content-type"].startswith("text/html")
        assert client.get("/docs").status_code == 200
        assert client.get("/assets/not-a-real-file.js").status_code == 404


def test_employee_crud(database):
    client, connection, cursor = database
    response = client.post("/employees", json=EMPLOYEE)
    assert response.status_code == 201
    assert response.json() == {"message": "Employee added successfully"}
    cursor.execute.assert_called_with(
        "INSERT INTO employees (eid, name, age, salary, designation) VALUES (%s, %s, %s, %s, %s)",
        (101, "Aarav", 25, 65000, "Developer"),
    )
    cursor.fetchall.return_value = [EMPLOYEE]
    assert client.get("/employees").json() == [EMPLOYEE]
    cursor.fetchone.return_value = EMPLOYEE
    assert client.get("/employees/101").json() == EMPLOYEE
    updated = {**EMPLOYEE, "designation": "Senior Developer", "salary": 72000}
    cursor.fetchone.return_value = updated
    response = client.put(
        "/employees/101", json=updated
    )
    assert response.status_code == 200
    assert response.json() == {"message": "Employee updated successfully"}
    cursor.execute.assert_called_with(
        "UPDATE employees SET name = %s, age = %s, salary = %s, designation = %s WHERE eid = %s",
        ("Aarav", 25, 72000, "Senior Developer", 101),
    )
    cursor.rowcount = 1
    response = client.delete("/employees/101")
    assert response.status_code == 200
    assert response.json() == {"message": "Employee deleted successfully"}
    assert connection.commit.call_count == 3


def test_missing_employee(database):
    client, connection, cursor = database
    cursor.fetchone.return_value = None
    cursor.rowcount = 0
    assert client.get("/employees/999").status_code == 404
    assert client.put("/employees/999", json={**EMPLOYEE, "eid": 999}).status_code == 404
    assert client.delete("/employees/999").status_code == 404
    connection.commit.assert_not_called()


def test_duplicate_employee(database):
    client, connection, cursor = database
    cursor.execute.side_effect = pymysql.IntegrityError(1062, "Duplicate entry")
    assert client.post("/employees", json=EMPLOYEE).status_code == 409
    connection.rollback.assert_called_once()
    connection.commit.assert_not_called()


def test_unchanged_update_is_not_missing(database):
    client, connection, cursor = database
    cursor.rowcount = 0
    cursor.fetchone.return_value = EMPLOYEE
    response = client.put("/employees/101", json=EMPLOYEE)
    assert response.status_code == 200
    connection.commit.assert_called_once()


@pytest.mark.parametrize("changes", [{"eid": 0}, {"salary": -1}, {"name": " "}, {"designation": "x" * 51}, {"age": -1}, {"age": None}])
def test_invalid_employee(database, changes):
    client, connection, cursor = database
    assert client.post("/employees", json={**EMPLOYEE, **changes}).status_code == 422
    cursor.execute.assert_not_called()


def test_missing_configuration(monkeypatch):
    monkeypatch.delenv("TIDB_HOST", raising=False)
    with TestClient(app) as client:
        assert client.get("/employees").status_code == 503


def test_database_dependency_uses_verified_tls(monkeypatch, tmp_path):
    monkeypatch.setenv("TIDB_HOST", "example.test")
    monkeypatch.setenv("TIDB_USER", "test-user")
    monkeypatch.setenv("TIDB_PASSWORD", "test-password")
    monkeypatch.setenv("TIDB_SSL", "true")
    monkeypatch.delenv("TIDB_SSL_CA", raising=False)
    monkeypatch.setenv("SSL_CERT_FILE", str(tmp_path / "missing-ca.pem"))
    monkeypatch.setenv("SSL_CERT_DIR", str(tmp_path / "missing-ca-directory"))
    connect = MagicMock()
    monkeypatch.setattr(pymysql, "connect", connect)
    with TestClient(app) as client:
        assert client.delete("/employees/101").status_code == 200
    context = connect.call_args.kwargs["ssl"]
    assert context.check_hostname
    assert context.verify_mode == ssl.CERT_REQUIRED
    assert context.cert_store_stats()["x509_ca"] > 0
    connect.return_value.__exit__.assert_called_once()


def test_database_failure_hides_details(monkeypatch, caplog):
    monkeypatch.setenv("TIDB_HOST", "example.test")
    monkeypatch.setenv("TIDB_USER", "test-user")
    monkeypatch.setenv("TIDB_PASSWORD", "test-password")
    monkeypatch.setattr(pymysql, "connect", MagicMock(side_effect=pymysql.OperationalError(2003, "secret")))
    with TestClient(app) as client:
        response = client.get("/employees")
    assert response.status_code == 503
    assert "secret" not in response.text
    assert response.headers["x-database-error-code"] == "2003"
    assert response.headers["x-database-error-cause"] == "OperationalError"
    assert "secret" not in str(response.headers)
    assert "type=OperationalError code=2003" in caplog.text
    assert "secret" not in caplog.text


def test_tls_failure_exposes_only_error_type(monkeypatch):
    monkeypatch.setenv("TIDB_HOST", "example.test")
    monkeypatch.setenv("TIDB_USER", "test-user")
    monkeypatch.setenv("TIDB_PASSWORD", "test-password")

    def fail_connection(**kwargs):
        try:
            raise ssl.SSLCertVerificationError(1, "secret certificate details")
        except ssl.SSLCertVerificationError as cause:
            raise pymysql.OperationalError(2003, "secret connection details") from cause

    monkeypatch.setattr(pymysql, "connect", fail_connection)
    with TestClient(app) as client:
        response = client.get("/employees")
    assert response.status_code == 503
    assert response.headers["x-database-error-code"] == "2003"
    assert response.headers["x-database-error-cause"] == "SSLCertVerificationError"
    assert "secret" not in response.text + str(response.headers)


def test_custom_ca_is_used(monkeypatch):
    import database as database_module

    monkeypatch.setenv("TIDB_HOST", "example.test")
    monkeypatch.setenv("TIDB_USER", "test-user")
    monkeypatch.setenv("TIDB_PASSWORD", "test-password")
    monkeypatch.setenv("TIDB_SSL", "true")
    monkeypatch.setenv("TIDB_SSL_CA", "/custom/ca.pem")
    create_context = MagicMock()
    monkeypatch.setattr(database_module.ssl, "create_default_context", create_context)
    monkeypatch.setattr(pymysql, "connect", MagicMock())
    source = get_connection()
    try:
        next(source)
        create_context.assert_called_once_with(cafile="/custom/ca.pem")
    finally:
        source.close()


def test_update_id_mismatch(database):
    client, connection, cursor = database
    assert client.put("/employees/102", json=EMPLOYEE).status_code == 400
    cursor.execute.assert_not_called()
    connection.commit.assert_not_called()


@pytest.mark.parametrize("count", [0, 2])
def test_delete_all_employees(database, count):
    client, connection, cursor = database
    cursor.rowcount = count
    response = client.delete("/employees")
    assert response.status_code == 200
    assert response.json() == {
        "message": "All employees deleted successfully", "deleted_count": count
    }
    cursor.execute.assert_called_once_with("DELETE FROM employees")
    connection.commit.assert_called_once()


def test_legacy_employee_without_age(database):
    client, connection, cursor = database
    cursor.fetchone.return_value = {**EMPLOYEE, "age": None}
    response = client.get("/employees/101")
    assert response.status_code == 200
    assert response.json()["age"] is None


def test_frontend_cors(database):
    client, connection, cursor = database
    response = client.options(
        "/employees", headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"