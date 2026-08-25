const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "";
const USE_MOCK = import.meta.env.VITE_USE_MOCK === "true";

let mockState = {
  territories: [
    {
      territory_id: 1,
      territory_code: "EAST",
      territory_name: "East Territory",
      reps: 2,
      opps_with_revenue: 6,
      avg_commission: 4300,
      variance_commission: 2800.25,
      std_dev_commission: 52.9,
      spread_pct: 10.5
    },
    {
      territory_id: 2,
      territory_code: "WEST",
      territory_name: "West Territory",
      reps: 1,
      opps_with_revenue: 4,
      avg_commission: 3900,
      variance_commission: 2100.5,
      std_dev_commission: 45.83,
      spread_pct: 9.2
    }
  ],
  reps: [
    {
      id: 7,
      rep_id: 7,
      name: "John Doe",
      username: "john-doe",
      territory_id: 1,
      territory_code: "EAST",
      is_active: true,
      actual_commission: 6000,
      opportunities: [
        {
          opportunity_id: 15,
          opportunity_name: "Acme Deal",
          revenue: 200000,
          win_probability: 0.65
        },
        {
          opportunity_id: 19,
          opportunity_name: "Delta Expansion",
          revenue: 150000,
          win_probability: 0.57
        }
      ]
    },
    {
      id: 8,
      rep_id: 8,
      name: "NO-REP-07",
      username: "NO-REP-07",
      territory_id: 1,
      territory_code: "EAST",
      is_active: true,
      actual_commission: 4500,
      opportunities: [
        {
          opportunity_id: 22,
          opportunity_name: "Gamma Systems",
          revenue: 110000,
          win_probability: 0.72
        }
      ]
    },
    {
      id: 9,
      rep_id: 9,
      name: "Maria West",
      username: "maria-west",
      territory_id: 2,
      territory_code: "WEST",
      is_active: true,
      actual_commission: 3200,
      opportunities: []
    }
  ],
  users: [
    { id: 1, username: "admin", role: "admin", rep_id: null },
    { id: 2, username: "john-doe", role: "rep", rep_id: 7 },
    { id: 3, username: "NO-REP-07", role: "rep", rep_id: 8 },
    { id: 4, username: "maria-west", role: "rep", rep_id: 9 }
  ],
  passwords: {
    admin: "admin",
    "john-doe": "John Doe",
    "NO-REP-07": "NO-REP-07",
    "maria-west": "Maria West"
  }
};

const tokenForUser = (username) => `mock-token:${username}`;
const userFromToken = (token) => {
  if (!token || !token.startsWith("mock-token:")) {
    return null;
  }
  const username = token.slice("mock-token:".length);
  return mockState.users.find((user) => user.username === username) || null;
};

const withTerritoryMetrics = (rep) => {
  const territory = mockState.territories.find((item) => item.territory_id === rep.territory_id);
  return {
    rep_id: rep.rep_id,
    rep_name: rep.name,
    territory_id: rep.territory_id,
    territory_code: rep.territory_code,
    actual_commission: rep.actual_commission,
    territory_avg_commission: territory?.avg_commission ?? 0,
    territory_variance_commission: territory?.variance_commission ?? 0,
    territory_std_dev_commission: territory?.std_dev_commission ?? 0,
    territory_spread_pct: territory?.spread_pct ?? 0,
    opportunities: rep.opportunities
  };
};

async function mockRequest(path, { method = "GET", body, token } = {}) {
  await new Promise((resolve) => setTimeout(resolve, 120));

  if (path === "/api/auth/login" && method === "POST") {
    const username = body?.username;
    const password = body?.password;
    const user = mockState.users.find((item) => item.username === username);
    if (!user || mockState.passwords[username] !== password) {
      throw new Error("Invalid username or password");
    }
    return {
      access_token: tokenForUser(username),
      token_type: "bearer",
      user
    };
  }

  if (path === "/api/auth/me" && method === "GET") {
    const user = userFromToken(token);
    if (!user) {
      throw new Error("Invalid or expired token");
    }
    return user;
  }

  if (path === "/api/dashboard" && method === "GET") {
    const user = userFromToken(token);
    if (!user || user.role !== "admin") {
      throw new Error("Not authorized");
    }
    const reps = mockState.reps.map((rep) => ({
      id: rep.id,
      name: rep.name,
      username: rep.username,
      territory_id: rep.territory_id,
      territory_code: rep.territory_code,
      is_active: rep.is_active,
      actual_commission: rep.actual_commission,
      opportunities: rep.opportunities
    }));
    const territories = mockState.territories.map((territory) => ({
      ...territory,
      reps: reps.filter((rep) => rep.territory_id === territory.territory_id).length
    }));
    return { territories, reps };
  }

  if (path.startsWith("/api/reps/") && path.endsWith("/dashboard") && method === "GET") {
    const user = userFromToken(token);
    if (!user) {
      throw new Error("Not authorized");
    }
    const repId = Number(path.split("/")[3]);
    const rep = mockState.reps.find((item) => item.rep_id === repId);
    if (!rep) {
      throw new Error("Rep not found");
    }
    if (user.role === "rep" && user.rep_id !== repId) {
      throw new Error("Not authorized");
    }
    return withTerritoryMetrics(rep);
  }

  if (path === "/api/auth/register" && method === "POST") {
    const user = userFromToken(token);
    if (!user || user.role !== "admin") {
      throw new Error("Not authorized");
    }

    const repName = body?.rep_name?.trim();
    const territoryId = Number(body?.territory_id);
    if (!repName || !territoryId) {
      throw new Error("rep_name and territory_id are required");
    }

    const territory = mockState.territories.find((item) => item.territory_id === territoryId);
    if (!territory) {
      throw new Error("Invalid territory");
    }

    const providedUsername = body?.username?.trim();
    const defaultUsername = repName.toLowerCase().replace(/\s+/g, "-");
    const username = providedUsername || defaultUsername;

    if (mockState.users.some((item) => item.username === username)) {
      throw new Error("Username already exists");
    }
    if (mockState.reps.some((item) => item.name.toLowerCase() === repName.toLowerCase())) {
      throw new Error("Sales rep already exists");
    }

    const nextRepId = Math.max(...mockState.reps.map((item) => item.rep_id)) + 1;
    const nextUserId = Math.max(...mockState.users.map((item) => item.id)) + 1;
    const territoryCode = territory.territory_code;

    const rep = {
      id: nextRepId,
      rep_id: nextRepId,
      name: repName,
      username,
      territory_id: territoryId,
      territory_code: territoryCode,
      is_active: true,
      actual_commission: 0,
      opportunities: []
    };

    mockState.reps.push(rep);
    mockState.users.push({
      id: nextUserId,
      username,
      role: "rep",
      rep_id: nextRepId
    });
    mockState.passwords[username] = repName;

    return {
      id: nextUserId,
      username,
      role: "rep",
      rep_id: nextRepId,
      rep_name: repName,
      territory_id: territoryId,
      generated_password: repName
    };
  }

  if (path.startsWith("/api/auth/users/") && method === "DELETE") {
    const user = userFromToken(token);
    if (!user || user.role !== "admin") {
      throw new Error("Not authorized");
    }
    const repId = Number(path.split("/")[4]);
    const repIndex = mockState.reps.findIndex((item) => item.rep_id === repId);
    if (repIndex === -1) {
      throw new Error("User not found");
    }

    const rep = mockState.reps[repIndex];
    const userIndex = mockState.users.findIndex((item) => item.rep_id === rep.rep_id);
    if (userIndex !== -1) {
      mockState.users.splice(userIndex, 1);
    }
    delete mockState.passwords[rep.username];
    mockState.reps.splice(repIndex, 1);

    return {
      status: "deleted",
      rep_id: rep.rep_id,
      username: rep.username
    };
  }

  throw new Error(`Mock route not implemented: ${method} ${path}`);
}

const headers = (token, hasBody = false) => {
  const result = {};
  if (hasBody) {
    result["Content-Type"] = "application/json";
  }
  if (token) {
    result.Authorization = `Bearer ${token}`;
  }
  return result;
};

async function request(path, { method = "GET", body, token } = {}) {
  if (USE_MOCK) {
    return mockRequest(path, { method, body, token });
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    method,
    headers: headers(token, body !== undefined),
    body: body !== undefined ? JSON.stringify(body) : undefined
  });

  const data = await response
    .json()
    .catch(() => ({ detail: "Unexpected response from server" }));

  if (!response.ok) {
    const message =
      data?.detail ||
      data?.message ||
      `Request failed with status ${response.status}`;
    throw new Error(message);
  }

  return data;
}

export const api = {
  login: (username, password) =>
    request("/api/auth/login", {
      method: "POST",
      body: { username, password }
    }),
  me: (token) => request("/api/auth/me", { token }),
  getDashboard: (token) => request("/api/dashboard", { token }),
  getRepDashboard: (token, repId) => request(`/api/reps/${repId}/dashboard`, { token }),
  registerUser: (token, payload) =>
    request("/api/auth/register", { method: "POST", token, body: payload }),
  deleteUser: (token, repId) => request(`/api/auth/users/${repId}`, { method: "DELETE", token })
};
