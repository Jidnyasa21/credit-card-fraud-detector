"""Deterministic educational card risk ranking on synthetic transactions."""
from dataclasses import dataclass
import math
import random

SEED = 23711
FEATURES = (
    ("amount", "Transaction amount (log scale)"),
    ("velocity", "Recent account activity"),
    ("age", "Account age (log scale)"),
    ("distance", "Distance from prior purchase (log scale)"),
    ("online", "Online purchase"),
    ("new_device", "New device"),
)
SPLIT = (24, 30, 40)


@dataclass(frozen=True)
class Event:
    id: str
    day: int
    amount: float
    velocity: int
    age: int
    distance: float
    online: bool
    new_device: bool
    fraud: int

    def vector(self):
        return (
            math.log1p(self.amount),
            float(self.velocity),
            math.log1p(self.age),
            math.log1p(self.distance),
            float(self.online),
            float(self.new_device),
        )


def generate(seed=SEED):
    """Generate overlapping legitimate/fraud behavior plus a later traffic shift."""
    rng = random.Random(seed)
    rows = []
    for day in range(SPLIT[-1]):
        for i in range(140):
            bad = int(rng.random() < (.033 if day >= SPLIT[1] else .024))
            atypical = rng.random() < (.78 if bad else .085)
            drift = 0.15 if day >= SPLIT[1] else 0.0
            amount = round(min(42000, rng.lognormvariate(6.56 + .91 * atypical + drift, 1.0)), 2)
            velocity = min(13, int(rng.expovariate(1 / (.8 + 1.63 * atypical))))
            age = max(1, int(rng.lognormvariate(6.08 - .85 * atypical, 1.18)))
            distance = round(min(9200, rng.lognormvariate(1.9 + 2.02 * atypical, 1.49)), 1)
            online = rng.random() < (.46 + .33 * atypical + drift)
            new = rng.random() < (.065 + .32 * atypical + (drift / 3 if online else 0))
            rows.append(Event(f"TX-{day + 1:02d}-{i + 1:03d}", day, amount, velocity, age, distance, online, new, bad))
    return rows


def splits(events):
    a, b, _ = SPLIT
    return (
        [e for e in events if e.day < a],
        [e for e in events if a <= e.day < b],
        [e for e in events if e.day >= b],
    )


def sigmoid(z):
    z = max(-35.0, min(35.0, z))
    return 1 / (1 + math.exp(-z))


class Logistic:
    """A small standardized L2-regularized logistic model, fitted from scratch."""

    def __init__(self, train):
        vectors = [e.vector() for e in train]
        n = len(vectors)
        dim = len(vectors[0])
        self.means = [sum(v[j] for v in vectors) / n for j in range(dim)]
        deviations = [sum((v[j] - self.means[j]) ** 2 for v in vectors) / n for j in range(dim)]
        self.scales = [math.sqrt(v) or 1.0 for v in deviations]
        xs = [self.standardize(v) for v in vectors]
        ys = [e.fraud for e in train]
        prior = sum(ys) / n
        self.weights = [0.0] * dim
        self.bias = math.log(prior / (1 - prior))
        for _ in range(230):
            grad = [0.0] * dim
            bgrad = 0.0
            for x, y in zip(xs, ys):
                p = sigmoid(self.bias + sum(a * b for a, b in zip(self.weights, x)))
                residual = p - y
                bgrad += residual
                for j in range(dim):
                    grad[j] += residual * x[j]
            self.bias -= .65 * bgrad / n
            self.weights = [w - .65 * (g / n + .0018 * w) for w, g in zip(self.weights, grad)]

    def standardize(self, values):
        return [(x - mu) / sd for x, mu, sd in zip(values, self.means, self.scales)]

    def contributions(self, event):
        return [w * x for w, x in zip(self.weights, self.standardize(event.vector()))]

    def score(self, event):
        return sigmoid(self.bias + sum(self.contributions(event)))


def curve(scores, labels):
    """Precision/recall steps with ties grouped, best score first."""
    ranked = sorted(zip(scores, labels), reverse=True)
    total = sum(labels)
    if not total:
        return []
    points, tp, seen = [], 0, 0
    while seen < len(ranked):
        threshold = ranked[seen][0]
        while seen < len(ranked) and ranked[seen][0] == threshold:
            tp += ranked[seen][1]
            seen += 1
        points.append({"r": tp / total, "p": tp / seen, "score": threshold, "alerts": seen})
    return points


def ap(points):
    area, previous = 0.0, 0.0
    for row in points:
        area += (row["r"] - previous) * row["p"]
        previous = row["r"]
    return area


def select_threshold(scores, labels, budget=.10):
    eligible = [p for p in curve(scores, labels) if p["alerts"] <= budget * len(labels)]
    return max(eligible, key=lambda p: (p["r"], p["p"], p["score"]))["score"] if eligible else 1.0


def decisions(scores, labels, threshold):
    tp = fp = fn = tn = 0
    for score, y in zip(scores, labels):
        if score >= threshold:
            tp += y
            fp += 1 - y
        else:
            fn += y
            tn += 1 - y
    n = len(labels)
    return dict(tp=tp, fp=fp, fn=fn, tn=tn, alerts=tp + fp, n=n,
                precision=tp / (tp + fp) if tp + fp else 0,
                recall=tp / (tp + fn) if tp + fn else 0,
                alert_rate=(tp + fp) / n)


def evaluate():
    train, valid, test = splits(generate())
    model = Logistic(train)
    ys_val = [e.fraud for e in valid]
    ys_test = [e.fraud for e in test]
    val_scores = [model.score(e) for e in valid]
    test_scores = [model.score(e) for e in test]
    amount_pr = curve([e.amount for e in test], ys_test)
    model_pr = curve(test_scores, ys_test)
    policies = []
    for rate in (.03, .06, .10, .20):
        threshold = select_threshold(val_scores, ys_val, rate)
        policies.append(dict(name=f"{round(rate * 100)}% validation queue cap",
                             threshold=threshold, validation=decisions(val_scores, ys_val, threshold),
                             test=decisions(test_scores, ys_test, threshold)))
    threshold = policies[2]["threshold"]
    # Seeded mixed window for interactive spot checks. This is not the test set used for metrics.
    pick = random.Random(SEED + 1).sample(list(zip(test, test_scores)), 100)
    events = [dict(id=e.id, day=e.day + 1, amount=e.amount, velocity=e.velocity,
                   age=e.age, distance=e.distance, online=e.online, new_device=e.new_device,
                   score=score, fraud=bool(e.fraud))
              for e, score in sorted(pick, key=lambda pair: pair[0].id)]
    return dict(seed=SEED, splits=[dict(name=name, start=group[0].day + 1, end=group[-1].day + 1,
                                        n=len(group), fraud=sum(e.fraud for e in group))
                                   for name, group in zip(("Train", "Validation", "Test"), (train, valid, test))],
                metrics=dict(average_precision=ap(model_pr), amount_baseline=ap(amount_pr),
                             prevalence=sum(ys_test) / len(test), operating_point=decisions(test_scores, ys_test, threshold)),
                policies=policies, initial_policy=2, model_pr=model_pr, amount_pr=amount_pr, events=events)


if __name__ == "__main__":
    import json
    d = evaluate()
    print(json.dumps({k: d[k] for k in ("seed", "splits", "metrics", "policies")}, indent=2))
