import { useEffect, useRef, useState } from "react";
import { BriefcaseBusiness, Check, CircleAlert, LoaderCircle, Pencil, Plus, RefreshCw, Search, Trash2, Users, Wallet, X } from "lucide-react";
import { createEmployee, deleteAllEmployees, deleteEmployee, getEmployees, updateEmployee } from "./api.js";

const emptyForm = { eid: "", name: "", age: "", salary: "", designation: "" };
const numberFormat = new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 });

export default function App() {
  const [employees, setEmployees] = useState([]);
  const [form, setForm] = useState(emptyForm);
  const [editingId, setEditingId] = useState(null);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const nameInput = useRef(null);

  async function loadEmployees() {
    setLoading(true);
    setError("");
    try {
      setEmployees(await getEmployees());
    } catch (failure) {
      setError(failure.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { loadEmployees(); }, []);

  const term = search.trim().toLowerCase();
  const filtered = employees.filter((employee) =>
    Object.values(employee).join(" ").toLowerCase().includes(term),
  );
  const salary = employees.reduce((total, employee) => total + employee.salary, 0);
  const designations = new Set(employees.map((employee) => employee.designation)).size;
  const disabled = busy || loading;

  function resetForm() {
    setForm(emptyForm);
    setEditingId(null);
  }

  async function mutate(action, message, reset = false) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await action();
      setNotice(typeof message === "function" ? message(result) : message);
      if (reset) resetForm();
      await loadEmployees();
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  function onSubmit(event) {
    event.preventDefault();
    const employee = {
      eid: Number(form.eid), name: form.name.trim(), age: Number(form.age),
      salary: Number(form.salary), designation: form.designation.trim(),
    };
    if (!employee.name || !employee.designation) {
      setError("Name and designation cannot be blank.");
      return;
    }
    mutate(
      () => editingId === null ? createEmployee(employee) : updateEmployee(editingId, employee),
      editingId === null ? "Employee added." : "Employee updated.", true,
    );
  }

  function onEdit(employee) {
    setEditingId(employee.eid);
    setForm(Object.fromEntries(Object.entries(employee).map(([key, value]) => [key, value == null ? "" : String(value)])));
    setError("");
    setNotice("");
    nameInput.current?.focus();
    document.getElementById("employee-form")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  return (
    <main>
      <header className="topbar">
        <a className="brand" href="/"><span className="brand-mark"><Users size={20} /></span>PeopleDesk</a>
        <span className="topbar-label">People operations</span>
      </header>
      <div className="page">
        <section className="page-heading">
          <div><p className="eyebrow">Overview</p><h1>Employee directory</h1></div>
          <button className="primary" disabled={disabled} onClick={() => { resetForm(); nameInput.current?.focus(); }}><Plus size={17} />Add employee</button>
        </section>
        <section className="stats" aria-label="Directory summary">
          <article><span className="stat-icon green"><Users /></span><div><p>Total employees</p><strong>{loading ? "..." : employees.length}</strong></div></article>
          <article><span className="stat-icon blue"><Wallet /></span><div><p>Combined salary</p><strong>{loading ? "..." : numberFormat.format(salary)}</strong></div></article>
          <article><span className="stat-icon amber"><BriefcaseBusiness /></span><div><p>Designations</p><strong>{loading ? "..." : designations}</strong></div></article>
        </section>
        {error && <div className="feedback error" role="alert"><CircleAlert size={18} /><span>{error}</span><button className="icon-button" title="Dismiss error" aria-label="Dismiss error" onClick={() => setError("")}><X size={16} /></button></div>}
        {notice && <div className="feedback success" role="status"><Check size={18} /><span>{notice}</span><button className="icon-button" title="Dismiss notice" aria-label="Dismiss notice" onClick={() => setNotice("")}><X size={16} /></button></div>}
        <div className="workspace">
          <section className="directory" aria-labelledby="directory-title" aria-busy={loading}>
            <div className="section-heading"><h2 id="directory-title">All employees <span className="count">{employees.length}</span></h2><div className="tools">
              <button className="icon-button" title="Refresh employees" aria-label="Refresh employees" disabled={disabled} onClick={loadEmployees}><RefreshCw size={17} className={loading ? "spin" : ""} /></button>
              <button className="icon-button danger" title="Delete all employees" aria-label="Delete all employees" disabled={disabled || !employees.length} onClick={() => {
                if (window.confirm(`Permanently delete all ${employees.length} employees? This cannot be undone.`)) mutate(deleteAllEmployees, (result) => `${result.deleted_count} employees deleted.`, true);
              }}><Trash2 size={17} /></button>
            </div></div>
            <label className="search"><Search size={17} /><input type="search" aria-label="Search employees" placeholder="Search employees..." value={search} onChange={(event) => setSearch(event.target.value)} /></label>
            <div className="table-scroll"><table>
              <thead><tr><th>Employee</th><th>Age</th><th>Designation</th><th className="numeric">Salary</th><th><span className="sr-only">Actions</span></th></tr></thead>
              <tbody>{loading ? <tr><td colSpan="5" className="empty"><LoaderCircle className="spin" size={18} />Loading employees...</td></tr> : filtered.length ? filtered.map((employee) => <tr key={employee.eid}>
                <td><div className="employee"><span className="avatar">{employee.name.charAt(0).toUpperCase()}</span><div><strong>{employee.name}</strong><small>#{employee.eid}</small></div></div></td>
                <td>{employee.age ?? "Not set"}</td><td>{employee.designation}</td><td className="numeric">{numberFormat.format(employee.salary)}</td>
                <td><div className="tools"><button className="icon-button" aria-label={`Edit ${employee.name}`} title={`Edit ${employee.name}`} disabled={disabled} onClick={() => onEdit(employee)}><Pencil size={16} /></button><button className="icon-button danger" aria-label={`Delete ${employee.name}`} title={`Delete ${employee.name}`} disabled={disabled} onClick={() => {
                  if (window.confirm(`Permanently delete ${employee.name}?`)) mutate(() => deleteEmployee(employee.eid), "Employee deleted.", editingId === employee.eid);
                }}><Trash2 size={16} /></button></div></td>
              </tr>) : <tr><td colSpan="5" className="empty">{error ? "Directory unavailable." : search ? "No matching employees." : "No employees yet."}</td></tr>}</tbody>
            </table></div>
            <div className="table-footer"><span>{loading ? "Loading..." : `${filtered.length} of ${employees.length} employees`}</span>{error && <button className="secondary" disabled={disabled} onClick={loadEmployees}><RefreshCw size={14} />Retry</button>}</div>
          </section>
          <section className="editor" aria-labelledby="form-title">
            <div className="section-heading"><h2 id="form-title">{editingId === null ? "Add employee" : "Edit employee"}</h2>{editingId !== null && <button className="icon-button" title="Cancel editing" aria-label="Cancel editing" disabled={disabled} onClick={resetForm}><X size={17} /></button>}</div>
            <form id="employee-form" onSubmit={onSubmit}>
              <fieldset disabled={disabled}>
                <label>Employee ID<input name="eid" type="number" min="1" max="2147483647" step="1" required readOnly={editingId !== null} value={form.eid} onChange={(event) => setForm({ ...form, eid: event.target.value })} /></label>
                <label>Full name<input ref={nameInput} name="name" maxLength="50" required value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} /></label>
                <label>Age<input name="age" type="number" min="0" max="150" step="1" required value={form.age} onChange={(event) => setForm({ ...form, age: event.target.value })} /></label>
                <label>Designation<input name="designation" maxLength="50" required value={form.designation} onChange={(event) => setForm({ ...form, designation: event.target.value })} /></label>
                <label>Salary<input name="salary" type="number" min="0" step="any" required value={form.salary} onChange={(event) => setForm({ ...form, salary: event.target.value })} /></label>
                <button className="primary submit" type="submit">{busy ? <LoaderCircle size={17} className="spin" /> : editingId === null ? <Plus size={17} /> : <Check size={17} />}{busy ? "Saving..." : editingId === null ? "Add employee" : "Save changes"}</button>
              </fieldset>
            </form>
          </section>
        </div>
        <footer className="page-footer">PeopleDesk<span>Employee management</span></footer>
      </div>
    </main>
  );
}