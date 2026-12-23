"""Stock Advisor Program

This simple console program helps a customer choose the best stock to invest in
by comparing a small set of sample stocks using a weighted scoring model.

The model considers:
- Expected growth
- Dividend yield
- Stability (lower volatility is better)
- Valuation (lower P/E is better)

The program prints a ranked recommendation list and highlights the top pick.
"""

from dataclasses import dataclass
from typing import List


@dataclass
class Stock:
    symbol: str
    company: str
    expected_growth: float  # annual growth rate in percent
    dividend_yield: float   # dividend yield in percent
    volatility: float       # lower is better
    pe_ratio: float         # lower is better


def normalize(value: float, min_value: float, max_value: float) -> float:
    if max_value == min_value:
        return 1.0
    return (value - min_value) / (max_value - min_value)


def score_stocks(stocks: List[Stock]) -> List[tuple[Stock, float]]:
    growth_values = [s.expected_growth for s in stocks]
    dividend_values = [s.dividend_yield for s in stocks]
    volatility_values = [s.volatility for s in stocks]
    pe_values = [s.pe_ratio for s in stocks]

    g_min, g_max = min(growth_values), max(growth_values)
    d_min, d_max = min(dividend_values), max(dividend_values)
    v_min, v_max = min(volatility_values), max(volatility_values)
    p_min, p_max = min(pe_values), max(pe_values)

    scored = []
    for stock in stocks:
        growth_score = normalize(stock.expected_growth, g_min, g_max)
        dividend_score = normalize(stock.dividend_yield, d_min, d_max)
        stability_score = 1 - normalize(stock.volatility, v_min, v_max)
        valuation_score = 1 - normalize(stock.pe_ratio, p_min, p_max)

        total_score = (
            0.40 * growth_score +
            0.20 * dividend_score +
            0.20 * stability_score +
            0.20 * valuation_score
        )
        scored.append((stock, total_score))

    scored.sort(key=lambda item: item[1], reverse=True)
    return scored


def main() -> None:
    stocks = [
        Stock("AAPL", "Apple Inc.", expected_growth=12.0, dividend_yield=0.6, volatility=0.22, pe_ratio=28.0),
        Stock("MSFT", "Microsoft Corp.", expected_growth=14.0, dividend_yield=0.7, volatility=0.18, pe_ratio=34.0),
        Stock("JNJ", "Johnson & Johnson", expected_growth=7.0, dividend_yield=2.8, volatility=0.12, pe_ratio=17.0),
        Stock("NVDA", "NVIDIA Corp.", expected_growth=20.0, dividend_yield=0.1, volatility=0.35, pe_ratio=45.0),
        Stock("KO", "Coca-Cola Co.", expected_growth=6.0, dividend_yield=3.1, volatility=0.10, pe_ratio=24.0),
    ]

    ranked = score_stocks(stocks)

    print("Best Stock Recommendation Tool")
    print("=" * 40)
    print("Ranking based on growth, dividend, stability, and valuation.\n")

    for idx, (stock, score) in enumerate(ranked, start=1):
        print(
            f"{idx}. {stock.symbol} - {stock.company} | "
            f"Score: {score:.3f} | Growth: {stock.expected_growth:.1f}% | "
            f"Dividend: {stock.dividend_yield:.1f}% | Volatility: {stock.volatility:.2f} | "
            f"P/E: {stock.pe_ratio:.1f}"
        )

    top_stock, top_score = ranked[0]
    print("\nTop Pick:")
    print(f"{top_stock.symbol} - {top_stock.company} with overall score {top_score:.3f}")
    print("\nNote: This is a simplified educational model, not financial advice.")


if __name__ == "__main__":
    main()
