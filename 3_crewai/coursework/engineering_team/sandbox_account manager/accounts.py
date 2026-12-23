from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Any


@dataclass
class Transaction:
    time: str
    type: str
    symbol: str
    quantity: int
    price: float
    amount: float
    balance_change: float
    note: str = ""


@dataclass
class Position:
    symbol: str
    quantity: int = 0
    avg_cost: float = 0.0
    market_price: float = 0.0

    @property
    def market_value(self) -> float:
        return self.quantity * self.market_price

    @property
    def unrealized_pnl(self) -> float:
        return (self.market_price - self.avg_cost) * self.quantity

    @property
    def unrealized_pnl_pct(self) -> float:
        if self.quantity <= 0 or self.avg_cost == 0:
            return 0.0
        return (self.market_price - self.avg_cost) / self.avg_cost


class AccountStore:
    def __init__(self) -> None:
        self.accounts: dict[str, dict[str, Any]] = {}

    def ensure(self, username: str) -> dict[str, Any]:
        if username not in self.accounts:
            self.accounts[username] = {
                "cash": 0.0,
                "positions": {},
                "transactions": [],
            }
        return self.accounts[username]


_STORE = AccountStore()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def create_account(username: str) -> dict[str, Any]:
    if not username or not username.strip():
        raise ValueError("username is required")
    username = username.strip()
    if username in _STORE.accounts:
        raise ValueError("account already exists")
    _STORE.accounts[username] = {"cash": 0.0, "positions": {}, "transactions": []}
    return {"username": username, "created": True}


def list_accounts() -> list[str]:
    return sorted(_STORE.accounts.keys())


def deposit(username: str, amount: float) -> dict[str, Any]:
    if amount is None or amount <= 0:
        raise ValueError("amount must be positive")
    acc = _STORE.ensure(username)
    acc["cash"] += float(amount)
    acc["transactions"].append(
        asdict(Transaction(_now(), "deposit", "", 0, 0.0, float(amount), float(amount), "deposit"))
    )
    return {"username": username, "cash": acc["cash"]}


def withdraw(username: str, amount: float) -> dict[str, Any]:
    if amount is None or amount <= 0:
        raise ValueError("amount must be positive")
    acc = _STORE.ensure(username)
    if acc["cash"] < amount:
        raise ValueError("insufficient cash")
    acc["cash"] -= float(amount)
    acc["transactions"].append(
        asdict(Transaction(_now(), "withdraw", "", 0, 0.0, float(amount), -float(amount), "withdraw"))
    )
    return {"username": username, "cash": acc["cash"]}


def buy_stock(username: str, symbol: str, quantity: int, price: float | None = None) -> dict[str, Any]:
    if not symbol or not symbol.strip():
        raise ValueError("symbol required")
    if quantity is None or quantity <= 0:
        raise ValueError("quantity must be positive")
    if price is None or price <= 0:
        raise ValueError("price must be positive")
    acc = _STORE.ensure(username)
    cost = float(quantity) * float(price)
    if acc["cash"] < cost:
        raise ValueError("insufficient cash")
    pos = acc["positions"].get(symbol.upper(), {"quantity": 0, "avg_cost": 0.0, "market_price": float(price)})
    new_qty = pos["quantity"] + int(quantity)
    new_avg = ((pos["quantity"] * pos["avg_cost"]) + cost) / new_qty
    pos.update({"quantity": new_qty, "avg_cost": new_avg, "market_price": float(price)})
    acc["positions"][symbol.upper()] = pos
    acc["cash"] -= cost
    acc["transactions"].append(
        asdict(Transaction(_now(), "buy", symbol.upper(), int(quantity), float(price), cost, -cost, "buy"))
    )
    return {"username": username, "cash": acc["cash"]}


def sell_stock(username: str, symbol: str, quantity: int, price: float | None = None) -> dict[str, Any]:
    if not symbol or not symbol.strip():
        raise ValueError("symbol required")
    if quantity is None or quantity <= 0:
        raise ValueError("quantity must be positive")
    if price is None or price <= 0:
        raise ValueError("price must be positive")
    acc = _STORE.ensure(username)
    symbol = symbol.upper()
    pos = acc["positions"].get(symbol)
    if not pos or pos["quantity"] < quantity:
        raise ValueError("insufficient position")
    proceeds = float(quantity) * float(price)
    pos["quantity"] -= int(quantity)
    pos["market_price"] = float(price)
    if pos["quantity"] == 0:
        del acc["positions"][symbol]
    else:
        acc["positions"][symbol] = pos
    acc["cash"] += proceeds
    acc["transactions"].append(
        asdict(Transaction(_now(), "sell", symbol, int(quantity), float(price), proceeds, proceeds, "sell"))
    )
    return {"username": username, "cash": acc["cash"]}


def get_asset_summary(username: str) -> dict[str, Any]:
    acc = _STORE.ensure(username)
    positions = acc["positions"]
    market_value = sum(v["quantity"] * v["market_price"] for v in positions.values())
    total_assets = acc["cash"] + market_value
    cost_basis = sum(v["quantity"] * v["avg_cost"] for v in positions.values())
    pnl = total_assets - cost_basis - acc["cash"]
    pnl_pct = (pnl / cost_basis) if cost_basis else 0.0
    return {
        "username": username,
        "total_assets": total_assets,
        "cash_balance": acc["cash"],
        "total_pnl": pnl,
        "total_pnl_pct": pnl_pct,
    }


def get_positions(username: str) -> list[dict[str, Any]]:
    acc = _STORE.ensure(username)
    rows = []
    for symbol, pos in sorted(acc["positions"].items()):
        rows.append(
            {
                "symbol": symbol,
                "quantity": pos["quantity"],
                "avg_cost": pos["avg_cost"],
                "market_price": pos["market_price"],
                "market_value": pos["quantity"] * pos["market_price"],
                "unrealized_pnl": (pos["market_price"] - pos["avg_cost"]) * pos["quantity"],
                "unrealized_pnl_pct": ((pos["market_price"] - pos["avg_cost"]) / pos["avg_cost"] if pos["avg_cost"] else 0.0),
            }
        )
    return rows


def get_transactions(username: str) -> list[dict[str, Any]]:
    acc = _STORE.ensure(username)
    return list(acc["transactions"])
