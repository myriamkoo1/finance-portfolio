"""
Simulation ALM (Asset-Liability Management) d'un assureur vie.

Le module contient :
- la courbe des taux (modèle de Nelson-Siegel) et les chocs de taux ;
- l'actualisation de flux (valeur, duration, convexité) ;
- la description du portefeuille obligataire (actif) et des engagements (passif) ;
- les scénarios de stress-tests et la VaR des fonds propres économiques.

Toutes les données sont illustratives (portefeuille et courbe fictifs mais réalistes).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# 1. Courbe des taux
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class NelsonSiegel:
    """Courbe zéro-coupon de Nelson-Siegel (taux en décimal, composés en continu)."""

    beta0: float  # niveau de long terme
    beta1: float  # pente (taux court - taux long)
    beta2: float  # courbure
    tau: float  # échelle de temps de la bosse

    def zero_rate(self, t: np.ndarray) -> np.ndarray:
        t = np.maximum(np.asarray(t, dtype=float), 1e-6)
        x = t / self.tau
        f1 = (1 - np.exp(-x)) / x
        f2 = f1 - np.exp(-x)
        return self.beta0 + self.beta1 * f1 + self.beta2 * f2


# Courbe de base illustrative proche d'une courbe euro souveraine
# (environ 2,2 % à 1 an et 3,1 % à 30 ans).
BASE_CURVE = NelsonSiegel(beta0=0.0330, beta1=-0.0110, beta2=-0.0050, tau=2.5)


def shocked_rates(curve: NelsonSiegel, t: np.ndarray, shock) -> np.ndarray:
    """Taux zéro choqués : shock est une fonction t -> choc en décimal."""
    return curve.zero_rate(t) + shock(np.asarray(t, dtype=float))


# ---------------------------------------------------------------------------
# 2. Scénarios de stress-tests (9 scénarios)
# ---------------------------------------------------------------------------

BP = 1e-4


def _short_weight(t):
    """Poids qui vaut 1 sur le court terme et décroît vers 0 sur le long terme."""
    return np.exp(-t / 4.0)


SCENARIOS = {
    "Hausse parallèle +100 pb": lambda t: 100 * BP * np.ones_like(t),
    "Baisse parallèle -100 pb": lambda t: -100 * BP * np.ones_like(t),
    "Hausse parallèle +200 pb": lambda t: 200 * BP * np.ones_like(t),
    "Baisse parallèle -200 pb": lambda t: -200 * BP * np.ones_like(t),
    "Pentification (court -50 / long +100)": lambda t: (
        -50 * BP * _short_weight(t) + 100 * BP * (1 - _short_weight(t))
    ),
    "Aplatissement (court +100 / long -50)": lambda t: (
        100 * BP * _short_weight(t) - 50 * BP * (1 - _short_weight(t))
    ),
    "Hausse des taux courts +150 pb": lambda t: 150 * BP * _short_weight(t),
    "Baisse des taux courts -150 pb": lambda t: -150 * BP * _short_weight(t),
}

# Choc relatif inspiré de la formule standard Solvabilité II (taux à la hausse) :
# le taux est multiplié par (1 + s(t)), avec un choc minimum de +100 pb.
_S2_T = np.array([1, 2, 3, 5, 10, 15, 20, 30], dtype=float)
_S2_UP = np.array([0.70, 0.70, 0.64, 0.55, 0.42, 0.33, 0.26, 0.20])


def solvency2_up_shock(curve: NelsonSiegel):
    def shock(t):
        t = np.asarray(t, dtype=float)
        s = np.interp(t, _S2_T, _S2_UP)
        base = curve.zero_rate(t)
        return np.maximum(base * s, 100 * BP)

    return shock


SCENARIOS["Choc relatif type Solvabilité II (hausse)"] = solvency2_up_shock(BASE_CURVE)

# ---------------------------------------------------------------------------
# 3. Actualisation, duration, convexité
# ---------------------------------------------------------------------------


def present_value(times: np.ndarray, flows: np.ndarray, rates: np.ndarray) -> float:
    """Valeur actuelle de flux avec des taux zéro composés en continu."""
    return float(np.sum(flows * np.exp(-rates * times)))


def risk_measures(times: np.ndarray, flows: np.ndarray, curve: NelsonSiegel) -> dict:
    """Valeur, duration effective et convexité effective (choc de +/- 1 pb)."""
    h = 1 * BP
    r0 = curve.zero_rate(times)
    pv0 = present_value(times, flows, r0)
    pv_up = present_value(times, flows, r0 + h)
    pv_dn = present_value(times, flows, r0 - h)
    duration = (pv_dn - pv_up) / (2 * pv0 * h)
    convexity = (pv_up + pv_dn - 2 * pv0) / (pv0 * h**2)
    # Duration de Macaulay (taux continus) pour contrôle
    macaulay = float(np.sum(times * flows * np.exp(-r0 * times)) / pv0)
    return {"valeur": pv0, "duration": duration, "convexite": convexity, "macaulay": macaulay}


# ---------------------------------------------------------------------------
# 4. Actif : portefeuille obligataire
# ---------------------------------------------------------------------------


def bond_portfolio() -> pd.DataFrame:
    """Portefeuille illustratif d'un assureur vie (nominal en M€, coupons annuels)."""
    data = [
        # émetteur, type, nominal, coupon, maturité (années), spread de crédit
        ("OAT 2029", "Souverain France", 180, 0.0275, 3, 0.0000),
        ("OAT 2033", "Souverain France", 200, 0.0300, 7, 0.0000),
        ("OAT 2041", "Souverain France", 160, 0.0325, 15, 0.0000),
        ("OAT 2056", "Souverain France", 120, 0.0350, 30, 0.0000),
        ("Bund 2036", "Souverain Allemagne", 100, 0.0250, 10, -0.0045),
        ("Corporate A 2031", "Crédit IG (A)", 110, 0.0350, 5, 0.0080),
        ("Corporate BBB 2034", "Crédit IG (BBB)", 90, 0.0400, 8, 0.0140),
        ("Corporate A 2046", "Crédit IG (A)", 70, 0.0410, 20, 0.0110),
    ]
    return pd.DataFrame(
        data, columns=["ligne", "categorie", "nominal_meur", "coupon", "maturite_ans", "spread"]
    )


def bond_cashflows(row) -> tuple[np.ndarray, np.ndarray]:
    times = np.arange(1, int(row.maturite_ans) + 1, dtype=float)
    flows = np.full_like(times, row.nominal_meur * row.coupon)
    flows[-1] += row.nominal_meur
    return times, flows


def asset_cashflows(portfolio: pd.DataFrame, horizon: int = 30) -> pd.Series:
    """Flux agrégés de l'actif par année (hors spread, utilisé pour la vue gap)."""
    total = np.zeros(horizon)
    for row in portfolio.itertuples():
        t, f = bond_cashflows(row)
        total[(t - 1).astype(int)] += f
    return pd.Series(total, index=np.arange(1, horizon + 1), name="actif")


def asset_value(portfolio: pd.DataFrame, curve: NelsonSiegel, shock=None) -> float:
    """Valeur de marché de l'actif ; chaque obligation est actualisée avec taux + spread."""
    total = 0.0
    for row in portfolio.itertuples():
        t, f = bond_cashflows(row)
        r = curve.zero_rate(t) + row.spread
        if shock is not None:
            r = r + shock(t)
        total += present_value(t, f, r)
    return total


# ---------------------------------------------------------------------------
# 5. Passif : engagements d'épargne / retraite
# ---------------------------------------------------------------------------


def liability_cashflows(horizon: int = 30, initial_reserve: float = 1000.0) -> pd.Series:
    """Prestations attendues d'un portefeuille d'épargne (rachats + décès + termes).

    Hypothèse : la provision de 1 000 M€ est revalorisée à 2,5 % par an
    et s'écoule avec un taux de sortie qui décroît de 9 % à 5 % par an.
    """
    reserve = initial_reserve
    flows = []
    for year in range(1, horizon + 1):
        reserve *= 1.025
        exit_rate = 0.09 - 0.04 * (year - 1) / (horizon - 1)
        payment = reserve * exit_rate if year < horizon else reserve
        reserve -= payment
        flows.append(payment)
    return pd.Series(flows, index=np.arange(1, horizon + 1), name="passif")


def liability_value(liab: pd.Series, curve: NelsonSiegel, shock=None) -> float:
    t = liab.index.to_numpy(dtype=float)
    r = curve.zero_rate(t)
    if shock is not None:
        r = r + shock(t)
    return present_value(t, liab.to_numpy(), r)


# ---------------------------------------------------------------------------
# 6. Bilan économique et stress-tests
# ---------------------------------------------------------------------------


def balance_sheet(portfolio, liab, curve, shock=None) -> dict:
    a = asset_value(portfolio, curve, shock)
    l = liability_value(liab, curve, shock)
    return {"actif": a, "passif": l, "fonds_propres": a - l}


def run_stress_tests(portfolio, liab, curve) -> pd.DataFrame:
    base = balance_sheet(portfolio, liab, curve)
    rows = []
    for name, shock in SCENARIOS.items():
        bs = balance_sheet(portfolio, liab, curve, shock)
        rows.append(
            {
                "scenario": name,
                "actif_meur": bs["actif"],
                "passif_meur": bs["passif"],
                "fonds_propres_meur": bs["fonds_propres"],
                "variation_fp_meur": bs["fonds_propres"] - base["fonds_propres"],
                "variation_fp_pct": (bs["fonds_propres"] / base["fonds_propres"] - 1) * 100,
            }
        )
    return pd.DataFrame(rows)


def duration_convexity_approx(value, duration, convexity, dy):
    """Approximation de Taylor de la variation de valeur pour un choc parallèle dy."""
    return value * (-duration * dy + 0.5 * convexity * dy**2)


# ---------------------------------------------------------------------------
# 7. VaR des fonds propres (Monte Carlo sur 3 facteurs de taux)
# ---------------------------------------------------------------------------


def simulate_factor_shocks(n: int, horizon_days: int, seed: int = 42) -> np.ndarray:
    """Chocs de niveau, pente et courbure (en décimal), supposés gaussiens.

    Volatilités journalières illustratives : niveau 6 pb, pente 3 pb, courbure 2 pb,
    avec une corrélation modérée entre niveau et pente.
    """
    rng = np.random.default_rng(seed)
    vols = np.array([6.0, 3.0, 2.0]) * BP * np.sqrt(horizon_days)
    corr = np.array([[1.0, -0.3, 0.0], [-0.3, 1.0, 0.1], [0.0, 0.1, 1.0]])
    cov = np.outer(vols, vols) * corr
    return rng.multivariate_normal(np.zeros(3), cov, size=n)


def factor_shock_function(level, slope, curvature, tau=BASE_CURVE.tau):
    """Transforme 3 facteurs en un choc de courbe (mêmes formes que Nelson-Siegel)."""

    def shock(t):
        t = np.maximum(np.asarray(t, dtype=float), 1e-6)
        x = t / tau
        f1 = (1 - np.exp(-x)) / x
        f2 = f1 - np.exp(-x)
        return level + slope * f1 + curvature * f2

    return shock


def equity_var(portfolio, liab, curve, n=20000, horizon_days=1, level=0.99, seed=42) -> dict:
    base = balance_sheet(portfolio, liab, curve)["fonds_propres"]
    shocks = simulate_factor_shocks(n, horizon_days, seed)
    pnl = np.empty(n)
    for i, (lv, sl, cu) in enumerate(shocks):
        pnl[i] = balance_sheet(portfolio, liab, curve, factor_shock_function(lv, sl, cu))[
            "fonds_propres"
        ] - base
    var = -np.quantile(pnl, 1 - level)
    es = -pnl[pnl <= -var].mean()
    return {"var": var, "expected_shortfall": es, "pnl": pnl}
