"""
Modèle de financement de projet d'une centrale solaire au sol de 50 MWc dans le sud de la France.

- Revenus : complément de rémunération sur 20 ans (prix garanti issu d'un appel d'offres CRE),
  puis vente au prix de marché jusqu'à la fin de vie (30 ans).
- Dette senior « sculptée » : le service de la dette suit les flux disponibles (CFADS)
  pour respecter un ratio de couverture (DSCR) cible.
- Indicateurs bancaires : DSCR, LLCR, taux d'endettement ; TRI projet et TRI actionnaire.
- Sensibilités : production P90, prix, capex, opex, taux.

Projet fictif, hypothèses calées sur les données publiques de la CRE et de la filière.
Usage : python project_finance.py
"""

from dataclasses import dataclass, replace
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import brentq

OUT = Path(__file__).resolve().parent / "outputs"
OUT.mkdir(exist_ok=True)


@dataclass(frozen=True)
class Assumptions:
    puissance_mwc: float = 50.0
    productible_p50: float = 1_400.0     # kWh produits par kWc installé et par an (sud de la France)
    abattement_p90: float = 0.07         # production P90 = P50 x (1 - 7 %)
    scenario_p90: bool = False
    degradation: float = 0.004           # perte de rendement des panneaux par an
    capex_eur_wc: float = 0.75           # coût d'investissement (€/Wc)
    tarif_cr: float = 65.0               # prix garanti du complément de rémunération (€/MWh)
    duree_cr: int = 20
    prix_marche: float = 45.0            # prix de vente après le contrat (€/MWh)
    vie: int = 30
    opex_eur_kwc: float = 20.0           # maintenance, loyer foncier, assurance, taxes (€/kWc/an)
    inflation_opex: float = 0.02
    impot: float = 0.25                  # impôt sur les sociétés
    amortissement: int = 20              # amortissement linéaire de l'actif (ans)
    taux_dette: float = 0.045            # taux tout compris (swap + marge)
    maturite_dette: int = 18
    dscr_cible: float = 1.20             # DSCR de dimensionnement sur le cas P50
    gearing_max: float = 0.80            # dette maximale / capex


def operating_cash_flows(a: Assumptions) -> pd.DataFrame:
    years = np.arange(1, a.vie + 1)
    prod_factor = (1 - a.abattement_p90) if a.scenario_p90 else 1.0
    production_mwh = a.puissance_mwc * a.productible_p50 * prod_factor * (1 - a.degradation) ** (years - 1)
    price = np.where(years <= a.duree_cr, a.tarif_cr, a.prix_marche)
    revenue = production_mwh * price
    opex = a.puissance_mwc * 1_000 * a.opex_eur_kwc * (1 + a.inflation_opex) ** (years - 1)
    ebitda = revenue - opex
    capex = a.puissance_mwc * 1e6 * a.capex_eur_wc
    depreciation = np.where(years <= a.amortissement, capex / a.amortissement, 0.0)
    return pd.DataFrame({"annee": years, "production_mwh": production_mwh, "prix_eur_mwh": price,
                         "chiffre_affaires": revenue, "opex": opex, "ebitda": ebitda,
                         "amortissement": depreciation}).set_index("annee")


def size_debt(a: Assumptions) -> tuple[float, np.ndarray]:
    """Dette sculptée sur le cas P50 : service de la dette = CFADS / DSCR.

    La dette est la valeur actuelle des CFADS divisés par le DSCR cible, plafonnée à
    `gearing_max` du capex. Si le plafond s'applique, le DSCR effectif est supérieur à la cible.
    L'impôt dépend des intérêts : on itère jusqu'à convergence.
    """
    base = replace(a, scenario_p90=False)
    cf = operating_cash_flows(base)
    capex = a.puissance_mwc * 1e6 * a.capex_eur_wc
    t = np.arange(1, a.maturite_dette + 1)
    debt, dscr = 0.6 * capex, a.dscr_cible
    for _ in range(200):
        sched = debt_schedule(base, cf, debt, sculpt=True, dscr=dscr)
        pv_cfads = float(np.sum(sched["cfads"].to_numpy()[: a.maturite_dette] / (1 + a.taux_dette) ** t))
        new_debt = min(pv_cfads / a.dscr_cible, a.gearing_max * capex)
        new_dscr = pv_cfads / new_debt
        if abs(new_debt - debt) < 1 and abs(new_dscr - dscr) < 1e-9:
            break
        debt, dscr = new_debt, new_dscr
    sched = debt_schedule(base, cf, debt, sculpt=True, dscr=dscr)
    return debt, sched["service_dette"].to_numpy()[: a.maturite_dette]


def debt_schedule(a: Assumptions, cf: pd.DataFrame, debt: float, sculpt: bool,
                  service_profile: np.ndarray | None = None, dscr: float | None = None) -> pd.DataFrame:
    """Échéancier de la dette et flux pour l'actionnaire.

    - sculpt=True : le service de la dette est fixé à CFADS / DSCR cible (dimensionnement) ;
    - sinon : on applique le profil de service de dette déjà négocié (service_profile).
    """
    rows, balance = [], debt
    for y in cf.index:
        ebitda = cf.loc[y, "ebitda"]
        interest = balance * a.taux_dette if y <= a.maturite_dette else 0.0
        taxable = ebitda - cf.loc[y, "amortissement"] - interest
        tax = max(0.0, taxable) * a.impot
        cfads = ebitda - tax
        if y <= a.maturite_dette and balance > 1e-6:
            if sculpt:
                service = cfads / (dscr or a.dscr_cible)
            else:
                service = service_profile[y - 1]
            principal = min(max(service - interest, 0.0), balance)
            if y == a.maturite_dette:
                principal = balance  # solde résiduel (arrondi de la sculpture) remboursé à maturité
            service = principal + interest
        else:
            principal, service = 0.0, 0.0
        balance -= principal
        rows.append({"annee": y, "ebitda": ebitda, "impot": tax, "cfads": cfads, "interets": interest,
                     "principal": principal, "service_dette": service, "solde_dette": balance,
                     "flux_actionnaire": cfads - service})
    return pd.DataFrame(rows).set_index("annee")


def irr(flows) -> float:
    return brentq(lambda r: sum(f / (1 + r) ** i for i, f in enumerate(flows)), -0.9, 1.0)


def evaluate(a: Assumptions, debt: float | None = None, profile: np.ndarray | None = None) -> dict:
    """Si debt/profile sont donnés, on garde la dette déjà négociée (test de résistance bancaire)."""
    capex = a.puissance_mwc * 1e6 * a.capex_eur_wc
    if debt is None:
        debt, profile = size_debt(a)
    cf = operating_cash_flows(a)
    sched = debt_schedule(a, cf, debt, sculpt=False, service_profile=profile)
    equity = capex - debt

    in_debt = sched.loc[1:a.maturite_dette]
    dscr = in_debt["cfads"] / in_debt["service_dette"]
    # LLCR à l'origine : valeur actuelle des CFADS sur la durée de la dette / dette
    t = np.arange(1, a.maturite_dette + 1)
    llcr = float(np.sum(in_debt["cfads"].to_numpy() / (1 + a.taux_dette) ** t)) / debt

    # TRI projet après impôt, sans effet de la dette : impôt recalculé sans déduction des intérêts
    unlevered_tax = np.maximum(cf["ebitda"] - cf["amortissement"], 0) * a.impot
    project_flows = [-capex] + list(cf["ebitda"] - unlevered_tax)
    equity_flows = [-equity] + list(sched["flux_actionnaire"])
    lcoe_denominator = np.sum(cf["production_mwh"] / 1.06 ** cf.index)
    lcoe = (capex + np.sum(cf["opex"] / 1.06 ** cf.index)) / lcoe_denominator
    return {
        "capex_meur": capex / 1e6, "dette_meur": debt / 1e6, "gearing_pct": debt / capex * 100,
        "dscr_min": float(dscr.min()), "dscr_moyen": float(dscr.mean()), "llcr": llcr,
        "tri_projet_pct": irr(project_flows) * 100, "tri_actionnaire_pct": irr(equity_flows) * 100,
        "lcoe_eur_mwh_6pct": lcoe, "sched": sched, "cf": cf,
    }


def main():
    a = Assumptions()
    base = evaluate(a)
    sched, cf = base["sched"], base["cf"]

    # ---- Contrôles ----------------------------------------------------------
    assert abs(sched.loc[a.maturite_dette, "solde_dette"]) < 1, "La dette n'est pas remboursée à maturité"
    assert abs(sched["principal"].sum() - base["dette_meur"] * 1e6) < 1, "Somme du principal incohérente"
    assert base["dscr_min"] > a.dscr_cible - 0.01, "DSCR sous la cible dans le cas de base"
    assert base["llcr"] >= base["dscr_min"] - 0.05, "LLCR incohérent"

    # ---- Sensibilités ---------------------------------------------------------
    # 1) Dette déjà signée sur le cas de base : on teste la résistance du projet (vue banque)
    debt0, profile0 = base["dette_meur"] * 1e6, base["sched"]["service_dette"].to_numpy()[: a.maturite_dette]
    stress_cases = {
        "Production P90 (-7 %)": replace(a, scenario_p90=True),
        "Production P99 (-12 %)": replace(a, scenario_p90=True, abattement_p90=0.12),
        "Opex +20 %": replace(a, opex_eur_kwc=a.opex_eur_kwc * 1.2),
        "Prix de marché après contrat 30 €/MWh": replace(a, prix_marche=30.0),
    }
    bank = []
    for name, case in stress_cases.items():
        r = evaluate(case, debt0, profile0)
        bank.append({"scenario": name, "dscr_min": r["dscr_min"], "tri_actionnaire_pct": r["tri_actionnaire_pct"]})
    bank = pd.DataFrame(bank)
    bank.to_csv(OUT / "stress_bancaire.csv", index=False, float_format="%.3f")

    # 2) Nouvelles hypothèses avant signature : la dette est redimensionnée
    resize_cases = {
        "Cas de base": a,
        "Capex +10 %": replace(a, capex_eur_wc=a.capex_eur_wc * 1.1),
        "Capex -10 %": replace(a, capex_eur_wc=a.capex_eur_wc * 0.9),
        "Taux de la dette +100 pb": replace(a, taux_dette=a.taux_dette + 0.01),
        "Prix garanti -10 %": replace(a, tarif_cr=a.tarif_cr * 0.9),
        "Prix garanti +10 %": replace(a, tarif_cr=a.tarif_cr * 1.1),
        "DSCR cible 1,30": replace(a, dscr_cible=1.30),
    }
    resized = []
    for name, case in resize_cases.items():
        r = evaluate(case)
        resized.append({"scenario": name, "dette_meur": r["dette_meur"], "gearing_pct": r["gearing_pct"],
                        "tri_projet_pct": r["tri_projet_pct"], "tri_actionnaire_pct": r["tri_actionnaire_pct"]})
    resized = pd.DataFrame(resized)
    resized.to_csv(OUT / "sensibilites_redimensionnees.csv", index=False, float_format="%.2f")

    summary = pd.DataFrame([{k: v for k, v in base.items() if k not in ("sched", "cf")}])
    summary.to_csv(OUT / "synthese.csv", index=False, float_format="%.3f")
    pd.concat([cf, sched.drop(columns=["ebitda"])], axis=1).to_csv(OUT / "modele_annuel.csv", float_format="%.0f")

    # ---- Graphiques -----------------------------------------------------------
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(figsize=(9.5, 4.3))
    ax.bar(sched.index, sched["cfads"] / 1e6, color="#bfbfbf", label="Flux disponibles pour la dette (CFADS)")
    ax.bar(sched.index, sched["service_dette"] / 1e6, color="#1f4e79", label="Service de la dette")
    ax.axvline(a.duree_cr + 0.5, color="#c55a11", linestyle="--", linewidth=1)
    ax.text(a.duree_cr + 0.7, ax.get_ylim()[1] * 0.92, "Fin du prix garanti", color="#c55a11", fontsize=9)
    ax.set_xlabel("Année d'exploitation")
    ax.set_ylabel("M€")
    ax.set_title(f"Dette sculptée : le service de la dette suit les flux (DSCR de {base['dscr_min']:.2f}x chaque année)".replace(".", ","))
    ax.legend(frameon=False, loc="upper right", bbox_to_anchor=(1, 0.88))
    fig.tight_layout()
    fig.savefig(OUT / "cfads_service_dette.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 3.8))
    b = bank.sort_values("dscr_min")
    colors = ["#c00000" if v < 1.05 else "#c55a11" if v < 1.15 else "#1f4e79" for v in b["dscr_min"]]
    ax.barh(b["scenario"], b["dscr_min"], color=colors)
    ax.axvline(1.0, color="black", linewidth=0.8)
    ax.axvline(1.05, color="#c00000", linestyle="--", linewidth=0.8)
    ax.text(1.052, len(b) - 0.55, "Seuil de défaut type : 1,05x", fontsize=8, color="#c00000")
    for y, v in enumerate(b["dscr_min"]):
        ax.text(v + 0.005, y, f"{v:.2f}x".replace(".", ","), va="center", fontsize=9)
    ax.set_xlim(0.9, max(1.3, b["dscr_min"].max() + 0.05))
    ax.set_xlabel("DSCR minimum sur la durée de la dette")
    ax.set_title("Résistance de la dette signée aux chocs")
    fig.tight_layout()
    fig.savefig(OUT / "stress_dscr.png", dpi=150)
    plt.close(fig)

    pd.set_option("display.width", 170)
    print("=== Synthèse (cas de base P50) ===")
    print(summary.round(3).to_string(index=False))
    print("\n=== Résistance de la dette signée ===")
    print(bank.round(3).to_string(index=False))
    print("\n=== Sensibilités avec redimensionnement de la dette ===")
    print(resized.round(2).to_string(index=False))
    print("\n=== Extrait du modèle (années 1, 10, 18, 21, 30) ===")
    print(sched.loc[[1, 10, 18, 21, 30]].round(0).to_string())


if __name__ == "__main__":
    main()
