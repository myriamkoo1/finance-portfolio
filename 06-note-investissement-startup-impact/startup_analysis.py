"""
Note d'investissement – start-up à impact (cas d'étude fictif) : « SecondeCharge »,
reconditionnement de batteries de vélos électriques et réemploi en stockage stationnaire.

- Revue critique du business plan des fondateurs et construction d'un cas « analyste » ;
- trésorerie et besoin de financement ;
- valorisation par la méthode du capital-risque (VC method) sur trois scénarios pondérés ;
- indicateurs d'impact (CO2 évité, emplois d'insertion).

Toutes les données sont fictives : c'est une étude de cas d'analyste.
Usage : python startup_analysis.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent / "outputs"
OUT.mkdir(exist_ok=True)

YEARS = [2026, 2027, 2028, 2029, 2030, 2031]

# ---------------------------------------------------------------------------
# 1. Business plan présenté par les fondateurs (k€)
# ---------------------------------------------------------------------------

FOUNDERS = pd.DataFrame(
    {
        "batteries_reconditionnees": [3_000, 10_000, 26_000, 52_000, 90_000, 140_000],
        "prix_moyen_eur": [320, 315, 305, 300, 295, 290],
        "marge_brute_pct": [0.38, 0.44, 0.49, 0.52, 0.54, 0.55],
        "frais_fixes_keur": [1_300, 2_400, 4_000, 6_000, 8_500, 11_000],
        "capex_keur": [300, 800, 1_200, 1_500, 1_800, 2_000],
    },
    index=YEARS,
)

# Cas analyste : montée en charge plus lente (accès aux batteries usagées, capacité de l'atelier),
# pression sur les prix face aux batteries neuves importées et marge brute plafonnée à 48 %.
ANALYST = pd.DataFrame(
    {
        "batteries_reconditionnees": [3_000, 8_000, 19_000, 36_000, 58_000, 85_000],
        "prix_moyen_eur": [320, 305, 295, 288, 282, 280],
        "marge_brute_pct": [0.38, 0.41, 0.44, 0.46, 0.48, 0.48],
        "frais_fixes_keur": [1_300, 2_200, 3_400, 4_800, 6_400, 8_000],
        "capex_keur": [300, 700, 1_000, 1_200, 1_400, 1_600],
    },
    index=YEARS,
)

CASH_START_KEUR = 900          # trésorerie disponible début 2026
ROUND_KEUR = 4_000             # levée en cours (série A)
FOUNDERS_PRE_MONEY_KEUR = 12_000


def p_and_l(bp: pd.DataFrame) -> pd.DataFrame:
    df = bp.copy()
    df["chiffre_affaires_keur"] = df["batteries_reconditionnees"] * df["prix_moyen_eur"] / 1_000
    df["marge_brute_keur"] = df["chiffre_affaires_keur"] * df["marge_brute_pct"]
    df["ebitda_keur"] = df["marge_brute_keur"] - df["frais_fixes_keur"]
    df["marge_ebitda_pct"] = df["ebitda_keur"] / df["chiffre_affaires_keur"] * 100
    df["flux_tresorerie_keur"] = df["ebitda_keur"] - df["capex_keur"]
    df["croissance_ca_pct"] = df["chiffre_affaires_keur"].pct_change() * 100
    return df


def cash_runway(pl: pd.DataFrame, raise_keur: float) -> pd.Series:
    """Trésorerie de fin d'année après la levée (encaissée début 2026)."""
    return CASH_START_KEUR + raise_keur + pl["flux_tresorerie_keur"].cumsum()


# ---------------------------------------------------------------------------
# 2. Valorisation
#    A) Méthode VC classique : cas analyste, actualisé au TRI cible d'un fonds early-stage
#       (ce taux élevé intègre déjà le risque d'échec : on ne pondère pas en plus).
#    B) Contrôle : scénarios pondérés par leur probabilité, actualisés à un taux plus faible.
# ---------------------------------------------------------------------------

TARGET_IRR = 0.35            # TRI cible d'un fonds pour une série A
WEIGHTED_RATE = 0.20         # taux d'actualisation des scénarios pondérés
YEARS_TO_EXIT = 5            # sortie fin 2031
FUTURE_DILUTION = 0.30       # dilution par les levées futures avant la sortie

SCENARIOS = {
    # probabilité, multiple de la valeur d'entreprise sur le CA 2031, base de CA
    "Échec (cession des actifs)": {"proba": 0.30, "multiple_ca": 0.3, "base": "analyste"},
    "Cas analyste": {"proba": 0.50, "multiple_ca": 2.5, "base": "analyste"},
    "Cas fondateurs": {"proba": 0.20, "multiple_ca": 3.0, "base": "fondateurs"},
}


def scenarios(pl_f: pd.DataFrame, pl_a: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for name, s in SCENARIOS.items():
        revenue = (pl_a if s["base"] == "analyste" else pl_f).loc[2031, "chiffre_affaires_keur"]
        rows.append({"scenario": name, "probabilite": s["proba"], "ca_2031_keur": revenue,
                     "multiple_ca": s["multiple_ca"], "valeur_sortie_keur": revenue * s["multiple_ca"]})
    return pd.DataFrame(rows)


def valuation(sc: pd.DataFrame) -> pd.DataFrame:
    exit_analyst = sc.set_index("scenario").loc["Cas analyste", "valeur_sortie_keur"]
    post_vc = exit_analyst * (1 - FUTURE_DILUTION) / (1 + TARGET_IRR) ** YEARS_TO_EXIT
    expected_exit = float((sc["probabilite"] * sc["valeur_sortie_keur"]).sum())
    post_w = expected_exit * (1 - FUTURE_DILUTION) / (1 + WEIGHTED_RATE) ** YEARS_TO_EXIT
    return pd.DataFrame(
        {"methode": ["A) Méthode VC (cas analyste, TRI cible 35 %)",
                     "B) Scénarios pondérés (actualisés à 20 %)"],
         "valeur_sortie_keur": [exit_analyst, expected_exit],
         "post_money_keur": [post_vc, post_w],
         "pre_money_keur": [post_vc - ROUND_KEUR, post_w - ROUND_KEUR]}
    )


# ---------------------------------------------------------------------------
# 3. Impact (hypothèses de l'étude de cas)
# ---------------------------------------------------------------------------

KG_CO2_EVITE_PAR_BATTERIE = 25     # batterie de 0,5 kWh : ~70 % de l’empreinte de fabrication d’une neuve évitée (hypothèse)
EMPLOIS_INSERTION_PAR_10K_BATT = 8   # salariés en parcours d’insertion pour 10 000 batteries par an (hypothèse)


def impact(pl: pd.DataFrame) -> pd.DataFrame:
    df = pd.DataFrame(index=pl.index)
    df["batteries_reconditionnees"] = pl["batteries_reconditionnees"]
    df["tco2e_evitees"] = pl["batteries_reconditionnees"] * KG_CO2_EVITE_PAR_BATTERIE / 1_000
    df["emplois_insertion"] = (pl["batteries_reconditionnees"] / 10_000 * EMPLOIS_INSERTION_PAR_10K_BATT).round()
    df["tco2e_cumulees"] = df["tco2e_evitees"].cumsum()
    return df


def main():
    pl_f, pl_a = p_and_l(FOUNDERS), p_and_l(ANALYST)
    pl_f.to_csv(OUT / "bp_fondateurs.csv", float_format="%.1f")
    pl_a.to_csv(OUT / "bp_analyste.csv", float_format="%.1f")

    cash_f, cash_a = cash_runway(pl_f, ROUND_KEUR), cash_runway(pl_a, ROUND_KEUR)
    cash = pd.DataFrame({"tresorerie_fin_annee_fondateurs_keur": cash_f,
                         "tresorerie_fin_annee_analyste_keur": cash_a})
    cash.to_csv(OUT / "tresorerie.csv", float_format="%.0f")

    vc = scenarios(pl_f, pl_a)
    vc.to_csv(OUT / "scenarios_sortie.csv", index=False, float_format="%.2f")
    val = valuation(vc)
    val.to_csv(OUT / "valorisation.csv", index=False, float_format="%.0f")

    # Rendement du fonds selon le prix d'entrée (ticket de 1,5 M€ dans le tour de 4 M€)
    ticket = 1_500
    entry = []
    for pre in (6_000, 7_000, 8_000, 9_000, 10_000, 12_000):
        stake = ticket / (pre + ROUND_KEUR)
        m_case = {r.scenario: r.valeur_sortie_keur * stake * (1 - FUTURE_DILUTION) / ticket for r in vc.itertuples()}
        expected = sum(SCENARIOS[k]["proba"] * v for k, v in m_case.items())
        entry.append({"pre_money_keur": pre, "participation_pct": stake * 100,
                      "multiple_cas_analyste": m_case["Cas analyste"], "multiple_espere": expected,
                      "tri_espere_pct": (expected ** (1 / YEARS_TO_EXIT) - 1) * 100})
    entry = pd.DataFrame(entry)
    entry.to_csv(OUT / "rendement_selon_prix.csv", index=False, float_format="%.2f")

    imp = impact(pl_a)
    imp.to_csv(OUT / "impact_cas_analyste.csv", float_format="%.0f")

    # Contrôles
    assert (pl_a["chiffre_affaires_keur"] <= pl_f["chiffre_affaires_keur"]).all(), "Le cas analyste doit être prudent"
    assert abs(vc["probabilite"].sum() - 1) < 1e-9, "Les probabilités doivent sommer à 1"
    breakeven_f = pl_f.index[pl_f["ebitda_keur"] > 0].min()
    breakeven_a = pl_a.index[pl_a["ebitda_keur"] > 0].min()

    # ---- Graphiques -----------------------------------------------------------
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4))
    axes[0].plot(YEARS, pl_f["chiffre_affaires_keur"] / 1_000, marker="o", color="#c55a11", label="Fondateurs")
    axes[0].plot(YEARS, pl_a["chiffre_affaires_keur"] / 1_000, marker="o", color="#1f4e79", label="Analyste")
    axes[0].set_title("Chiffre d'affaires (M€)")
    axes[0].legend(frameon=False)
    axes[1].plot(YEARS, pl_f["ebitda_keur"] / 1_000, marker="o", color="#c55a11", label="Fondateurs")
    axes[1].plot(YEARS, pl_a["ebitda_keur"] / 1_000, marker="o", color="#1f4e79", label="Analyste")
    axes[1].axhline(0, color="black", linewidth=0.8)
    axes[1].set_title("EBITDA (M€)")
    fig.suptitle(f"Le cas analyste retarde la rentabilité de {breakeven_f} à {breakeven_a}")
    fig.tight_layout()
    fig.savefig(OUT / "bp_fondateurs_vs_analyste.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 3.8))
    ax.plot(YEARS, cash_a / 1_000, marker="o", color="#1f4e79", label="Cas analyste")
    ax.plot(YEARS, cash_f / 1_000, marker="o", color="#c55a11", label="Cas fondateurs")
    ax.axhline(0, color="#c00000", linewidth=0.8)
    ax.set_ylabel("Trésorerie de fin d'année (M€)")
    ax.set_title("Après la levée de 4 M€, il manque environ 1,5 M€ en 2029 dans le cas analyste")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(OUT / "tresorerie.png", dpi=150)
    plt.close(fig)

    pd.set_option("display.width", 170)
    cols = ["chiffre_affaires_keur", "croissance_ca_pct", "marge_brute_pct", "ebitda_keur", "marge_ebitda_pct",
            "flux_tresorerie_keur"]
    print("=== BP fondateurs ===")
    print(pl_f[cols].round(1).to_string())
    print("\n=== BP analyste ===")
    print(pl_a[cols].round(1).to_string())
    print("\n=== Trésorerie (k€) ===")
    print(cash.round(0).to_string())
    print("\n=== Scénarios de sortie ===")
    print(vc.round(1).to_string(index=False))
    print("\n=== Valorisation ===")
    print(val.round(0).to_string(index=False))
    print(f"Demande des fondateurs : pre-money de {FOUNDERS_PRE_MONEY_KEUR:,} k€")
    print("\n=== Rendement du fonds selon le prix d'entrée (ticket 1,5 M€) ===")
    print(entry.round(2).to_string(index=False))
    print("\n=== Impact (cas analyste) ===")
    print(imp.to_string())


if __name__ == "__main__":
    main()
