import os
from pathlib import Path as FilePath
from typing import Annotated

import pymysql
from fastapi import Depends, FastAPI, HTTPException, Path, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from pymysql.connections import Connection

from database import get_connection

app = FastAPI(title="Employee Management", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
        if origin.strip()
    ],
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type"],
)


class EmployeeDetails(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=50)
    age: int = Field(ge=0, le=150)
    designation: str = Field(min_length=1, max_length=50)
    salary: float = Field(ge=0, allow_inf_nan=False)


class Employee(EmployeeDetails):
    eid: int = Field(gt=0, le=2147483647)


class EmployeeRecord(Employee):
    age: int | None = Field(ge=0, le=150)


Database = Annotated[Connection, Depends(get_connection)]
EmployeeId = Annotated[int, Path(gt=0, le=2147483647)]


@app.get("/employees", response_model=list[EmployeeRecord])
def list_employees(connection: Database):
    with connection.cursor() as cursor:
        cursor.execute("SELECT eid, name, age, salary, designation FROM employees ORDER BY eid")
        return cursor.fetchall()


@app.get("/employees/{eid}", response_model=EmployeeRecord)
def get_employee(eid: EmployeeId, connection: Database):
    with connection.cursor() as cursor:
        cursor.execute("SELECT eid, name, age, salary, designation FROM employees WHERE eid = %s", (eid,))
        employee = cursor.fetchone()
    if employee is None:
        raise HTTPException(404, "Employee not found")
    return employee


@app.post("/employees", status_code=status.HTTP_201_CREATED)
def create_employee(employee: Employee, connection: Database):
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO employees (eid, name, age, salary, designation) VALUES (%s, %s, %s, %s, %s)",
                (employee.eid, employee.name, employee.age, employee.salary, employee.designation),
            )
        connection.commit()
    except pymysql.IntegrityError as exc:
        connection.rollback()
        if exc.args[0] == 1062:
            raise HTTPException(409, "Employee ID already exists") from exc
        raise
    return {"message": "Employee added successfully"}


@app.put("/employees/{eid}")
def update_employee(eid: EmployeeId, employee: Employee, connection: Database):
    if eid != employee.eid:
        raise HTTPException(400, "Employee IDs must match")
    with connection.cursor() as cursor:
        cursor.execute("SELECT eid FROM employees WHERE eid = %s", (eid,))
        if cursor.fetchone() is None:
            raise HTTPException(404, "Employee not found")
        cursor.execute(
            "UPDATE employees SET name = %s, age = %s, salary = %s, designation = %s WHERE eid = %s",
            (employee.name, employee.age, employee.salary, employee.designation, eid),
        )
    connection.commit()
    return {"message": "Employee updated successfully"}


@app.delete("/employees/{eid}")
def delete_employee(eid: EmployeeId, connection: Database):
    with connection.cursor() as cursor:
        cursor.execute("DELETE FROM employees WHERE eid = %s", (eid,))
        deleted = cursor.rowcount
    if not deleted:
        raise HTTPException(404, "Employee not found")
    connection.commit()
    return {"message": "Employee deleted successfully"}


@app.delete("/employees")
def delete_all_employees(connection: Database):
    with connection.cursor() as cursor:
        cursor.execute("DELETE FROM employees")
        count = cursor.rowcount
    connection.commit()
    return {"message": "All employees deleted successfully", "deleted_count": count}


frontend_dist = FilePath(__file__).parent / "frontend" / "dist"
if frontend_dist.is_dir():
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")