from decimal import Decimal, getcontext


def calculate_pi_like_series(n_terms: int) -> Decimal:
    getcontext().prec = 30
    total = Decimal(0)
    for i in range(n_terms):
        denominator = 2 * i + 1
        term = Decimal(1) / Decimal(denominator)
        if i % 2 == 0:
            total += term
        else:
            total -= term
    return total * 4


if __name__ == '__main__':
    result = calculate_pi_like_series(1_000_000)
    print(result)
