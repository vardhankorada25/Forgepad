from collections import Counter
from parsing import normalize


def quantities(items):
    result = Counter()
    for sku, count in items:
        result[normalize(sku)] = count
    return dict(result)
