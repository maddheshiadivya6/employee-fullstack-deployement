const base = (import.meta.env.VITE_API_URL || "").replace(/\/+$/, "");

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(`${base}${path}`, {
      ...options,
      headers: { "Content-Type": "application/json", ...options.headers },
      signal: AbortSignal.timeout(30000),
    });
  } catch {
    throw new Error("Unable to reach the server. Please try again.");
  }
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = Array.isArray(body.detail)
      ? body.detail.map((error) => `${error.loc.at(-1)}: ${error.msg}`).join("; ")
      : body.detail;
    throw new Error(detail || `Request failed (${response.status}).`);
  }
  return body;
}

export const getEmployees = () => request("/employees");
export const createEmployee = (employee) =>
  request("/employees", { method: "POST", body: JSON.stringify(employee) });
export const updateEmployee = (id, employee) =>
  request(`/employees/${id}`, { method: "PUT", body: JSON.stringify(employee) });
export const deleteEmployee = (id) => request(`/employees/${id}`, { method: "DELETE" });
export const deleteAllEmployees = () => request("/employees", { method: "DELETE" });