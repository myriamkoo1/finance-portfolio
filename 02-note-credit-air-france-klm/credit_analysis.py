"""
Analyse crédit d'Air France-KLM à partir des comptes publiés.

Calcule les ratios de crédit (levier, couverture, rentabilité, liquidité, flux de trésorerie),
applique une grille de notation simplifiée et produit les tableaux et graphiques de la note.

Usage : python credit_analysis.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

OUT = Path(__file__).resolve().parent / "outputs"
OUT.mkdir(exist_ok=True)

# ---------------------------------------------------------------------------
# 1. Données publiées (M€) – sources dans README.md
#    FY = exercice au 31 décembre ; LTM sept. 2026 = 12 mois glissants au 30 septembre 2026
# ---------------------------------------------------------------------------

DATA = {
    "FY2024": {
        "chiffre_affaires": 31_459,
        "ebitda": 4_244,            # EBITDA courant
        "resultat_operationnel": 1_601,
        "resultat_net": 489,
        "charges_interets": 631,    # charges d'intérêts brutes (dette financière + loyers)
        "cout_dette_nette": 328,
        "dette_nette": 7_332,
        "liquidite": None,          # non chiffrée dans le communiqué FY2025 ("même niveau" que fin 2025)
        "fonds_propres": 799,
        "fcf_recurrent": 271,       # recurring adjusted operating free cash flow
        "capex_net": None,
    },
    "FY2025": {
        "chiffre_affaires": 33_007,
        "ebitda": 5_058,
        "resultat_operationnel": 2_004,
        "resultat_net": 1_754,
        "charges_interets": 627,
        "cout_dette_nette": 431,
        "dette_nette": 8_392,
        "liquidite": 9_400,         # cash at hand
        "fonds_propres": 2_364,
        "fcf_recurrent": 1_030,
        "capex_net": 3_058,
    },
}

# Données du 3e trimestre 2026 (9 mois) et de la même période 2025
NINE_MONTHS = {
    "chiffre_affaires": {"9M2026": 26_672, "9M2025": 24_821},
    "resultat_operationnel_ajuste": {"9M2026": 1_824, "9M2025": 1_651},
    "interets_dette_financiere": {"9M2026": 265, "9M2025": 243},
    "interets_dette_locative": {"9M2026": 250, "9M2025": 237},
    "fcf_recurrent": {"9M2026": 1_354, "9M2025": 784},
}
SEPT_2026 = {
    "ebitda_ltm": 5_372,      # EBITDA ajusté 12 mois glissants (IFRS 18)
    "dette_nette": 8_757,
    "liquidite": 10_500,      # trésorerie nette 6,9 Md€ + lignes de crédit non tirées 3,6 Md€
    "fonds_propres": 4_012,
}

RATINGS_AGENCES = {"S&P": "BB+", "Fitch": "BBB-"}


def ltm(metric_fy2025: float, key: str) -> float:
    """Douze mois glissants = FY2025 + 9M2026 - 9M2025."""
    nm = NINE_MONTHS[key]
    return metric_fy2025 + nm["9M2026"] - nm["9M2025"]


def build_ltm() -> dict:
    fy = DATA["FY2025"]
    interets_9m_26 = NINE_MONTHS["interets_dette_financiere"]["9M2026"] + NINE_MONTHS["interets_dette_locative"]["9M2026"]
    interets_9m_25 = NINE_MONTHS["interets_dette_financiere"]["9M2025"] + NINE_MONTHS["interets_dette_locative"]["9M2025"]
    return {
        "chiffre_affaires": ltm(fy["chiffre_affaires"], "chiffre_affaires"),
        "ebitda": SEPT_2026["ebitda_ltm"],
        "resultat_operationnel": ltm(fy["resultat_operationnel"], "resultat_operationnel_ajuste"),
        "resultat_net": None,
        "charges_interets": fy["charges_interets"] + interets_9m_26 - interets_9m_25,
        "cout_dette_nette": None,
        "dette_nette": SEPT_2026["dette_nette"],
        "liquidite": SEPT_2026["liquidite"],
        "fonds_propres": SEPT_2026["fonds_propres"],
        "fcf_recurrent": ltm(fy["fcf_recurrent"], "fcf_recurrent"),
        "capex_net": None,
    }


# ---------------------------------------------------------------------------
# 2. Ratios de crédit
# ---------------------------------------------------------------------------


def ratios(d: dict) -> dict:
    def safe(a, b):
        return None if a is None or b in (None, 0) else a / b

    return {
        "Marge opérationnelle (%)": safe(d["resultat_operationnel"], d["chiffre_affaires"]) * 100,
        "Marge d'EBITDA (%)": safe(d["ebitda"], d["chiffre_affaires"]) * 100,
        "Dette nette / EBITDA (x)": safe(d["dette_nette"], d["ebitda"]),
        "EBITDA / charges d'intérêts (x)": safe(d["ebitda"], d["charges_interets"]),
        "Résultat opérationnel / charges d'intérêts (x)": safe(d["resultat_operationnel"], d["charges_interets"]),
        "FCF récurrent / dette nette (%)": (safe(d["fcf_recurrent"], d["dette_nette"]) or 0) * 100,
        "Liquidité / chiffre d'affaires (%)": (safe(d["liquidite"], d["chiffre_affaires"]) * 100
                                               if d["liquidite"] else None),
        "Dette nette / fonds propres (x)": safe(d["dette_nette"], d["fonds_propres"]),
    }


# ---------------------------------------------------------------------------
# 3. Grille de notation simplifiée
#    Échelle numérique : A- = 7, BBB+ = 8, BBB = 9, BBB- = 10, BB+ = 11, BB = 12, BB- = 13
# ---------------------------------------------------------------------------

SCALE = {7: "A-", 8: "BBB+", 9: "BBB", 10: "BBB-", 11: "BB+", 12: "BB", 13: "BB-", 14: "B+"}


def grade_leverage(x):          # dette nette / EBITDA
    return 7 if x < 1.0 else 8 if x < 2.0 else 9 if x < 2.5 else 10 if x < 3.0 else 11 if x < 3.5 else 12


def grade_coverage(x):          # EBITDA / intérêts
    return 7 if x >= 12 else 8 if x >= 10 else 9 if x >= 7 else 10 if x >= 5 else 11 if x >= 4 else 12


def grade_margin(x):            # marge opérationnelle (%)
    return 7 if x >= 15 else 8 if x >= 12 else 9 if x >= 10 else 10 if x >= 8 else 11 if x >= 7 else 12


def grade_liquidity(x):         # liquidité / CA (%)
    return 7 if x >= 25 else 8 if x >= 20 else 9 if x >= 15 else 10 if x >= 10 else 12


def scorecard(r: dict) -> pd.DataFrame:
    margin = r["Marge opérationnelle (%)"]
    leverage = r["Dette nette / EBITDA (x)"]
    coverage = r["EBITDA / charges d'intérêts (x)"]
    liquidity = r["Liquidité / chiffre d'affaires (%)"]
    rows = [
        # facteur, poids, note numérique, justification
        ("Taille et diversification", 0.15, 9,
         "CA de près de 35 Md€, 2 hubs (CDG, Schiphol), activités passage, cargo, maintenance, Transavia"),
        ("Risque sectoriel (transport aérien)", 0.20, 12,
         "Secteur très cyclique, exposé au carburant, aux chocs géopolitiques et aux grèves"),
        ("Rentabilité", 0.15, grade_margin(margin),
         f"Marge opérationnelle de {margin:.1f} %, encore modeste"),
        ("Levier", 0.20, grade_leverage(leverage),
         f"Dette nette / EBITDA de {leverage:.1f}x, dans la cible de 1,5-2,0x"),
        ("Couverture des intérêts", 0.10, grade_coverage(coverage),
         f"EBITDA / intérêts de {coverage:.1f}x"),
        ("Liquidité", 0.10, grade_liquidity(liquidity),
         f"Liquidité de 10,5 Md€, soit {liquidity:.0f} % du CA"),
        ("Structure financière et flexibilité", 0.10, 12,
         "Fonds propres encore faibles (4,0 Md€), recours aux hybrides, capex d'environ 3 Md€ par an"),
    ]
    df = pd.DataFrame(rows, columns=["facteur", "poids", "note_num", "justification"])
    df["note"] = df["note_num"].map(SCALE)
    return df


def implied_rating(df: pd.DataFrame) -> tuple[float, str]:
    score = float((df["poids"] * df["note_num"]).sum())
    return score, SCALE[int(round(score))]


# ---------------------------------------------------------------------------
# 4. Exécution
# ---------------------------------------------------------------------------


def main():
    periods = {"FY2024": DATA["FY2024"], "FY2025": DATA["FY2025"], "LTM sept. 2026": build_ltm()}
    table = pd.DataFrame({p: ratios(d) for p, d in periods.items()})
    table.to_csv(OUT / "ratios_credit.csv", float_format="%.2f")

    # Contrôles : les ratios recalculés doivent correspondre aux ratios publiés par le groupe
    assert abs(table.loc["Dette nette / EBITDA (x)", "FY2025"] - 1.7) < 0.05   # publié : 1,7x
    assert abs(table.loc["Dette nette / EBITDA (x)", "FY2024"] - 1.7) < 0.05   # publié : 1,7x
    assert abs(table.loc["Dette nette / EBITDA (x)", "LTM sept. 2026"] - 1.6) < 0.05  # publié : 1,6x
    assert abs(table.loc["Marge opérationnelle (%)", "FY2025"] - 6.1) < 0.05   # publié : 6,1 %

    sc = scorecard(table["LTM sept. 2026"].to_dict())
    score, rating = implied_rating(sc)
    sc.to_csv(OUT / "grille_notation.csv", index=False, float_format="%.2f")

    # Sensibilité : quel EBITDA ferait sortir le levier de la zone investment grade de la grille ?
    nd = SEPT_2026["dette_nette"]
    stress = []
    for drop in (0, 10, 20, 30, 40, 50):
        ebitda = SEPT_2026["ebitda_ltm"] * (1 - drop / 100)
        lev = nd / ebitda
        # La baisse d'EBITDA se répercute euro pour euro sur le résultat opérationnel
        ltm_d = periods["LTM sept. 2026"]
        op = ltm_d["resultat_operationnel"] - (SEPT_2026["ebitda_ltm"] - ebitda)
        sc_s = scorecard({**table["LTM sept. 2026"].to_dict(),
                          "Marge opérationnelle (%)": op / ltm_d["chiffre_affaires"] * 100,
                          "Dette nette / EBITDA (x)": lev,
                          "EBITDA / charges d'intérêts (x)": ebitda / periods["LTM sept. 2026"]["charges_interets"]})
        stress.append({"baisse_ebitda_pct": drop, "ebitda_meur": ebitda, "levier_x": lev,
                       "note_implicite": implied_rating(sc_s)[1]})
    stress = pd.DataFrame(stress)
    stress.to_csv(OUT / "sensibilite_ebitda.csv", index=False, float_format="%.2f")

    # Graphique : levier et couverture
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    x = list(table.columns)
    axes[0].axhspan(1.5, 2.0, color="#c55a11", alpha=0.15, label="Cible du groupe : 1,5-2,0x", zorder=0)
    axes[0].bar(x, table.loc["Dette nette / EBITDA (x)"], color="#1f4e79", width=0.5, zorder=2)
    axes[0].set_ylim(0, 2.6)
    axes[0].set_title("Dette nette / EBITDA (x)")
    axes[0].legend(frameon=False, loc="upper left")
    for i, v in enumerate(table.loc["Dette nette / EBITDA (x)"]):
        axes[0].text(i, v + 0.03, f"{v:.2f}x", ha="center", zorder=3)
    axes[1].bar(x, table.loc["EBITDA / charges d'intérêts (x)"], color="#1f4e79", width=0.5)
    axes[1].set_title("EBITDA / charges d'intérêts (x)")
    for i, v in enumerate(table.loc["EBITDA / charges d'intérêts (x)"]):
        axes[1].text(i, v + 0.1, f"{v:.1f}x", ha="center")
    fig.suptitle("Air France-KLM : un levier stable et une couverture des intérêts en amélioration")
    fig.tight_layout()
    fig.savefig(OUT / "levier_couverture.png", dpi=150)
    plt.close(fig)

    pd.set_option("display.width", 160)
    print("=== Ratios de crédit ===")
    print(table.round(2).to_string())
    print("\n=== Grille de notation (LTM sept. 2026) ===")
    print(sc[["facteur", "poids", "note", "justification"]].to_string(index=False))
    print(f"\nScore pondéré : {score:.2f} -> note implicite : {rating}")
    print(f"Notes des agences : {RATINGS_AGENCES}")
    print("\n=== Sensibilité à une baisse de l'EBITDA ===")
    print(stress.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
