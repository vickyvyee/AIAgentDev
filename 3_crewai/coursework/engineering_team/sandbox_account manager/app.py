from __future__ import annotations

import math
from typing import Any

import gradio as gr
import pandas as pd

import accounts


def format_currency(value: float | int | None) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "-"
    return f"${value:,.2f}"


def format_percent(value: float | int | None) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "-"
    return f"{value:+.2%}"


def render_error(message: str) -> str:
    return f"**错误：** {message}"


def load_account_options() -> list[str]:
    return accounts.list_accounts()


def _first_account_or_blank() -> str:
    opts = load_account_options()
    return opts[0] if opts else ""


def set_active_account(username: str) -> tuple[str, str]:
    if not username:
        return "", "**当前账户：** 未选择"
    return username, f"**当前账户：** `{username}`"


def create_and_activate_account(username: str) -> tuple[str, str, list[str]]:
    username = (username or "").strip()
    if not username:
        raise gr.Error("请输入账户名")
    try:
        accounts.create_account(username)
    except Exception as exc:
        raise gr.Error(str(exc)) from exc
    options = load_account_options()
    return username, f"**当前账户：** `{username}`", options


def _require_active_username(active_username: str) -> str:
    if not active_username:
        raise gr.Error("请先创建或选择一个账户")
    return active_username


def handle_deposit(amount: float, active_username: str) -> str:
    username = _require_active_username(active_username)
    try:
        accounts.deposit(username, float(amount))
    except Exception as exc:
        raise gr.Error(str(exc)) from exc
    return f"**充值成功：** {format_currency(amount)}"


def handle_withdraw(amount: float, active_username: str) -> str:
    username = _require_active_username(active_username)
    try:
        accounts.withdraw(username, float(amount))
    except Exception as exc:
        raise gr.Error(str(exc)) from exc
    return f"**提现成功：** {format_currency(amount)}"


def handle_buy(symbol: str, quantity: int, price: float | None, active_username: str) -> str:
    username = _require_active_username(active_username)
    try:
        accounts.buy_stock(username, symbol, int(quantity), None if price is None else float(price))
    except Exception as exc:
        raise gr.Error(str(exc)) from exc
    return f"**买入成功：** {symbol.upper()} x {int(quantity)} @ {format_currency(price)}"


def handle_sell(symbol: str, quantity: int, price: float | None, active_username: str) -> str:
    username = _require_active_username(active_username)
    try:
        accounts.sell_stock(username, symbol, int(quantity), None if price is None else float(price))
    except Exception as exc:
        raise gr.Error(str(exc)) from exc
    return f"**卖出成功：** {symbol.upper()} x {int(quantity)} @ {format_currency(price)}"


def normalize_asset_summary(raw: object) -> dict[str, float | str]:
    if isinstance(raw, dict):
        return {
            "username": raw.get("username", ""),
            "total_assets": float(raw.get("total_assets", 0.0) or 0.0),
            "cash_balance": float(raw.get("cash_balance", 0.0) or 0.0),
            "total_pnl": float(raw.get("total_pnl", 0.0) or 0.0),
            "total_pnl_pct": float(raw.get("total_pnl_pct", 0.0) or 0.0),
        }
    return {"username": "", "total_assets": 0.0, "cash_balance": 0.0, "total_pnl": 0.0, "total_pnl_pct": 0.0}


def normalize_positions(raw: object) -> pd.DataFrame:
    rows = raw if isinstance(raw, list) else []
    df = pd.DataFrame(rows)
    if df.empty:
        return pd.DataFrame(columns=["证券代码", "数量", "平均成本", "最新价格", "市值", "浮动盈亏", "浮动盈亏率"])
    rename_map = {
        "symbol": "证券代码",
        "quantity": "数量",
        "avg_cost": "平均成本",
        "market_price": "最新价格",
        "market_value": "市值",
        "unrealized_pnl": "浮动盈亏",
        "unrealized_pnl_pct": "浮动盈亏率",
    }
    df = df.rename(columns=rename_map)
    for col in ["平均成本", "最新价格", "市值", "浮动盈亏"]:
        if col in df.columns:
            df[col] = df[col].map(format_currency)
    if "浮动盈亏率" in df.columns:
        df["浮动盈亏率"] = df["浮动盈亏率"].map(format_percent)
    return df[[c for c in ["证券代码", "数量", "平均成本", "最新价格", "市值", "浮动盈亏", "浮动盈亏率"] if c in df.columns]]


def normalize_transactions(raw: object) -> pd.DataFrame:
    rows = raw if isinstance(raw, list) else []
    df = pd.DataFrame(rows)
    if df.empty:
        return pd.DataFrame(columns=["时间", "类型", "证券代码", "数量", "成交价", "成交额", "账户余额变化", "备注"])
    rename_map = {
        "time": "时间",
        "type": "类型",
        "symbol": "证券代码",
        "quantity": "数量",
        "price": "成交价",
        "amount": "成交额",
        "balance_change": "账户余额变化",
        "note": "备注",
    }
    df = df.rename(columns=rename_map)
    for col in ["成交价", "成交额", "账户余额变化"]:
        if col in df.columns:
            df[col] = df[col].map(format_currency)
    return df[[c for c in ["时间", "类型", "证券代码", "数量", "成交价", "成交额", "账户余额变化", "备注"] if c in df.columns]]


def render_summary_markdown(summary: dict[str, float | str]) -> str:
    total_assets = format_currency(summary.get("total_assets"))
    cash = format_currency(summary.get("cash_balance"))
    pnl = summary.get("total_pnl", 0.0)
    pnl_pct = summary.get("total_pnl_pct", 0.0)
    pnl_text = f"{format_currency(pnl)} ({format_percent(pnl_pct)})"
    return (
        "### 资产汇总\n\n"
        f"- 总资产：{total_assets}\n"
        f"- 现金余额：{cash}\n"
        f"- 总盈亏：{pnl_text}"
    )


def build_summary_view(active_username: str) -> str:
    if not active_username:
        return "### 资产汇总\n\n请先创建或选择账户。"
    return render_summary_markdown(normalize_asset_summary(accounts.get_asset_summary(active_username)))


def build_positions_table(active_username: str):
    if not active_username:
        return pd.DataFrame(columns=["证券代码", "数量", "平均成本", "最新价格", "市值", "浮动盈亏", "浮动盈亏率"])
    return normalize_positions(accounts.get_positions(active_username))


def build_transactions_table(active_username: str):
    if not active_username:
        return pd.DataFrame(columns=["时间", "类型", "证券代码", "数量", "成交价", "成交额", "账户余额变化", "备注"])
    return normalize_transactions(accounts.get_transactions(active_username))


def refresh_dashboard(active_username: str):
    return build_summary_view(active_username), build_positions_table(active_username), build_transactions_table(active_username)


def initialize_dashboard():
    options = load_account_options()
    active = options[0] if options else ""
    summary, positions, transactions = refresh_dashboard(active)
    active_md = f"**当前账户：** `{active}`" if active else "**当前账户：** 未选择"
    return active, summary, positions, transactions, options, active_md


def _refresh_after_action(active_username: str):
    return refresh_dashboard(active_username)


def build_app() -> gr.Blocks:
    with gr.Blocks(title="账户资产管理") as demo:
        active_username_state = gr.State("")

        gr.Markdown("# 账户资产管理")

        with gr.Row():
            with gr.Column(scale=1):
                username_input = gr.Textbox(label="新账户名", placeholder="输入新账户名")
                create_account_btn = gr.Button("创建新账户", variant="primary")
            with gr.Column(scale=1):
                account_dropdown = gr.Dropdown(choices=[], label="选择已有账户", value=None)
                active_account_md = gr.Markdown("**当前账户：** 未选择")

        status_md = gr.Markdown()

        with gr.Tabs():
            with gr.Tab("充值"):
                deposit_amount = gr.Number(label="充值金额", precision=2)
                deposit_btn = gr.Button("充值", variant="primary")
                deposit_status_md = gr.Markdown()
            with gr.Tab("提现"):
                withdraw_amount = gr.Number(label="提现金额", precision=2)
                withdraw_btn = gr.Button("提现", variant="primary")
                withdraw_status_md = gr.Markdown()
            with gr.Tab("买入"):
                buy_symbol = gr.Textbox(label="股票代码")
                buy_quantity = gr.Number(label="数量", precision=0)
                buy_price = gr.Number(label="价格（可选）", precision=2)
                buy_btn = gr.Button("买入", variant="primary")
                buy_status_md = gr.Markdown()
            with gr.Tab("卖出"):
                sell_symbol = gr.Textbox(label="股票代码")
                sell_quantity = gr.Number(label="数量", precision=0)
                sell_price = gr.Number(label="价格（可选）", precision=2)
                sell_btn = gr.Button("卖出", variant="primary")
                sell_status_md = gr.Markdown()

        gr.Markdown("## 报表")
        summary_md = gr.Markdown()
        positions_df = gr.Dataframe(interactive=False, wrap=True)
        transactions_df = gr.Dataframe(interactive=False, wrap=True)

        demo.load(
            fn=initialize_dashboard,
            inputs=None,
            outputs=[active_username_state, summary_md, positions_df, transactions_df, account_dropdown, active_account_md],
        )

        create_account_btn.click(
            fn=create_and_activate_account,
            inputs=[username_input],
            outputs=[active_username_state, active_account_md, account_dropdown],
        ).then(
            fn=refresh_dashboard,
            inputs=[active_username_state],
            outputs=[summary_md, positions_df, transactions_df],
        )

        account_dropdown.change(
            fn=set_active_account,
            inputs=[account_dropdown],
            outputs=[active_username_state, active_account_md],
        ).then(
            fn=refresh_dashboard,
            inputs=[active_username_state],
            outputs=[summary_md, positions_df, transactions_df],
        )

        deposit_btn.click(
            fn=handle_deposit,
            inputs=[deposit_amount, active_username_state],
            outputs=[deposit_status_md],
        ).then(
            fn=refresh_dashboard,
            inputs=[active_username_state],
            outputs=[summary_md, positions_df, transactions_df],
        )

        withdraw_btn.click(
            fn=handle_withdraw,
            inputs=[withdraw_amount, active_username_state],
            outputs=[withdraw_status_md],
        ).then(
            fn=refresh_dashboard,
            inputs=[active_username_state],
            outputs=[summary_md, positions_df, transactions_df],
        )

        buy_btn.click(
            fn=handle_buy,
            inputs=[buy_symbol, buy_quantity, buy_price, active_username_state],
            outputs=[buy_status_md],
        ).then(
            fn=refresh_dashboard,
            inputs=[active_username_state],
            outputs=[summary_md, positions_df, transactions_df],
        )

        sell_btn.click(
            fn=handle_sell,
            inputs=[sell_symbol, sell_quantity, sell_price, active_username_state],
            outputs=[sell_status_md],
        ).then(
            fn=refresh_dashboard,
            inputs=[active_username_state],
            outputs=[summary_md, positions_df, transactions_df],
        )

    return demo


app = build_app()


if __name__ == "__main__":
    app.launch()
