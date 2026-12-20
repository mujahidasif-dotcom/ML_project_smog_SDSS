import math

DEFAULT = (40, 30, 20, 10)


def score(row, weights=DEFAULT):
    if (
        len(weights) != 4
        or min(weights) < 0
        or not all(map(math.isfinite, weights))
        or sum(weights) <= 0
    ):
        raise ValueError("Choose four nonnegative weights with a positive total")
    factors = [
        row["pred"] / 300,
        row["population"] / 500000,
        (row["schools"] + row["hospitals"]) / 75,
        (row["upper"] - row["lower"]) / 320,
    ]
    factors = [min(1, max(0, s)) for s in factors]
    value = 100 * sum(a * b for a, b in zip(weights, factors)) / sum(weights)
    return dict(priority=value, factors=factors)


def recommend(r):
    advice = []
    if r["alert"]:
        advice.append("Review the event warning with local air-quality staff.")
    if r["schools"] + r["hospitals"]:
        advice.append(
            "Check site conditions at mapped schools and hospitals before acting."
        )
    if r["upper"] - r["lower"] > 150:
        advice.append(
            "Seek an independent measurement because the forecast range is wide."
        )
    if r["arterial_m"] < 500 or r["industrial_m"] < 2000:
        advice.append(
            "Review nearby road or industrial activity as a possible influence."
        )
    if r.get("upwind", 0) > 0:
        advice.append("Investigate upwind detections and verify transport conditions.")
    return advice or ["Continue observations and check reporting delays."]
