"""
Lance l'ensemble de l'analyse ALM et enregistre les résultats dans outputs/.

Usage : python src/main.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import alm

OUT = Path(__file__).resolve().parents[1] / "outputs"
OUT.mkdir(exist_ok=True)

COLORS = {"actif": "#1f4e79", "passif": "#c55a11", "neutre": "#7f7f7f", "rouge": "#c00000"}


def main():
    curve = alm.BASE_CURVE
    portfolio = alm.bond_portfolio()
    liab = alm.liability_cashflows()

    # ---- 1. Bilan économique de départ -----------------------------------
    bs = alm.balance_sheet(portfolio, liab, curve)

    asset_cf = alm.asset_cashflows(portfolio)
    t = asset_cf.index.to_numpy(dtype=float)
    # Mesures de risque de l'actif (flux agrégés, spread moyen ignoré pour la duration)
    risk_a = alm.risk_measures(t, asset_cf.to_numpy(), curve)
    risk_l = alm.risk_measures(liab.index.to_numpy(dtype=float), liab.to_numpy(), curve)

    # Duration des fonds propres : sensibilité de A - L à un choc parallèle de 1 pb
    h = alm.BP
    fp_up = alm.balance_sheet(portfolio, liab, curve, lambda x: h * np.ones_like(x))["fonds_propres"]
    fp_dn = alm.balance_sheet(portfolio, liab, curve, lambda x: -h * np.ones_like(x))["fonds_propres"]
    dv01_fp = (fp_dn - fp_up) / 2  # variation des fonds propres pour 1 pb

    summary = pd.DataFrame(
        {
            "Actif": [bs["actif"], risk_a["duration"], risk_a["convexite"]],
            "Passif": [bs["passif"], risk_l["duration"], risk_l["convexite"]],
        },
        index=["Valeur de marché (M€)", "Duration effective (ans)", "Convexité"],
    )
    summary.loc["Valeur de marché (M€)", "Fonds propres"] = bs["fonds_propres"]
    summary.to_csv(OUT / "bilan_initial.csv", float_format="%.2f")

    # ---- 2. Contrôles de cohérence ---------------------------------------
    # a) La duration de Macaulay et la duration effective doivent être proches
    #    (taux continus : elles sont égales à l'arrondi numérique près).
    assert abs(risk_a["duration"] - risk_a["macaulay"]) < 0.05, "Duration actif incohérente"
    assert abs(risk_l["duration"] - risk_l["macaulay"]) < 0.05, "Duration passif incohérente"
    # b) Le passif doit être entièrement payé (somme des prestations > provision initiale)
    assert liab.sum() > 1000, "Les prestations ne couvrent pas la provision initiale"
    # c) Une hausse des taux doit faire baisser la valeur de l'actif et du passif
    up = alm.balance_sheet(portfolio, liab, curve, alm.SCENARIOS["Hausse parallèle +100 pb"])
    assert up["actif"] < bs["actif"] and up["passif"] < bs["passif"], "Sens des chocs incohérent"
    # d) Approximation duration-convexité proche de la réévaluation complète pour +100 pb
    dy = 100 * alm.BP
    approx_l = alm.duration_convexity_approx(risk_l["valeur"], risk_l["duration"], risk_l["convexite"], dy)
    exact_l = alm.liability_value(liab, curve, alm.SCENARIOS["Hausse parallèle +100 pb"]) - risk_l["valeur"]
    assert abs(approx_l - exact_l) / abs(exact_l) < 0.02, "Approximation de Taylor trop éloignée"

    # ---- 3. Stress-tests --------------------------------------------------
    stress = alm.run_stress_tests(portfolio, liab, curve)
    stress.to_csv(OUT / "stress_tests.csv", index=False, float_format="%.2f")

    # Comparaison approximation / réévaluation complète (chocs parallèles)
    comp = []
    for bp in (-200, -100, 100, 200):
        dy = bp * alm.BP
        shock = lambda x, dy=dy: dy * np.ones_like(x)
        exact = alm.liability_value(liab, curve, shock) - risk_l["valeur"]
        dur_only = -risk_l["valeur"] * risk_l["duration"] * dy
        dur_conv = alm.duration_convexity_approx(risk_l["valeur"], risk_l["duration"], risk_l["convexite"], dy)
        comp.append({"choc_pb": bp, "reevaluation_meur": exact, "duration_seule_meur": dur_only,
                     "duration_convexite_meur": dur_conv})
    comp = pd.DataFrame(comp)
    comp.to_csv(OUT / "approximation_passif.csv", index=False, float_format="%.2f")

    # ---- 4. VaR -------------------------------------------------------------
    var_1d = alm.equity_var(portfolio, liab, curve, horizon_days=1, level=0.99)
    var_1y = alm.equity_var(portfolio, liab, curve, horizon_days=250, level=0.995)
    var_table = pd.DataFrame(
        {
            "mesure": ["VaR 99 % à 1 jour", "Expected Shortfall 99 % à 1 jour",
                       "VaR 99,5 % à 1 an", "Expected Shortfall 99,5 % à 1 an"],
            "montant_meur": [var_1d["var"], var_1d["expected_shortfall"],
                             var_1y["var"], var_1y["expected_shortfall"]],
        }
    )
    var_table.to_csv(OUT / "var_fonds_propres.csv", index=False, float_format="%.2f")

    # ---- 4 bis. Piste de couverture : allonger la duration de l'actif ---------
    # On vend 80 M€ (valeur de marché) de l'OAT courte (2029) pour acheter
    # 80 M€ (valeur de marché) d'OAT longue (2056) : opération neutre en valeur.
    def price_per_nominal(line):
        one = portfolio[portfolio["ligne"] == line].copy()
        one["nominal_meur"] = 1.0
        return alm.asset_value(one, curve)

    amount = 80.0
    hedged = portfolio.astype({"nominal_meur": float})
    hedged.loc[hedged["ligne"] == "OAT 2029", "nominal_meur"] -= amount / price_per_nominal("OAT 2029")
    hedged.loc[hedged["ligne"] == "OAT 2056", "nominal_meur"] += amount / price_per_nominal("OAT 2056")
    assert abs(alm.asset_value(hedged, curve) - bs["actif"]) < 1e-6, "Arbitrage non neutre en valeur"
    cf_h = alm.asset_cashflows(hedged)
    risk_h = alm.risk_measures(cf_h.index.to_numpy(dtype=float), cf_h.to_numpy(), curve)
    stress_h = alm.run_stress_tests(hedged, liab, curve)
    hedge = pd.DataFrame(
        {
            "indicateur": ["Gap de duration (ans)", "Fonds propres initiaux (M€)",
                           "Variation FP si -200 pb (M€)", "Variation FP si +200 pb (M€)"],
            "portefeuille_initial": [
                risk_a["duration"] - risk_l["duration"], bs["fonds_propres"],
                stress.set_index("scenario").loc["Baisse parallèle -200 pb", "variation_fp_meur"],
                stress.set_index("scenario").loc["Hausse parallèle +200 pb", "variation_fp_meur"]],
            "apres_allongement": [
                risk_h["duration"] - risk_l["duration"],
                alm.balance_sheet(hedged, liab, curve)["fonds_propres"],
                stress_h.set_index("scenario").loc["Baisse parallèle -200 pb", "variation_fp_meur"],
                stress_h.set_index("scenario").loc["Hausse parallèle +200 pb", "variation_fp_meur"]],
        }
    )
    hedge.to_csv(OUT / "piste_couverture.csv", index=False, float_format="%.2f")

    # ---- 5. Graphiques ------------------------------------------------------
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})

    # a) Échéancier des flux actif / passif
    fig, ax = plt.subplots(figsize=(9, 4.5))
    w = 0.4
    ax.bar(asset_cf.index - w / 2, asset_cf.values, w, label="Flux de l'actif (coupons + remboursements)",
           color=COLORS["actif"])
    ax.bar(liab.index + w / 2, liab.values, w, label="Prestations du passif", color=COLORS["passif"])
    ax.set_xlabel("Année")
    ax.set_ylabel("M€")
    ax.set_title("Adossement actif-passif : les flux de l'actif ne couvrent pas le profil du passif")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(OUT / "flux_actif_passif.png", dpi=150)
    plt.close(fig)

    # b) Impact des stress-tests sur les fonds propres
    s = stress.sort_values("variation_fp_meur")
    fig, ax = plt.subplots(figsize=(9, 4.8))
    colors = [COLORS["rouge"] if v < 0 else COLORS["actif"] for v in s["variation_fp_meur"]]
    ax.barh(s["scenario"], s["variation_fp_meur"], color=colors)
    ax.axvline(0, color="black", linewidth=0.8)
    for y, v in enumerate(s["variation_fp_meur"]):
        ax.text(v + (1 if v >= 0 else -1), y, f"{v:+.1f}", va="center",
                ha="left" if v >= 0 else "right", fontsize=9)
    lo, hi = s["variation_fp_meur"].min(), s["variation_fp_meur"].max()
    ax.set_xlim(lo - 6, hi + 4)
    ax.set_xlabel("Variation des fonds propres économiques (M€)")
    ax.set_title(f"Stress-tests de taux – fonds propres initiaux : {bs['fonds_propres']:.0f} M€")
    fig.tight_layout()
    fig.savefig(OUT / "stress_tests_fonds_propres.png", dpi=150)
    plt.close(fig)

    # c) Courbe de base et deux chocs
    tt = np.linspace(0.5, 30, 200)
    fig, ax = plt.subplots(figsize=(9, 4.2))
    ax.plot(tt, curve.zero_rate(tt) * 100, color="black", label="Courbe de base")
    for name, c in [("Pentification (court -50 / long +100)", COLORS["actif"]),
                    ("Aplatissement (court +100 / long -50)", COLORS["passif"]),
                    ("Choc relatif type Solvabilité II (hausse)", COLORS["rouge"])]:
        ax.plot(tt, alm.shocked_rates(curve, tt, alm.SCENARIOS[name]) * 100, label=name, color=c)
    ax.set_xlabel("Maturité (ans)")
    ax.set_ylabel("Taux zéro-coupon (%)")
    ax.set_title("Courbe des taux de base (Nelson-Siegel) et exemples de chocs")
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "courbe_et_chocs.png", dpi=150)
    plt.close(fig)

    # d) Distribution du P&L des fonds propres à 1 an
    fig, ax = plt.subplots(figsize=(9, 4.2))
    ax.hist(var_1y["pnl"], bins=80, color=COLORS["neutre"])
    ax.axvline(-var_1y["var"], color=COLORS["rouge"], linestyle="--",
               label=f"VaR 99,5 % à 1 an : {var_1y['var']:.1f} M€")
    ax.set_xlabel("Variation des fonds propres à 1 an (M€)")
    ax.set_ylabel("Nombre de simulations")
    ax.set_title("Distribution simulée de la variation des fonds propres (20 000 scénarios)")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(OUT / "distribution_var.png", dpi=150)
    plt.close(fig)

    # ---- 6. Résumé console ----------------------------------------------------
    pd.set_option("display.width", 140)
    print("=== Bilan économique initial ===")
    print(summary.round(2).to_string())
    print(f"\nGap de duration (actif - passif) : {risk_a['duration'] - risk_l['duration']:.2f} ans")
    print(f"Sensibilité des fonds propres à +1 pb (DV01) : {-dv01_fp:+.3f} M€")
    print("\n=== Stress-tests ===")
    print(stress.round(2).to_string(index=False))
    print("\n=== Approximation de la variation du passif ===")
    print(comp.round(2).to_string(index=False))
    print("\n=== VaR des fonds propres ===")
    print(var_table.round(2).to_string(index=False))
    print("\n=== Piste de couverture : 80 M€ (valeur de marché) de l’OAT 2029 vers l’OAT 2056 ===")
    print(hedge.round(2).to_string(index=False))
    print("\nTous les contrôles de cohérence sont passés.")


if __name__ == "__main__":
    main()
