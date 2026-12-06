const API_BASE = import.meta.env.VITE_API_URL || "";

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Request failed (${res.status})`);
  }
  return data;
}

export function fetchHealth() {
  return request("/api/health");
}

export function fetchPresets() {
  return request("/api/presets");
}

export function profileSql(sql) {
  return request("/api/profile", {
    method: "POST",
    body: JSON.stringify({ sql }),
  });
}

export function simulateIndexes(sql, indexDdls) {
  return request("/api/simulate", {
    method: "POST",
    body: JSON.stringify({ sql, index_ddls: indexDdls }),
  });
}
