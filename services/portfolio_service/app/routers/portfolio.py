from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.portfolio import (
    PortfolioCreate,
    PortfolioResponse,
    PortfolioValuationResponse,
    TransactionCreate,
    TransactionResponse,
)
from app.services import portfolio_service

router = APIRouter(prefix="/portfolios", tags=["Portfolios"])


def get_current_user_id(x_user_id: int | None = Header(default=None, alias="X-User-Id")) -> int:
    """Extract the authenticated user ID forwarded by the API gateway."""
    if x_user_id is None or x_user_id <= 0:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid X-User-Id header.",
        )
    return x_user_id


@router.post("", response_model=PortfolioResponse, status_code=status.HTTP_201_CREATED)
def create_portfolio(
    payload: PortfolioCreate,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> PortfolioResponse:
    """Create a new portfolio for the authenticated user."""
    portfolio = portfolio_service.create_portfolio(db, user_id, payload)
    return PortfolioResponse.model_validate(portfolio)


@router.get("", response_model=list[PortfolioResponse])
def list_portfolios(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> list[PortfolioResponse]:
    """List all portfolios owned by the authenticated user."""
    portfolios = portfolio_service.list_portfolios(db, user_id)
    return [PortfolioResponse.model_validate(p) for p in portfolios]


@router.get("/{portfolio_id}", response_model=PortfolioValuationResponse)
def get_portfolio_valuation(
    portfolio_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> PortfolioValuationResponse:
    """Get a portfolio's live valuation, holdings, P&L, and performance series."""
    return portfolio_service.get_portfolio_valuation(db, user_id, portfolio_id)


@router.delete("/{portfolio_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_portfolio(
    portfolio_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> None:
    """Delete a portfolio owned by the authenticated user."""
    portfolio_service.delete_portfolio(db, user_id, portfolio_id)


@router.post(
    "/{portfolio_id}/transactions",
    response_model=TransactionResponse,
    status_code=status.HTTP_201_CREATED,
)
def record_transaction(
    portfolio_id: int,
    payload: TransactionCreate,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> TransactionResponse:
    """Record a buy or sell transaction for a portfolio."""
    tx = portfolio_service.record_transaction(db, user_id, portfolio_id, payload)
    return TransactionResponse.model_validate(tx)


@router.get("/{portfolio_id}/transactions", response_model=list[TransactionResponse])
def list_transactions(
    portfolio_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> list[TransactionResponse]:
    """List transactions for a portfolio."""
    txs = portfolio_service.list_transactions(db, user_id, portfolio_id)
    return [TransactionResponse.model_validate(tx) for tx in txs]
