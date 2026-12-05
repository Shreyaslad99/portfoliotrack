import { useState } from "react";
import { api } from "../api/client";

export default function TransactionForm({ portfolioId, onRecorded }) {
  const [symbol, setSymbol] = useState("AAPL");
  const [side, setSide] = useState("BUY");
  const [quantity, setQuantity] = useState("10");
  const [price, setPrice] = useState("");
  const [quoteNote, setQuoteNote] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleFetchQuote() {
    if (!symbol.trim()) return;
    setError("");
    setQuoteNote("Fetching quote...");
    try {
      const quote = await api.getMarketPrice(symbol);
      setPrice(String(quote.price));
      setQuoteNote(
        `Live ${quote.symbol}: $${quote.price.toFixed(2)} (${quote.source}${quote.cached ? ", cached" : ""})`
      );
    } catch (err) {
      setQuoteNote("");
      setError(err.message);
    }
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await api.createTransaction(portfolioId, {
        symbol: symbol.trim().toUpperCase(),
        side,
        quantity: Number(quantity),
        price: Number(price)
      });
      setQuoteNote("");
      onRecorded();
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="card" style={{ marginBottom: "1.25rem" }}>
      <h3 style={{ marginTop: 0, marginBottom: "0.75rem" }}>Record Transaction</h3>
      {error && <div className="alert-error">{error}</div>}
      <form onSubmit={handleSubmit}>
        <div className="tx-form-grid">
          <div>
            <label htmlFor="tx-symbol">Ticker Symbol</label>
            <input
              id="tx-symbol"
              type="text"
              required
              value={symbol}
              onChange={(e) => setSymbol(e.target.value.toUpperCase())}
              placeholder="AAPL"
            />
          </div>

          <div>
            <label htmlFor="tx-side">Side</label>
            <select id="tx-side" value={side} onChange={(e) => setSide(e.target.value)}>
              <option value="BUY">BUY</option>
              <option value="SELL">SELL</option>
            </select>
          </div>

          <div>
            <label htmlFor="tx-qty">Quantity</label>
            <input
              id="tx-qty"
              type="number"
              step="any"
              min="0.0001"
              required
              value={quantity}
              onChange={(e) => setQuantity(e.target.value)}
            />
          </div>

          <div>
            <label htmlFor="tx-price">Execution Price ($)</label>
            <input
              id="tx-price"
              type="number"
              step="any"
              min="0.0001"
              required
              value={price}
              onChange={(e) => setPrice(e.target.value)}
              placeholder="e.g. 225.00"
            />
          </div>

          <div style={{ display: "flex", gap: "0.5rem" }}>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={handleFetchQuote}
              title="Fetch current price from market_service"
            >
              Quote
            </button>
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? "Saving..." : "Submit Trade"}
            </button>
          </div>
        </div>
        {quoteNote && (
          <p style={{ margin: "0.5rem 0 0", fontSize: "0.84rem", color: "var(--muted)" }}>
            {quoteNote}
          </p>
        )}
      </form>
    </div>
  );
}
