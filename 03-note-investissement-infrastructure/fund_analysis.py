"""
Note d'investissement – 3i Infrastructure plc (3iN), fonds d'infrastructure coté à Londres.

Calcule le track record (rendement sur actif net, croissance du dividende), l'impact des frais,
la décote de l'action et le TRI attendu par un investisseur selon trois scénarios.

Usage : python fund_analysis.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import brentq

OUT = Path(__file__).resolve().parent / "outputs"
OUT.mkdir(exist_ok=True)

# ---------------------------------------------------------------------------
# 1. Données publiées (exercice clos le 31 mars) – sources dans README.md
# ---------------------------------------------------------------------------

TRACK = pd.DataFrame(
    {
        "exercice": ["FY16", "FY17", "FY18", "FY19", "FY20", "FY21", "FY22", "FY23", "FY24", "FY25", "FY26"],
        "anr_par_action_p": [161.0, 169.0, 211.0, 234.7, 254.5, 268.1, 303.3, 336.2, 362.3, 386.2, 405.2],
        "dividende_p": [np.nan, 7.55, 7.85, 8.65, 9.20, 9.80, 10.45, 11.15, 11.90, 12.65, 13.45],
        "rendement_publie_pct": [np.nan] * 6 + [17.2, 14.7, 11.4, 10.1, 8.5],
    }
)

LATEST = {
    "anr_par_action_sept26_p": 416.4,   # actif net par action au 30 septembre 2026
    "cours_p": 387.5,                   # cours de bourse du 2 octobre 2026
    "dividende_cible_fy27_p": 14.30,
    "anr_meur_gbp": 3_841,              # actif net au 30 septembre 2026 (M£)
    "rcf_gbp_m": 1_200,                 # ligne de crédit renouvelable engagée (M£)
    "gearing_moyen_pct": 34,            # dette des participations / valeur d'entreprise
}

FEES = {
    "frais_gestion_tranches": [(1_250, 0.014), (2_250, 0.013), (float("inf"), 0.012)],  # en M£ de valeur brute
    "frais_transaction": 0.012,         # sur les nouveaux investissements
    "commission_performance": 0.20,     # au-delà d'un rendement de 8 % sur l'actif net
    "seuil_performance": 0.08,
}

PORTFOLIO_MEGATRENDS = {   # % de la valeur du portefeuille (pro forma, engagements inclus, mars 2026)
    "Transition énergétique": 50,
    "Digitalisation": 31,
    "Évolution démographique": 9,
    "Autres infrastructures critiques": 6,
    "Renouvellement des infrastructures essentielles": 4,
}


# ---------------------------------------------------------------------------
# 2. Track record
# ---------------------------------------------------------------------------


def track_record(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    # Rendement total approché sur l'actif net : (ANR fin + dividende) / ANR début - 1
    df["rendement_calcule_pct"] = (
        (df["anr_par_action_p"] + df["dividende_p"]) / df["anr_par_action_p"].shift(1) - 1
    ) * 100
    df["rendement_dividende_sur_anr_pct"] = df["dividende_p"] / df["anr_par_action_p"].shift(1) * 100
    return df


def management_fee_rate(gross_value_gbp_m: float) -> float:
    """Taux moyen de frais de gestion pour une valeur brute d'investissement donnée."""
    fee, lower = 0.0, 0.0
    for upper, rate in FEES["frais_gestion_tranches"]:
        slice_ = max(0.0, min(gross_value_gbp_m, upper) - lower)
        fee += slice_ * rate
        lower = upper
    return fee / gross_value_gbp_m


# ---------------------------------------------------------------------------
# 3. TRI de l'investisseur (achat en bourse, horizon 5 ans)
# ---------------------------------------------------------------------------


def investor_irr(nav_return: float, exit_discount: float, div_growth: float, years: int = 5) -> dict:
    price0 = LATEST["cours_p"]
    nav = LATEST["anr_par_action_sept26_p"]
    div = LATEST["dividende_cible_fy27_p"]
    flows = [-price0]
    for year in range(1, years + 1):
        nav = nav * (1 + nav_return) - div      # le dividende est prélevé sur l'actif net
        flows.append(div)
        div *= 1 + div_growth
    flows[-1] += nav * (1 - exit_discount)       # revente de l'action avec décote
    irr = brentq(lambda r: sum(f / (1 + r) ** t for t, f in enumerate(flows)), -0.9, 1.0)
    return {"tri_pct": irr * 100, "anr_final_p": nav, "prix_sortie_p": nav * (1 - exit_discount)}


SCENARIOS = {
    "Pessimiste": {"nav_return": 0.05, "exit_discount": 0.20, "div_growth": 0.03},
    "Central": {"nav_return": 0.09, "exit_discount": 0.07, "div_growth": 0.06},
    "Optimiste": {"nav_return": 0.11, "exit_discount": 0.00, "div_growth": 0.06},
}


# ---------------------------------------------------------------------------
# 4. Exécution
# ---------------------------------------------------------------------------


def main():
    tr = track_record(TRACK)
    tr.to_csv(OUT / "track_record.csv", index=False, float_format="%.2f")

    # Contrôle : le rendement recalculé doit être proche du rendement publié (écart < 1 point)
    check = tr.dropna(subset=["rendement_publie_pct"])
    gap = (check["rendement_calcule_pct"] - check["rendement_publie_pct"]).abs()
    assert (gap < 1.0).all(), f"Écart trop important avec les rendements publiés : {gap.max():.2f}"

    years = 10
    nav_cagr = (TRACK["anr_par_action_p"].iloc[-1] / TRACK["anr_par_action_p"].iloc[0]) ** (1 / years) - 1
    div_cagr = (TRACK["dividende_p"].iloc[-1] / TRACK["dividende_p"].iloc[1]) ** (1 / (years - 1)) - 1
    tr_mean = tr["rendement_calcule_pct"].mean()
    tr_std = tr["rendement_calcule_pct"].std()

    discount = LATEST["cours_p"] / LATEST["anr_par_action_sept26_p"] - 1
    div_yield = LATEST["dividende_cible_fy27_p"] / LATEST["cours_p"]
    gross_value = LATEST["anr_meur_gbp"] * 1.0   # approximation : valeur brute ≈ actif net (dette faible au niveau du fonds)
    fee_rate = management_fee_rate(gross_value)

    # Commission de performance si le rendement brut atteint 10 % : 20 % de (10 % - 8 %)
    perf_fee_at_10 = FEES["commission_performance"] * max(0.0, 0.10 - FEES["seuil_performance"])

    kpis = pd.DataFrame(
        {
            "indicateur": [
                "Croissance annuelle de l'ANR par action (FY16-FY26)",
                "Croissance annuelle du dividende (FY17-FY26)",
                "Rendement total moyen sur ANR (FY17-FY26)",
                "Écart-type du rendement annuel",
                "Décote du cours sur l'ANR (oct. 2026)",
                "Rendement du dividende cible FY27 au cours actuel",
                "Taux moyen des frais de gestion (sur ~3,8 Md£)",
                "Commission de performance si rendement de 10 %",
            ],
            "valeur_pct": [nav_cagr * 100, div_cagr * 100, tr_mean, tr_std, discount * 100,
                           div_yield * 100, fee_rate * 100, perf_fee_at_10 * 100],
        }
    )
    kpis.to_csv(OUT / "indicateurs_cles.csv", index=False, float_format="%.2f")

    scen = pd.DataFrame(
        [{"scenario": k, **v, **investor_irr(**v)} for k, v in SCENARIOS.items()]
    )
    scen.to_csv(OUT / "scenarios_tri.csv", index=False, float_format="%.3f")

    # ---- Graphiques ---------------------------------------------------------
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})

    fig, ax1 = plt.subplots(figsize=(9, 4.2))
    ax1.plot(tr["exercice"], tr["anr_par_action_p"], color="#1f4e79", marker="o", label="ANR par action (p)")
    ax1.set_ylabel("ANR par action (pence)")
    ax2 = ax1.twinx()
    ax2.bar(tr["exercice"], tr["dividende_p"], color="#c55a11", alpha=0.35, label="Dividende par action (p)")
    ax2.set_ylabel("Dividende (pence)")
    ax2.spines["top"].set_visible(False)
    ax1.set_zorder(ax2.get_zorder() + 1)
    ax1.patch.set_visible(False)
    lines = ax1.get_legend_handles_labels()
    bars = ax2.get_legend_handles_labels()
    ax1.legend(lines[0] + bars[0], lines[1] + bars[1], frameon=False, loc="upper left")
    ax1.set_title(f"3iN : ANR par action x{TRACK['anr_par_action_p'].iloc[-1] / TRACK['anr_par_action_p'].iloc[0]:.1f} "
                  f"en 10 ans ({nav_cagr * 100:.1f} % par an), dividende en hausse chaque année")
    fig.tight_layout()
    fig.savefig(OUT / "track_record.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 3.6))
    colors = ["#c00000", "#1f4e79", "#2e7d32"]
    ax.bar(scen["scenario"], scen["tri_pct"], color=colors, width=0.5)
    ax.axhline(8, color="black", linestyle="--", linewidth=0.8)
    ax.text(-0.3, 8.25, "Bas de la cible de rendement du fonds (8 %)", ha="left", fontsize=9)
    for i, v in enumerate(scen["tri_pct"]):
        ax.text(i, v + 0.3, f"{v:.1f} %", ha="center")
    ax.set_ylabel("TRI investisseur sur 5 ans (%)")
    ax.set_title("TRI attendu pour un achat au cours d'octobre 2026")
    fig.tight_layout()
    fig.savefig(OUT / "scenarios_tri.png", dpi=150)
    plt.close(fig)

    pd.set_option("display.width", 160)
    print("=== Track record ===")
    print(tr.round(2).to_string(index=False))
    print("\n=== Indicateurs clés ===")
    print(kpis.round(2).to_string(index=False))
    print("\n=== Scénarios de TRI (horizon 5 ans) ===")
    print(scen.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
