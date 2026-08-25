import { useEffect, useMemo, useState } from "react";
import { api } from "./api";

const TABS = [
  { id: "overview", label: "Overview" },
  { id: "users", label: "Users by Territory" },
  { id: "rep-view", label: "Sales Rep View" },
  { id: "user-management", label: "User Management" }
];

const currency = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2
});

const number2 = new Intl.NumberFormat("en-US", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2
});

function fmtCurrency(value) {
  const safe = Number(value ?? 0);
  return currency.format(Number.isFinite(safe) ? safe : 0);
}

function fmtNumber(value) {
  const safe = Number(value ?? 0);
  return number2.format(Number.isFinite(safe) ? safe : 0);
}

function App() {
  const [theme, setTheme] = useState(() => localStorage.getItem("theme") || "light");
  const [token, setToken] = useState(() => localStorage.getItem("auth_token"));
  const [user, setUser] = useState(null);
  const [bootLoading, setBootLoading] = useState(true);
  const [authLoading, setAuthLoading] = useState(false);
  const [authError, setAuthError] = useState("");
  const [activeTab, setActiveTab] = useState("overview");
  const [dashboard, setDashboard] = useState(null);
  const [repDashboard, setRepDashboard] = useState(null);
  const [selectedRepId, setSelectedRepId] = useState("");
  const [loadingData, setLoadingData] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [dataError, setDataError] = useState("");
  const [lastUpdated, setLastUpdated] = useState(null);
  const [createUserForm, setCreateUserForm] = useState({
    username: "",
    rep_name: "",
    territory_id: ""
  });
  const [createUserLoading, setCreateUserLoading] = useState(false);
  const [createUserMessage, setCreateUserMessage] = useState("");
  const [createUserError, setCreateUserError] = useState("");
  const [userManagementMode, setUserManagementMode] = useState("create");
  const [deleteUserLoadingId, setDeleteUserLoadingId] = useState("");
  const [deleteUserMessage, setDeleteUserMessage] = useState("");
  const [deleteUserError, setDeleteUserError] = useState("");
  const [loginForm, setLoginForm] = useState({ username: "", password: "" });

  const isAdmin = user?.role === "admin";
  const isRep = user?.role === "rep";

  useEffect(() => {
    document.body.classList.toggle("dark", theme === "dark");
    localStorage.setItem("theme", theme);
  }, [theme]);

  const clearAuth = () => {
    localStorage.removeItem("auth_token");
    setToken(null);
    setUser(null);
    setDashboard(null);
    setRepDashboard(null);
    setSelectedRepId("");
    setLastUpdated(null);
  };

  const refreshData = async (isManual = false, overrideUser = user, overrideToken = token) => {
    if (!overrideUser || !overrideToken) {
      return;
    }
    setDataError("");
    if (isManual) {
      setRefreshing(true);
    } else {
      setLoadingData(true);
    }
    try {
      if (overrideUser.role === "admin") {
        const data = await api.getDashboard(overrideToken);
        setDashboard(data);
        const reps = data?.reps ?? [];
        const fallbackRepId = reps[0]?.id ? String(reps[0].id) : "";
        const selectedStillExists = reps.some((rep) => String(rep.id) === String(selectedRepId));
        const nextRepId = selectedStillExists ? selectedRepId : fallbackRepId;
        if (nextRepId) {
          setSelectedRepId(String(nextRepId));
          const repData = await api.getRepDashboard(overrideToken, nextRepId);
          setRepDashboard(repData);
        } else {
          setRepDashboard(null);
          setSelectedRepId("");
        }
      } else if (overrideUser.role === "rep" && overrideUser.rep_id) {
        const repData = await api.getRepDashboard(overrideToken, overrideUser.rep_id);
        setRepDashboard(repData);
      }
      setLastUpdated(new Date());
    } catch (error) {
      setDataError(error.message || "Failed to load dashboard data");
    } finally {
      setLoadingData(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    const bootstrap = async () => {
      if (!token) {
        setBootLoading(false);
        return;
      }
      try {
        const me = await api.me(token);
        setUser(me);
        await refreshData(false, me, token);
      } catch (_error) {
        clearAuth();
      } finally {
        setBootLoading(false);
      }
    };
    bootstrap();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const onLogin = async (event) => {
    event.preventDefault();
    setAuthLoading(true);
    setAuthError("");
    try {
      const result = await api.login(loginForm.username.trim(), loginForm.password);
      localStorage.setItem("auth_token", result.access_token);
      setToken(result.access_token);
      setUser(result.user);
      await refreshData(false, result.user, result.access_token);
    } catch (error) {
      setAuthError(error.message || "Login failed");
    } finally {
      setAuthLoading(false);
      setBootLoading(false);
    }
  };

  const onRefresh = async () => {
    await refreshData(true);
  };

  const onRepSelect = async (repId) => {
    setSelectedRepId(repId);
    if (!repId || !token) {
      setRepDashboard(null);
      return;
    }
    setDataError("");
    setLoadingData(true);
    try {
      const data = await api.getRepDashboard(token, repId);
      setRepDashboard(data);
      setLastUpdated(new Date());
    } catch (error) {
      setDataError(error.message || "Failed to load rep dashboard");
    } finally {
      setLoadingData(false);
    }
  };

  const onCreateUser = async (event) => {
    event.preventDefault();
    setCreateUserError("");
    setCreateUserMessage("");
    if (!createUserForm.rep_name.trim() || !createUserForm.territory_id) {
      setCreateUserError("Sales rep name and territory are required");
      return;
    }
    if (!token) {
      setCreateUserError("You are not authenticated");
      return;
    }
    setCreateUserLoading(true);
    try {
      const payload = {
        rep_name: createUserForm.rep_name.trim(),
        territory_id: createUserForm.territory_id
      };
      if (createUserForm.username.trim()) {
        payload.username = createUserForm.username.trim();
      }
      const result = await api.registerUser(token, payload);
      setCreateUserMessage(
        `Created rep ${result.rep_name} | username: ${result.username} | password: ${result.generated_password}`
      );
      setCreateUserForm({ username: "", rep_name: "", territory_id: "" });
      await refreshData();
    } catch (error) {
      setCreateUserError(error.message || "Failed to create user");
    } finally {
      setCreateUserLoading(false);
    }
  };

  const onDeleteUser = async (repId, repName) => {
    if (!token) {
      setDeleteUserError("You are not authenticated");
      return;
    }
    setDeleteUserError("");
    setDeleteUserMessage("");
    setDeleteUserLoadingId(String(repId));
    try {
      await api.deleteUser(token, repId);
      setDeleteUserMessage(`Deleted user for rep ${repName}`);
      await refreshData();
    } catch (error) {
      setDeleteUserError(error.message || "Failed to delete user");
    } finally {
      setDeleteUserLoadingId("");
    }
  };

  const groupedUsers = useMemo(() => {
    const reps = dashboard?.reps ?? [];
    return reps.reduce((acc, rep) => {
      const key = `${rep.territory_id}-${rep.territory_code ?? "UNKNOWN"}`;
      if (!acc[key]) {
        acc[key] = {
          territoryId: rep.territory_id,
          territoryCode: rep.territory_code ?? "UNKNOWN",
          users: []
        };
      }
      acc[key].users.push(rep);
      return acc;
    }, {});
  }, [dashboard]);

  const overviewKpis = useMemo(() => {
    const territories = dashboard?.territories ?? [];
    const reps = dashboard?.reps ?? [];
    const totalCommission = reps.reduce(
      (sum, rep) => sum + Number(rep.actual_commission ?? 0),
      0
    );
    const revenueOpps = territories.reduce(
      (sum, territory) => sum + Number(territory.opps_with_revenue ?? 0),
      0
    );
    return {
      territories: territories.length,
      activeReps: reps.filter((rep) => rep.is_active).length,
      revenueOpps,
      totalCommission
    };
  }, [dashboard]);

  if (bootLoading) {
    return <div className="screen-center">Checking session...</div>;
  }

  if (!user) {
    return (
      <div className="auth-wrap">
        <form className="card auth-card" onSubmit={onLogin}>
          <h1>Opportunity Distribution</h1>
          <p className="muted">Sign in with your admin or rep credentials.</p>
          <label>
            Username
            <input
              value={loginForm.username}
              onChange={(event) =>
                setLoginForm((prev) => ({ ...prev, username: event.target.value }))
              }
              autoComplete="username"
              required
            />
          </label>
          <label>
            Password
            <input
              type="password"
              value={loginForm.password}
              onChange={(event) =>
                setLoginForm((prev) => ({ ...prev, password: event.target.value }))
              }
              autoComplete="current-password"
              required
            />
          </label>
          {authError ? <p className="error">{authError}</p> : null}
          <button className="btn btn-primary" type="submit" disabled={authLoading}>
            {authLoading ? "Signing in..." : "Sign In"}
          </button>
        </form>
      </div>
    );
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div>
          <h1>Opportunity Distribution Dashboard</h1>
          <p className="muted">
            Signed in as <strong>{user.username}</strong> ({user.role})
          </p>
        </div>
        <div className="topbar-actions">
          <span className="updated">
            Last updated: {lastUpdated ? lastUpdated.toLocaleString() : "—"}
          </span>
          <button className="btn btn-ghost" onClick={onRefresh} disabled={refreshing}>
            {refreshing ? "Refreshing..." : "Refresh Data"}
          </button>
          <button
            className="btn btn-ghost"
            onClick={() => setTheme((prev) => (prev === "light" ? "dark" : "light"))}
          >
            {theme === "light" ? "Dark Mode" : "Light Mode"}
          </button>
          <button className="btn btn-primary" onClick={clearAuth}>
            Logout
          </button>
        </div>
      </header>

      {dataError ? <div className="banner error">{dataError}</div> : null}
      {loadingData ? <div className="banner">Loading dashboard...</div> : null}

      {isAdmin ? (
        <main>
          <nav className="tabbar">
            {TABS.map((tab) => (
              <button
                key={tab.id}
                className={`tab ${activeTab === tab.id ? "active" : ""}`}
                onClick={() => setActiveTab(tab.id)}
              >
                {tab.label}
              </button>
            ))}
          </nav>

          {activeTab === "overview" && (
            <section className="section">
              <div className="kpi-grid">
                <article className="card kpi-card">
                  <h3>Territories</h3>
                  <p>{overviewKpis.territories}</p>
                </article>
                <article className="card kpi-card">
                  <h3>Active Reps</h3>
                  <p>{overviewKpis.activeReps}</p>
                </article>
                <article className="card kpi-card">
                  <h3>Revenue-Eligible Opps</h3>
                  <p>{overviewKpis.revenueOpps}</p>
                </article>
                <article className="card kpi-card">
                  <h3>Total Commission</h3>
                  <p>{fmtCurrency(overviewKpis.totalCommission)}</p>
                </article>
              </div>

              <div className="card table-card">
                <h2>Territory Metrics</h2>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Territory</th>
                        <th>Reps</th>
                        <th>Opp (Revenue Present)</th>
                        <th>Avg Commission</th>
                        <th>Variance</th>
                        <th>Std Dev</th>
                        <th>Spread %</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(dashboard?.territories ?? []).map((territory) => (
                        <tr key={territory.territory_id}>
                          <td>
                            <strong>{territory.territory_code}</strong> -{" "}
                            {territory.territory_name}
                          </td>
                          <td>{territory.reps}</td>
                          <td>{territory.opps_with_revenue}</td>
                          <td>{fmtCurrency(territory.avg_commission)}</td>
                          <td>{fmtNumber(territory.variance_commission)}</td>
                          <td>{fmtNumber(territory.std_dev_commission)}</td>
                          <td>{fmtNumber(territory.spread_pct)}%</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </section>
          )}

          {activeTab === "users" && (
            <section className="section">
              {Object.values(groupedUsers).length === 0 ? (
                <div className="card">No reps found.</div>
              ) : (
                Object.values(groupedUsers).map((group) => (
                  <div className="card table-card" key={group.territoryId}>
                    <h2>
                      {group.territoryCode} <span className="chip">{group.users.length} users</span>
                    </h2>
                    <div className="table-wrap">
                      <table>
                        <thead>
                          <tr>
                            <th>Rep Name</th>
                            <th>Username</th>
                            <th>Commission</th>
                          </tr>
                        </thead>
                        <tbody>
                          {group.users.map((rep) => (
                            <tr key={rep.id}>
                              <td>{rep.name}</td>
                              <td>{rep.username}</td>
                              <td>{fmtCurrency(rep.actual_commission)}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                ))
              )}
            </section>
          )}

          {activeTab === "rep-view" && (
            <section className="section">
              <div className="card form-inline">
                <label>
                  Sales Rep
                  <select
                    value={selectedRepId}
                    onChange={(event) => onRepSelect(event.target.value)}
                  >
                    <option value="">Select a rep</option>
                    {(dashboard?.reps ?? []).map((rep) => (
                      <option key={rep.id} value={rep.id}>
                        {rep.name} ({rep.username})
                      </option>
                    ))}
                  </select>
                </label>
              </div>

              {repDashboard ? <RepDashboardPanel repDashboard={repDashboard} /> : null}
            </section>
          )}

          {activeTab === "user-management" && (
            <section className="section">
              <div className="tabbar subtabbar">
                <button
                  className={`tab ${userManagementMode === "create" ? "active" : ""}`}
                  onClick={() => setUserManagementMode("create")}
                >
                  Create User
                </button>
                <button
                  className={`tab ${userManagementMode === "delete" ? "active" : ""}`}
                  onClick={() => setUserManagementMode("delete")}
                >
                  Delete User
                </button>
              </div>

              {userManagementMode === "create" ? (
                <form className="card create-form" onSubmit={onCreateUser}>
                  <h2>Create Sales Rep User</h2>
                  <label>
                    Username (optional)
                    <input
                      value={createUserForm.username}
                      onChange={(event) =>
                        setCreateUserForm((prev) => ({ ...prev, username: event.target.value }))
                      }
                      placeholder="optional-custom-username"
                    />
                  </label>
                  <label>
                    Sales Rep Name
                    <input
                      value={createUserForm.rep_name}
                      onChange={(event) =>
                        setCreateUserForm((prev) => ({ ...prev, rep_name: event.target.value }))
                      }
                      placeholder="John Doe"
                      required
                    />
                  </label>
                  <label>
                    Territory
                    <select
                      value={createUserForm.territory_id}
                      onChange={(event) =>
                        setCreateUserForm((prev) => ({ ...prev, territory_id: event.target.value }))
                      }
                      required
                    >
                      <option value="">Select territory</option>
                      {(dashboard?.territories ?? []).map((territory) => (
                        <option key={territory.territory_id} value={territory.territory_id}>
                          {territory.territory_code} - {territory.territory_name}
                        </option>
                      ))}
                    </select>
                  </label>
                  {createUserError ? <p className="error">{createUserError}</p> : null}
                  {createUserMessage ? <p className="success">{createUserMessage}</p> : null}
                  <button className="btn btn-primary" disabled={createUserLoading} type="submit">
                    {createUserLoading ? "Creating..." : "Create User"}
                  </button>
                </form>
              ) : (
                <div className="card table-card">
                  <h2>Delete User</h2>
                  <p className="muted">Delete removes rep login access from the platform.</p>
                  {deleteUserError ? <p className="error">{deleteUserError}</p> : null}
                  {deleteUserMessage ? <p className="success">{deleteUserMessage}</p> : null}
                  <div className="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>Rep Name</th>
                          <th>Username</th>
                          <th>Territory</th>
                          <th>Commission</th>
                          <th>Action</th>
                        </tr>
                      </thead>
                      <tbody>
                        {(dashboard?.reps ?? []).map((rep) => (
                          <tr key={rep.id}>
                            <td>{rep.name}</td>
                            <td>{rep.username}</td>
                            <td>{rep.territory_code}</td>
                            <td>{fmtCurrency(rep.actual_commission)}</td>
                            <td>
                              <button
                                className="btn btn-danger"
                                onClick={() => onDeleteUser(rep.id, rep.name)}
                                disabled={deleteUserLoadingId === String(rep.id)}
                                type="button"
                              >
                                {deleteUserLoadingId === String(rep.id) ? "Deleting..." : "Delete"}
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </section>
          )}
        </main>
      ) : null}

      {isRep && repDashboard ? (
        <main className="section">
          <RepDashboardPanel repDashboard={repDashboard} repOnly />
        </main>
      ) : null}
    </div>
  );
}

function RepDashboardPanel({ repDashboard, repOnly = false }) {
  return (
    <>
      <div className="kpi-grid">
        <article className="card kpi-card">
          <h3>Rep</h3>
          <p>{repDashboard.rep_name}</p>
        </article>
        <article className="card kpi-card">
          <h3>Territory</h3>
          <p>{repDashboard.territory_code}</p>
        </article>
        <article className="card kpi-card">
          <h3>Actual Commission</h3>
          <p>{fmtCurrency(repDashboard.actual_commission)}</p>
        </article>
        <article className="card kpi-card">
          <h3>Territory Avg Commission</h3>
          <p>{fmtCurrency(repDashboard.territory_avg_commission)}</p>
        </article>
      </div>

      <div className="card summary-card">
        <h2>{repOnly ? "Your Territory Summary" : "Territory Summary"}</h2>
        <div className="summary-grid">
          <div>
            <span className="muted">Variance</span>
            <strong>{fmtNumber(repDashboard.territory_variance_commission)}</strong>
          </div>
          <div>
            <span className="muted">Std Dev</span>
            <strong>{fmtNumber(repDashboard.territory_std_dev_commission)}</strong>
          </div>
          <div>
            <span className="muted">Spread</span>
            <strong>{fmtNumber(repDashboard.territory_spread_pct)}%</strong>
          </div>
        </div>
      </div>

      <div className="card table-card">
        <h2>Assigned Opportunities</h2>
        {repDashboard.opportunities?.length ? (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Opportunity</th>
                  <th>Revenue</th>
                  <th>Win Probability</th>
                </tr>
              </thead>
              <tbody>
                {repDashboard.opportunities.map((opportunity) => (
                  <tr key={opportunity.opportunity_id}>
                    <td>{opportunity.opportunity_name}</td>
                    <td>{fmtCurrency(opportunity.revenue)}</td>
                    <td>{fmtNumber(opportunity.win_probability * 100)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="muted">No opportunities assigned</p>
        )}
      </div>
    </>
  );
}

export default App;
