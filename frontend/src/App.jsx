import { useEffect, useState } from "react";
import { api, getStoredToken, setStoredToken } from "./api/client";
import AuthView from "./components/AuthView";
import Dashboard from "./components/Dashboard";
import TransactionForm from "./components/TransactionForm";

export default function App() {
  const [user, setUser] = useState(null);
  const [portfolios, setPortfolios] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [valuation, setValuation] = useState(null);
  const [transactions, setTransactions] = useState([]);
  const [newPortfolioName, setNewPortfolioName] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(Boolean(getStoredToken()));

  async function loadPortfolios(preferredId = null) {
    const list = await api.listPortfolios();
    setPortfolios(list);
    if (list.length === 0) {
      setSelectedId(null);
      setValuation(null);
      setTransactions([]);
      return;
    }
    const targetId =
      preferredId && list.some((p) => p.id === preferredId) ? preferredId : list[0].id;
    setSelectedId(targetId);
    await loadPortfolioDetails(targetId);
  }

  async function loadPortfolioDetails(portfolioId) {
    const [val, txs] = await Promise.all([
      api.getPortfolioValuation(portfolioId),
      api.listTransactions(portfolioId)
    ]);
    setValuation(val);
    setTransactions(txs);
  }

  useEffect(() => {
    const token = getStoredToken();
    if (!token) return;
    api
      .me()
      .then((me) => {
        setUser(me);
        return loadPortfolios();
      })
      .catch(() => {
        setStoredToken(null);
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, []);

  async function handleAuthenticated(token, userProfile) {
    setStoredToken(token);
    setUser(userProfile);
    setError("");
    await loadPortfolios();
  }

  function handleLogout() {
    setStoredToken(null);
    setUser(null);
    setPortfolios([]);
    setSelectedId(null);
    setValuation(null);
    setTransactions([]);
  }

  async function handleCreatePortfolio(e) {
    e.preventDefault();
    if (!newPortfolioName.trim()) return;
    setError("");
    try {
      const created = await api.createPortfolio({ name: newPortfolioName.trim() });
      setNewPortfolioName("");
      await loadPortfolios(created.id);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDeletePortfolio() {
    if (!selectedId) return;
    setError("");
    try {
      await api.deletePortfolio(selectedId);
      await loadPortfolios();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div>
      <header className="topbar">
        <div className="brand">
          <span>PortfolioTrack</span>
          <span className="brand-badge">Wealth Portal</span>
        </div>
        {user && (
          <div style={{ display: "flex", alignItems: "center", gap: "1rem" }}>
            <span style={{ fontSize: "0.9rem", opacity: 0.9 }}>{user.full_name}</span>
            <button type="button" className="btn btn-secondary" onClick={handleLogout}>
              Sign Out
            </button>
          </div>
        )}
      </header>

      <main className="container">
        {loading ? (
          <p>Loading session...</p>
        ) : !user ? (
          <AuthView onAuthenticated={handleAuthenticated} />
        ) : (
          <>
            {error && <div className="alert-error">{error}</div>}

            <div className="card toolbar">
              <div className="portfolio-pills">
                {portfolios.map((p) => (
                  <button
                    key={p.id}
                    type="button"
                    className={`pill ${p.id === selectedId ? "active" : ""}`}
                    onClick={() => {
                      setSelectedId(p.id);
                      loadPortfolioDetails(p.id);
                    }}
                  >
                    {p.name}
                  </button>
                ))}
                {selectedId && (
                  <button
                    type="button"
                    className="btn btn-danger"
                    onClick={handleDeletePortfolio}
                  >
                    Delete Selected
                  </button>
                )}
              </div>

              <form
                onSubmit={handleCreatePortfolio}
                style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}
              >
                <input
                  type="text"
                  placeholder="New portfolio name..."
                  value={newPortfolioName}
                  onChange={(e) => setNewPortfolioName(e.target.value)}
                  style={{ width: "210px" }}
                />
                <button type="submit" className="btn btn-primary">
                  + Portfolio
                </button>
              </form>
            </div>

            {selectedId ? (
              <>
                <TransactionForm
                  portfolioId={selectedId}
                  onRecorded={() => loadPortfolioDetails(selectedId)}
                />
                <Dashboard valuation={valuation} transactions={transactions} />
              </>
            ) : (
              <div className="card">
                <p style={{ margin: 0, color: "var(--muted)" }}>
                  Create your first portfolio above to start tracking holdings and P&amp;L.
                </p>
              </div>
            )}
          </>
        )}
      </main>
    </div>
  );
}
