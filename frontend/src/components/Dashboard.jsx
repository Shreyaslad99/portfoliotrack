import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis
} from "recharts";

const CHART_COLORS = ["#0f2942", "#0d7a5f", "#2e6f95", "#d97706", "#6d28d9", "#0891b2"];

function fmtCurrency(value) {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD"
  }).format(value ?? 0);
}

export default function Dashboard({ valuation, transactions }) {
  if (!valuation) return null;

  const {
    total_value,
    total_cost_basis,
    total_unrealized_pnl,
    total_realized_pnl,
    total_pnl_pct,
    holdings,
    performance
  } = valuation;

  const pieData = holdings.map((h) => ({
    name: h.symbol,
    value: h.market_value
  }));

  return (
    <>
      <div className="grid-4">
        <div className="card">
          <div className="kpi-label">Total Market Value</div>
          <div className="kpi-value">{fmtCurrency(total_value)}</div>
        </div>

        <div className="card">
          <div className="kpi-label">Cost Basis</div>
          <div className="kpi-value">{fmtCurrency(total_cost_basis)}</div>
        </div>

        <div className="card">
          <div className="kpi-label">Unrealized P&amp;L</div>
          <div className={`kpi-value ${total_unrealized_pnl >= 0 ? "positive" : "negative"}`}>
            {fmtCurrency(total_unrealized_pnl)} ({total_pnl_pct >= 0 ? "+" : ""}
            {total_pnl_pct.toFixed(2)}%)
          </div>
        </div>

        <div className="card">
          <div className="kpi-label">Realized P&amp;L</div>
          <div className={`kpi-value ${total_realized_pnl >= 0 ? "positive" : "negative"}`}>
            {fmtCurrency(total_realized_pnl)}
          </div>
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <h3 style={{ marginTop: 0 }}>Asset Allocation</h3>
          {pieData.length === 0 ? (
            <p style={{ color: "var(--muted)" }}>Record a BUY transaction to see allocation.</p>
          ) : (
            <div style={{ width: "100%", height: 270 }}>
              <ResponsiveContainer>
                <PieChart>
                  <Pie
                    data={pieData}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    innerRadius={55}
                    outerRadius={90}
                    paddingAngle={2}
                  >
                    {pieData.map((entry, idx) => (
                      <Cell key={entry.name} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip formatter={(val) => fmtCurrency(val)} />
                  <Legend />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="card">
          <h3 style={{ marginTop: 0 }}>Portfolio Value vs. Cost Basis</h3>
          {performance.length === 0 ? (
            <p style={{ color: "var(--muted)" }}>No valuation history yet.</p>
          ) : (
            <div style={{ width: "100%", height: 270 }}>
              <ResponsiveContainer>
                <AreaChart data={performance}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e4e7ec" />
                  <XAxis dataKey="date" tick={{ fontSize: 12 }} />
                  <YAxis tick={{ fontSize: 12 }} />
                  <Tooltip formatter={(val) => fmtCurrency(val)} />
                  <Legend />
                  <Area
                    type="monotone"
                    dataKey="portfolio_value"
                    name="Portfolio Value"
                    stroke="#0d7a5f"
                    fill="#0d7a5f"
                    fillOpacity={0.18}
                  />
                  <Area
                    type="monotone"
                    dataKey="invested_capital"
                    name="Invested Capital"
                    stroke="#0f2942"
                    fill="#0f2942"
                    fillOpacity={0.08}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      <div className="card" style={{ marginBottom: "1.25rem", overflowX: "auto" }}>
        <h3 style={{ marginTop: 0 }}>Holdings</h3>
        {holdings.length === 0 ? (
          <p style={{ color: "var(--muted)" }}>No open positions in this portfolio.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Symbol</th>
                <th className="text-right">Shares</th>
                <th className="text-right">Avg Cost</th>
                <th className="text-right">Live Price</th>
                <th className="text-right">Market Value</th>
                <th className="text-right">Unrealized P&amp;L</th>
                <th className="text-right">Allocation</th>
              </tr>
            </thead>
            <tbody>
              {holdings.map((h) => (
                <tr key={h.symbol}>
                  <td>
                    <strong>{h.symbol}</strong>
                  </td>
                  <td className="text-right">{h.quantity}</td>
                  <td className="text-right">{fmtCurrency(h.avg_cost)}</td>
                  <td className="text-right">{fmtCurrency(h.current_price)}</td>
                  <td className="text-right">{fmtCurrency(h.market_value)}</td>
                  <td
                    className={`text-right ${h.unrealized_pnl >= 0 ? "positive" : "negative"}`}
                  >
                    {fmtCurrency(h.unrealized_pnl)} ({h.unrealized_pnl_pct >= 0 ? "+" : ""}
                    {h.unrealized_pnl_pct.toFixed(2)}%)
                  </td>
                  <td className="text-right">{h.allocation_pct.toFixed(2)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="card" style={{ overflowX: "auto" }}>
        <h3 style={{ marginTop: 0 }}>Transaction Ledger</h3>
        {transactions.length === 0 ? (
          <p style={{ color: "var(--muted)" }}>No transactions recorded yet.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Date</th>
                <th>Symbol</th>
                <th>Side</th>
                <th className="text-right">Quantity</th>
                <th className="text-right">Price</th>
                <th className="text-right">Notional</th>
              </tr>
            </thead>
            <tbody>
              {transactions.map((tx) => (
                <tr key={tx.id}>
                  <td>{new Date(tx.executed_at).toLocaleDateString()}</td>
                  <td>
                    <strong>{tx.symbol}</strong>
                  </td>
                  <td>
                    <span className={tx.side === "BUY" ? "positive" : "negative"}>
                      {tx.side}
                    </span>
                  </td>
                  <td className="text-right">{tx.quantity}</td>
                  <td className="text-right">{fmtCurrency(tx.price)}</td>
                  <td className="text-right">{fmtCurrency(tx.quantity * tx.price)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </>
  );
}
