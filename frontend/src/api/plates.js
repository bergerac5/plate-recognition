import { scanListSchema, scanSchema } from "../schemas/plate";

const API = import.meta.env.VITE_API_URL.replace(/\/+$/, "");

function errorMessage(body) {
  if (body.errors) {
    const first = Object.values(body.errors).flat()[0];
    if (first) return String(first);
  }
  return body.message || "Something went wrong";
}

async function request(url, options) {
  let res;
  try {
    res = await fetch(url, options);
  } catch {
    throw new Error("Cannot reach the server. Is the backend running?");
  }
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(errorMessage(body));
  return body;
}

function parse(schema, value, body) {
  const parsed = schema.safeParse(value);
  if (!parsed.success) {
    console.error("Response validation failed:", parsed.error.issues, body);
    throw new Error("Unexpected response from the server");
  }
  return parsed.data;
}

export async function scanPlate(file) {
  const form = new FormData();
  form.append("image", file);
  const body = await request(`${API}/plates/`, { method: "POST", body: form });
  return parse(scanSchema, body.data, body);
}

export async function updatePlate(id, plateNumber) {
  const body = await request(`${API}/plates/${id}/`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ plate_number: plateNumber }),
  });
  return parse(scanSchema, body.data, body);
}

export async function listScans({ search, corrected, minConfidence, dateFrom, dateTo, ordering, page, pageSize }) {
  const q = new URLSearchParams({ page, page_size: pageSize, ordering });
  if (search) q.set("search", search);
  if (corrected) q.set("corrected", corrected);
  if (minConfidence) q.set("min_confidence", minConfidence);
  if (dateFrom) q.set("date_from", dateFrom);
  if (dateTo) q.set("date_to", dateTo);
  const body = await request(`${API}/plates/?${q}`);
  return parse(scanListSchema, body, body);
}

export async function deleteScan(id) {
  await request(`${API}/plates/${id}/`, { method: "DELETE" });
}

export async function getScan(id) {
  const body = await request(`${API}/plates/${id}/`);
  return parse(scanSchema, body.data, body);
}