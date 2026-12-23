I wrote a Python program in the sandbox directory named `stock_advisor.py` and ran it successfully.

What it does:
- Defines a small set of sample stocks
- Scores each stock using a weighted model based on:
  - expected growth
  - dividend yield
  - volatility
  - P/E ratio
- Ranks the stocks from best to worst
- Prints the top recommendation

Final result from running the program:
- Top pick: `JNJ - Johnson & Johnson`
- Overall score: `0.593`

Program output:
```text
Best Stock Recommendation Tool
========================================
Ranking based on growth, dividend, stability, and valuation.

1. JNJ - Johnson & Johnson | Score: 0.593 | Growth: 7.0% | Dividend: 2.8% | Volatility: 0.12 | P/E: 17.0
2. KO - Coca-Cola Co. | Score: 0.550 | Growth: 6.0% | Dividend: 3.1% | Volatility: 0.10 | P/E: 24.0
3. MSFT - Microsoft Corp. | Score: 0.483 | Growth: 14.0% | Dividend: 0.7% | Volatility: 0.18 | P/E: 34.0
4. AAPL - Apple Inc. | Score: 0.430 | Growth: 12.0% | Dividend: 0.6% | Volatility: 0.22 | P/E: 28.0
5. NVDA - NVIDIA Corp. | Score: 0.400 | Growth: 20.0% | Dividend: 0.1% | Volatility: 0.35 | P/E: 45.0

Top Pick:
JNJ - Johnson & Johnson with overall score 0.593

Note: This is a simplified educational model, not financial advice.
```