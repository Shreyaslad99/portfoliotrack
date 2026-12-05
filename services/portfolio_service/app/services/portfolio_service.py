from dataclasses import dataclass
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.portfolio import Portfolio, Transaction
from app.schemas.portfolio import (
    HoldingSummary,
    PerformancePoint,
    PortfolioCreate,
    PortfolioResponse,
    PortfolioValuationResponse,
    TransactionCreate,
)
from app.services import market_client

ZERO_SHARE_EPSILON = 1e-9


@dataclass
class _PositionState:
    shares: float = 0.0
    total_cost: float = 0.0
    realized_pnl: float = 0.0

    @property
    def avg_cost(self) -> float:
        return self.total_cost / self.shares if self.shares > ZERO_SHARE_EPSILON else 0.0


def create_portfolio(db: Session, user_id: int, payload: PortfolioCreate) -> Portfolio:
    """Create a new portfolio owned by the given user."""
    portfolio = Portfolio(
        user_id=user_id,
        name=payload.name.strip(),
        description=payload.description.strip() if payload.description else None,
        base_currency=payload.base_currency,
    )
    db.add(portfolio)
    db.commit()
    db.refresh(portfolio)
    return portfolio


def list_portfolios(db: Session, user_id: int) -> list[Portfolio]:
    """Return all portfolios owned by the given user."""
    return (
        db.query(Portfolio)
        .filter(Portfolio.user_id == user_id)
        .order_by(Portfolio.created_at.desc(), Portfolio.id.desc())
        .all()
    )


def get_user_portfolio(db: Session, user_id: int, portfolio_id: int) -> Portfolio:
    """Fetch a portfolio and verify ownership."""
    portfolio = (
        db.query(Portfolio)
        .filter(Portfolio.id == portfolio_id, Portfolio.user_id == user_id)
        .first()
    )
    if portfolio is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Portfolio {portfolio_id} not found.",
        )
    return portfolio


def delete_portfolio(db: Session, user_id: int, portfolio_id: int) -> None:
    """Delete a user's portfolio and its transactions."""
    portfolio = get_user_portfolio(db, user_id, portfolio_id)
    db.delete(portfolio)
    db.commit()


def _compute_positions(
    transactions: list[Transaction],
) -> tuple[dict[str, _PositionState], list[PerformancePoint]]:
    """Replay transactions chronologically using average cost basis."""
    positions: dict[str, _PositionState] = {}
    last_trade_price: dict[str, float] = {}
    performance: list[PerformancePoint] = []

    ordered = sorted(transactions, key=lambda tx: (tx.executed_at, tx.id))
    for tx in ordered:
        state = positions.setdefault(tx.symbol, _PositionState())
        if tx.side == "BUY":
            state.total_cost += tx.quantity * tx.price
            state.shares += tx.quantity
        elif tx.side == "SELL":
            if tx.quantity > state.shares + ZERO_SHARE_EPSILON:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"Cannot sell {tx.quantity} shares of {tx.symbol}; "
                        f"only {round(state.shares, 6)} held."
                    ),
                )
            avg_cost = state.avg_cost
            state.realized_pnl += (tx.price - avg_cost) * tx.quantity
            state.total_cost -= avg_cost * tx.quantity
            state.shares -= tx.quantity
            if state.shares <= ZERO_SHARE_EPSILON:
                state.shares = 0.0
                state.total_cost = 0.0

        last_trade_price[tx.symbol] = tx.price
        invested = sum(pos.total_cost for pos in positions.values())
        mark_value = sum(
            pos.shares * last_trade_price.get(sym, pos.avg_cost)
            for sym, pos in positions.items()
            if pos.shares > ZERO_SHARE_EPSILON
        )
        performance.append(
            PerformancePoint(
                date=tx.executed_at.strftime("%Y-%m-%d"),
                invested_capital=round(invested, 2),
                portfolio_value=round(mark_value, 2),
            )
        )

    return positions, performance


def record_transaction(
    db: Session,
    user_id: int,
    portfolio_id: int,
    payload: TransactionCreate,
) -> Transaction:
    """Validate and record a buy or sell transaction on a portfolio."""
    portfolio = get_user_portfolio(db, user_id, portfolio_id)

    # Ensure symbol is recognized by market_service before persisting.
    market_client.validate_and_get_price(payload.symbol)

    existing_txs = (
        db.query(Transaction)
        .filter(Transaction.portfolio_id == portfolio.id)
        .order_by(Transaction.executed_at.asc(), Transaction.id.asc())
        .all()
    )
    positions, _ = _compute_positions(existing_txs)

    if payload.side == "SELL":
        held = positions.get(payload.symbol, _PositionState()).shares
        if payload.quantity > held + ZERO_SHARE_EPSILON:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Insufficient {payload.symbol} shares: attempted to sell "
                    f"{payload.quantity}, but only {round(held, 6)} held."
                ),
            )

    tx = Transaction(
        portfolio_id=portfolio.id,
        symbol=payload.symbol,
        side=payload.side,
        quantity=payload.quantity,
        price=payload.price,
        executed_at=payload.executed_at or datetime.now(timezone.utc),
    )
    db.add(tx)
    db.commit()
    db.refresh(tx)
    return tx


def list_transactions(db: Session, user_id: int, portfolio_id: int) -> list[Transaction]:
    """List all transactions for a user's portfolio."""
    portfolio = get_user_portfolio(db, user_id, portfolio_id)
    return (
        db.query(Transaction)
        .filter(Transaction.portfolio_id == portfolio.id)
        .order_by(Transaction.executed_at.desc(), Transaction.id.desc())
        .all()
    )


def get_portfolio_valuation(
    db: Session,
    user_id: int,
    portfolio_id: int,
) -> PortfolioValuationResponse:
    """Compute live holdings valuation, P&L, and allocation for a portfolio."""
    portfolio = get_user_portfolio(db, user_id, portfolio_id)
    txs = (
        db.query(Transaction)
        .filter(Transaction.portfolio_id == portfolio.id)
        .order_by(Transaction.executed_at.asc(), Transaction.id.asc())
        .all()
    )
    positions, performance = _compute_positions(txs)

    open_symbols = [sym for sym, pos in positions.items() if pos.shares > ZERO_SHARE_EPSILON]
    live_prices = market_client.get_batch_prices(open_symbols) if open_symbols else {}

    raw_holdings: list[dict] = []
    total_value = 0.0
    total_cost_basis = 0.0
    total_unrealized_pnl = 0.0
    total_realized_pnl = sum(pos.realized_pnl for pos in positions.values())

    for sym in sorted(open_symbols):
        pos = positions[sym]
        current_price = live_prices.get(sym, pos.avg_cost)
        market_value = pos.shares * current_price
        cost_basis = pos.total_cost
        unrealized_pnl = market_value - cost_basis
        unrealized_pnl_pct = (unrealized_pnl / cost_basis * 100.0) if cost_basis > 0 else 0.0

        total_value += market_value
        total_cost_basis += cost_basis
        total_unrealized_pnl += unrealized_pnl

        raw_holdings.append(
            {
                "symbol": sym,
                "quantity": round(pos.shares, 6),
                "avg_cost": round(pos.avg_cost, 4),
                "current_price": round(current_price, 4),
                "market_value": round(market_value, 2),
                "cost_basis": round(cost_basis, 2),
                "unrealized_pnl": round(unrealized_pnl, 2),
                "unrealized_pnl_pct": round(unrealized_pnl_pct, 2),
                "realized_pnl": round(pos.realized_pnl, 2),
            }
        )

    holdings = [
        HoldingSummary(
            **item,
            allocation_pct=round((item["market_value"] / total_value * 100.0), 2)
            if total_value > 0
            else 0.0,
        )
        for item in raw_holdings
    ]

    if performance:
        today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        performance.append(
            PerformancePoint(
                date=today_str,
                invested_capital=round(total_cost_basis, 2),
                portfolio_value=round(total_value, 2),
            )
        )

    total_pnl = total_unrealized_pnl + total_realized_pnl
    total_pnl_pct = (total_unrealized_pnl / total_cost_basis * 100.0) if total_cost_basis > 0 else 0.0

    return PortfolioValuationResponse(
        portfolio=PortfolioResponse.model_validate(portfolio),
        total_value=round(total_value, 2),
        total_cost_basis=round(total_cost_basis, 2),
        total_unrealized_pnl=round(total_unrealized_pnl, 2),
        total_realized_pnl=round(total_realized_pnl, 2),
        total_pnl=round(total_pnl, 2),
        total_pnl_pct=round(total_pnl_pct, 2),
        holdings=holdings,
        performance=performance,
    )
