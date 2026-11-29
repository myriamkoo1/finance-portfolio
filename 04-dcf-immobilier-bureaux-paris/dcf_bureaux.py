"""
DCF d'un immeuble de bureaux de seconde main dans le Quartier Central des Affaires (QCA) parisien.

Modélise les loyers bail par bail (indexation, échéances, vacance, franchises, travaux),
calcule la valeur actuelle, le TRI non levé et levé, et compare deux stratégies :
- « Gestion courante » : relocation à la valeur locative de marché après des travaux légers ;
- « Repositionnement » : rénovation lourde des surfaces libérées pour viser un loyer plus élevé.

Immeuble fictif, hypothèses de marché calées sur les études de marché publiées en 2026.
Usage : python dcf_bureaux.py
"""

from dataclasses import dataclass, field
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import brentq

OUT = Path(__file__).resolve().parent / "outputs"
OUT.mkdir(exist_ok=True)

HOLD = 10  # années de détention


# ---------------------------------------------------------------------------
# 1. Hypothèses
# ---------------------------------------------------------------------------


@dataclass
class Lease:
    locataire: str
    surface_m2: float
    loyer_m2: float        # loyer en place (€/m²/an, hors charges)
    fin_bail_annee: int    # le bail prend fin à la fin de cette année


@dataclass
class Strategy:
    nom: str
    vlm_relocation_m2: float      # valeur locative de marché à la relocation (€/m²/an, valeur d'aujourd'hui)
    travaux_m2: float             # travaux à la relocation (€/m²)
    vacance_mois: int             # durée de vacance après le départ du locataire
    franchise_mois: int           # mois de loyer offerts au nouveau locataire


@dataclass
class Assumptions:
    leases: list = field(default_factory=lambda: [
        Lease("Locataire A – cabinet de conseil", 2_000, 680, 2),
        Lease("Locataire B – société de gestion", 1_200, 720, 5),
        Lease("Locataire C – start-up tech", 800, 750, 7),
    ])
    indexation: float = 0.020          # indexation annuelle des loyers en place (ILAT)
    croissance_vlm: float = 0.015      # croissance annuelle de la valeur locative de marché
    charges_non_recup: float = 0.04    # charges non récupérables (% des loyers encaissés)
    charges_vacance_m2: float = 60.0   # charges supportées par le bailleur sur les surfaces vides (€/m²/an)
    honoraires_location: float = 0.15  # % du loyer annuel du nouveau bail
    prix_net_vendeur: float = 55_000_000
    droits_frais: float = 0.075        # droits de mutation et frais d'acquisition
    taux_sortie: float = 0.050         # taux de rendement à la revente (sur le loyer net de l'année 11)
    frais_sortie: float = 0.020        # frais de cession
    taux_actualisation: float = 0.065  # rendement exigé (non levé)
    ltv: float = 0.50                  # dette / prix net vendeur
    taux_dette: float = 0.042          # coût tout compris de la dette (in fine, intérêts seuls)
    frais_dette: float = 0.010         # commission d'arrangement


STRATEGIES = {
    "Gestion courante": Strategy("Gestion courante", 800, 300, 6, 12),
    "Repositionnement": Strategy("Repositionnement", 1_000, 1_500, 12, 12),
}


# ---------------------------------------------------------------------------
# 2. Flux de trésorerie
# ---------------------------------------------------------------------------


def cash_flows(a: Assumptions, s: Strategy, years: int = HOLD + 1) -> pd.DataFrame:
    """Flux annuels de l'année 1 à `years` (l'année 11 sert à calculer la valeur de sortie)."""
    rows = []
    for y in range(1, years + 1):
        loyers = vacance_cost = travaux = honoraires = potentiel = 0.0
        for l in a.leases:
            potentiel += l.surface_m2 * l.loyer_m2 * (1 + a.indexation) ** (y - 1)
            if y <= l.fin_bail_annee:
                loyers += l.surface_m2 * l.loyer_m2 * (1 + a.indexation) ** (y - 1)
                continue
            # Après l'échéance : vacance, puis franchise, puis nouveau loyer indexé
            vlm = s.vlm_relocation_m2 * (1 + a.croissance_vlm) ** l.fin_bail_annee
            months_since = (y - l.fin_bail_annee - 1) * 12
            for m in range(months_since, months_since + 12):
                if m < s.vacance_mois:
                    vacance_cost += l.surface_m2 * a.charges_vacance_m2 / 12
                elif m < s.vacance_mois + s.franchise_mois:
                    pass  # loyer offert
                else:
                    years_into_new = (m - s.vacance_mois) // 12
                    loyers += l.surface_m2 * vlm * (1 + a.indexation) ** years_into_new / 12
            if y == l.fin_bail_annee + 1:
                travaux += l.surface_m2 * s.travaux_m2
                honoraires += l.surface_m2 * vlm * a.honoraires_location
        charges = loyers * a.charges_non_recup + vacance_cost
        noi = loyers - charges
        rows.append({"annee": y, "loyers_encaisses": loyers, "charges": charges, "loyer_net": noi,
                     "travaux": travaux, "honoraires": honoraires,
                     "flux_exploitation": noi - travaux - honoraires})
    return pd.DataFrame(rows).set_index("annee")


def valuation(a: Assumptions, s: Strategy) -> dict:
    cf = cash_flows(a, s)
    noi_11 = cf.loc[HOLD + 1, "loyer_net"]
    exit_value = noi_11 / a.taux_sortie
    exit_net = exit_value * (1 - a.frais_sortie)

    flows = cf.loc[1:HOLD, "flux_exploitation"].to_numpy().copy()
    flows[-1] += exit_net
    acquisition = a.prix_net_vendeur * (1 + a.droits_frais)

    t = np.arange(1, HOLD + 1)
    pv = float(np.sum(flows / (1 + a.taux_actualisation) ** t))      # valeur « acte en mains »
    unlev = [-acquisition] + list(flows)
    irr_u = brentq(lambda r: sum(f / (1 + r) ** i for i, f in enumerate(unlev)), -0.5, 1)

    debt = a.prix_net_vendeur * a.ltv
    interest = debt * a.taux_dette
    lev = [-(acquisition - debt + debt * a.frais_dette)]
    for y in range(1, HOLD + 1):
        f = flows[y - 1] - interest
        if y == HOLD:
            f -= debt
        lev.append(f)
    irr_l = brentq(lambda r: sum(f / (1 + r) ** i for i, f in enumerate(lev)), -0.5, 1)
    equity_multiple = sum(f for f in lev[1:]) / -lev[0]

    rent_y1 = cf.loc[1, "loyer_net"]
    return {
        "strategie": s.nom,
        "prix_acte_en_mains_eur": acquisition,
        "rendement_net_initial_pct": rent_y1 / acquisition * 100,
        "valeur_dcf_acte_en_mains_eur": pv,
        "van_eur": pv - acquisition,
        "valeur_sortie_eur": exit_value,
        "tri_non_leve_pct": irr_u * 100,
        "tri_leve_pct": irr_l * 100,
        "multiple_fonds_propres": equity_multiple,
        "icr_annee1": cf.loc[1, "loyer_net"] / interest,
        "cf": cf,
        "flux_non_leves": unlev,
        "flux_leves": lev,
    }


def sensitivity(a: Assumptions, s: Strategy) -> pd.DataFrame:
    exit_yields = [0.045, 0.0475, 0.050, 0.0525, 0.055]
    growths = [0.0, 0.01, 0.015, 0.02, 0.03]
    grid = pd.DataFrame(index=[f"{g * 100:.1f} %" for g in growths],
                        columns=[f"{y * 100:.2f} %" for y in exit_yields], dtype=float)
    for g in growths:
        for y in exit_yields:
            b = Assumptions(**{**a.__dict__, "croissance_vlm": g, "taux_sortie": y})
            grid.loc[f"{g * 100:.1f} %", f"{y * 100:.2f} %"] = valuation(b, s)["tri_non_leve_pct"]
    grid.index.name = "croissance VLM \\ taux de sortie"
    return grid


# ---------------------------------------------------------------------------
# 3. Exécution
# ---------------------------------------------------------------------------


def main():
    a = Assumptions()
    results = {k: valuation(a, s) for k, s in STRATEGIES.items()}

    # Contrôles
    base = results["Gestion courante"]
    cf = base["cf"]
    passing = sum(l.surface_m2 * l.loyer_m2 for l in a.leases)
    assert abs(cf.loc[1, "loyers_encaisses"] - passing) < 1, "Loyer de l'année 1 incohérent"
    assert cf.loc[3, "loyers_encaisses"] < cf.loc[2, "loyers_encaisses"], "La vacance du lot A n'apparaît pas"
    # Un taux de sortie plus élevé doit réduire le TRI
    worse = valuation(Assumptions(**{**a.__dict__, "taux_sortie": 0.055}), STRATEGIES["Gestion courante"])
    assert worse["tri_non_leve_pct"] < base["tri_non_leve_pct"]

    summary = pd.DataFrame([{k: v for k, v in r.items() if k not in ("cf", "flux_non_leves", "flux_leves")}
                            for r in results.values()])
    summary.to_csv(OUT / "synthese_strategies.csv", index=False, float_format="%.2f")
    for k, r in results.items():
        r["cf"].to_csv(OUT / f"flux_{k.lower().replace(' ', '_')}.csv", float_format="%.0f")

    sens = sensitivity(a, STRATEGIES["Gestion courante"])
    sens.to_csv(OUT / "sensibilite_tri.csv", float_format="%.2f")

    # Prix maximum pour obtenir un TRI non levé de 6,5 %
    def irr_at_price(p):
        return valuation(Assumptions(**{**a.__dict__, "prix_net_vendeur": p}),
                         STRATEGIES["Gestion courante"])["tri_non_leve_pct"] - 6.5
    max_price = brentq(irr_at_price, 20e6, 90e6)

    # ---- Graphiques -----------------------------------------------------------
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})

    fig, ax = plt.subplots(figsize=(9, 4.3))
    w = 0.38
    yrs = np.arange(1, HOLD + 1)
    for i, (k, r) in enumerate(results.items()):
        ax.bar(yrs + (i - 0.5) * w, r["cf"].loc[1:HOLD, "flux_exploitation"] / 1e6, w, label=k,
               color=["#1f4e79", "#c55a11"][i])
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_xlabel("Année")
    ax.set_ylabel("Flux d'exploitation (M€)")
    ax.set_xticks(yrs)
    ax.set_title("Le repositionnement coûte en années 3, 6 et 8, puis augmente durablement les loyers")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(OUT / "flux_strategies.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    im = ax.imshow(sens.to_numpy(dtype=float), cmap="RdYlGn", aspect="auto")
    ax.set_xticks(range(sens.shape[1]), sens.columns)
    ax.set_yticks(range(sens.shape[0]), sens.index)
    ax.set_xlabel("Taux de rendement à la sortie")
    ax.set_ylabel("Croissance annuelle de la VLM")
    for i in range(sens.shape[0]):
        for j in range(sens.shape[1]):
            ax.text(j, i, f"{sens.iloc[i, j]:.1f} %", ha="center", va="center", fontsize=9)
    ax.set_title("TRI non levé (gestion courante) selon le taux de sortie et la VLM")
    fig.tight_layout()
    fig.savefig(OUT / "sensibilite_tri.png", dpi=150)
    plt.close(fig)

    pd.set_option("display.width", 170)
    print("=== Synthèse ===")
    print(summary.round(2).to_string(index=False))
    print("\n=== Flux – gestion courante (€) ===")
    print(base["cf"].round(0).to_string())
    print("\n=== Flux – repositionnement (€) ===")
    print(results["Repositionnement"]["cf"].round(0).to_string())
    print("\n=== Sensibilité du TRI non levé (gestion courante) ===")
    print(sens.round(2).to_string())
    print(f"\nPrix net vendeur maximum pour un TRI non levé de 6,5 % : {max_price / 1e6:.1f} M€")


if __name__ == "__main__":
    main()
