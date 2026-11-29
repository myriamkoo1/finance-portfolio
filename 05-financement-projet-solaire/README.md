# Financement de projet – centrale solaire au sol de 50 MWc

**Conclusion :** le projet est **bancable**. Avec un prix garanti de 65 €/MWh pendant 20 ans, il supporte **30 M€ de dette senior (80 % du capex)** sur 18 ans, avec un **DSCR de 1,27x** chaque année. La dette résiste à une production P90 (DSCR minimum de **1,16x**) et le TRI actionnaire atteint **9,5 %**. Le point faible est le **prix de l'appel d'offres** : une offre 10 % moins chère ramène le TRI actionnaire à **5,4 %**.

*Projet fictif dans le sud de la France. Les hypothèses sont calées sur les données publiques de la CRE et de la filière (voir les sources).*

## 1. Le projet

| Hypothèse | Valeur |
|---|---|
| Puissance | 50 MWc, au sol |
| Productible P50 | 1 400 kWh/kWc/an (sud de la France), dégradation de 0,4 % par an |
| Production P90 | P50 − 7 % |
| Capex | 0,75 €/Wc, soit **37,5 M€** |
| Revenus | Complément de rémunération à **65 €/MWh** pendant 20 ans (appel d'offres CRE), puis vente au marché à 45 €/MWh jusqu'à 30 ans |
| Opex | 20 €/kWc/an (maintenance, loyer foncier, assurance, taxes), +2 % par an |
| Impôt | 25 %, amortissement linéaire sur 20 ans |

## 2. Structure de la dette

| Paramètre | Valeur |
|---|---|
| Type | Dette senior sans recours, **sculptée** (le remboursement suit les flux disponibles) |
| Maturité | 18 ans, soit 2 ans de marge avant la fin du prix garanti |
| Taux tout compris | 4,5 % |
| Dimensionnement | Le plus petit montant entre : valeur actuelle des CFADS ÷ DSCR cible de 1,20x, et 80 % du capex |
| Résultat | **30,0 M€** : c'est le plafond de 80 % qui s'applique, d'où un DSCR effectif de **1,27x** |

![CFADS et service de la dette](outputs/cfads_service_dette.png)

## 3. Résultats du cas de base

| Indicateur | Valeur |
|---|---|
| Dette / capex (gearing) | 80 % |
| DSCR minimum et moyen | 1,27x |
| LLCR | 1,27x |
| **TRI projet après impôt** (sans dette) | **5,4 %** |
| **TRI actionnaire** | **9,5 %** |
| Coût complet de production (LCOE, actualisé à 6 %) | 59 €/MWh |

Le levier fait passer le rendement de 5,4 % (projet) à 9,5 % (actionnaire) : la dette coûte 4,5 %, mais les intérêts sont déductibles et l'actionnaire n'apporte que 7,5 M€.

## 4. Résistance de la dette signée (vue banque)

La dette et son échéancier sont figés ; on choque l'exploitation.

| Scénario | DSCR minimum | TRI actionnaire |
|---|---|---|
| Production P90 (-7 %) | 1,16x | 6,4 % |
| Production P99 (-12 %) | 1,08x | 4,0 % |
| Opex +20 % | 1,16x | 6,9 % |
| Prix de marché de 30 €/MWh après le contrat | 1,27x | 8,3 % |

![Stress DSCR](outputs/stress_dscr.png)

- Même dans le scénario P99, le DSCR reste au-dessus de 1,05x, un seuil de défaut courant dans les contrats de crédit.
- Le prix de marché après 20 ans **n'affecte pas la dette** (remboursée en année 18), seulement l'actionnaire.

## 5. Sensibilités avant signature (dette redimensionnée)

| Scénario | Dette | TRI projet | TRI actionnaire |
|---|---|---|---|
| Cas de base | 30,0 M€ | 5,4 % | 9,5 % |
| Capex +10 % | 32,3 M€ | 4,5 % | 6,5 % |
| Capex -10 % | 27,0 M€ | 6,4 % | 13,1 % |
| Taux de la dette +100 pb | 29,8 M€ | 5,4 % | 7,8 % |
| Prix garanti -10 % (58,5 €/MWh) | 28,1 M€ | 4,2 % | 5,4 % |
| Prix garanti +10 % (71,5 €/MWh) | 30,0 M€ | 6,5 % | 13,8 % |
| DSCR cible de 1,30x | 29,2 M€ | 5,4 % | 9,1 % |

**Lecture :** le prix de l'offre et le capex comptent bien plus que le coût de la dette. Avec des appels d'offres de plus en plus concurrentiels, gagner un appel d'offres à un prix trop bas peut détruire la rentabilité pour l'actionnaire.

## 6. Bancabilité et risques

| Risque | Atténuation |
|---|---|
| Prix | Prix garanti 20 ans par l'État (complément de rémunération) : couvre toute la durée de la dette |
| Production | Dette dimensionnée sur P50 avec marge ; résiste au P90 et au P99 |
| Construction | Contrat clé en main (EPC) à prix fixe, garanties de performance (non modélisé) |
| Taux | Taux fixé par un swap à la signature |
| Fin de contrat | Dette remboursée 2 ans avant la fin du prix garanti |

## Limites

- Modèle annuel ; pas de phase de construction ni de comptes de réserve (DSRA).
- Prix garanti supposé non indexé, prix de marché supposé constant après 20 ans.
- Pas de valeur résiduelle ni de coût de démantèlement en fin de vie.

## Lancer le modèle

```bash
pip install -r ../requirements.txt
python project_finance.py
```

Le modèle vérifie que la dette est entièrement remboursée à maturité, que la somme du principal égale le montant emprunté et que le DSCR du cas de base respecte la cible.

## Sources des hypothèses

- [Photovoltaique.info – Coûts d'investissement par taille de centrale (0,7 à 0,8 €/Wc au-delà de 10 MWc)](https://www.photovoltaique.info/fr/preparer-un-projet/quelles-demarches-realiser/choisir-son-modele-economique/)
- [CRE – Appel d'offres PPE2 Neutre, 4e période (prix moyen PV au sol de 74,13 €/MWh, rémunération sur 20 ans)](https://www.cre.fr/fileadmin/Documents/Deliberations/2025/251118_2025-257_AO_PPE2_Neutre_4eP.pdf)
- [CRE – Rapport sur l'appel d'offres éolien, 11e période (prix à terme 2029 de 54,9 €/MWh)](https://www.cre.fr/fileadmin/Documents/Deliberations/2026/260624_2026-129_Eolien_11eP_rapport.pdf)
- [CRE – Coûts et productible du photovoltaïque (productible plus élevé dans le sud)](https://cre.fr/content/download/20543/261330)
