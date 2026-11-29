# DCF d'un immeuble de bureaux dans le QCA parisien

**Conclusion :** au prix demandé de **55 M€ net vendeur**, l'immeuble ne rapporte que **5,8 % de TRI non levé** en gestion courante, sous le rendement exigé de 6,5 %. Deux options : négocier le prix à **51,8 M€ maximum**, ou acheter au prix demandé avec un **plan de repositionnement** (rénovation lourde des surfaces libérées), qui porte le TRI à **7,0 % non levé et 8,8 % levé**.

*Immeuble fictif de 4 000 m² de seconde main dans le Quartier Central des Affaires (QCA). Les hypothèses de marché sont calées sur les études publiées en 2026 (voir les sources).*

## 1. L'actif

| Locataire | Surface | Loyer en place | Fin du bail |
|---|---|---|---|
| A – cabinet de conseil | 2 000 m² | 680 €/m²/an | fin de l'année 2 |
| B – société de gestion | 1 200 m² | 720 €/m²/an | fin de l'année 5 |
| C – start-up tech | 800 m² | 750 €/m²/an | fin de l'année 7 |
| **Total** | **4 000 m²** | **2,82 M€ par an** | |

Les loyers en place sont **sous le marché** : le loyer moyen de seconde main dans le QCA est d'environ 770 €/m², et les meilleurs immeubles neufs se louent plus de 1 100 €/m². Les trois baux arrivent à échéance pendant la détention : c'est à la fois un **risque de vacance** et une **opportunité de hausse des loyers**.

## 2. Hypothèses

| Hypothèse | Gestion courante | Repositionnement |
|---|---|---|
| Valeur locative de marché à la relocation (aujourd'hui) | 800 €/m²/an | 1 000 €/m²/an |
| Travaux à la relocation | 300 €/m² | 1 500 €/m² |
| Vacance après départ du locataire | 6 mois | 12 mois |
| Franchise de loyer accordée au nouveau locataire | 12 mois | 12 mois |

| Hypothèse commune | Valeur |
|---|---|
| Prix net vendeur / droits et frais d'acquisition | 55 M€ / 7,5 % (prix acte en mains : 59,1 M€) |
| Indexation des loyers / croissance de la valeur locative | 2,0 % / 1,5 % par an |
| Charges non récupérables / charges sur surfaces vides | 4 % des loyers / 60 €/m²/an |
| Honoraires de relocation | 15 % du loyer annuel |
| Taux de rendement à la sortie (sur le loyer net de l'année 11) | 5,00 %, soit environ 50 à 75 pb au-dessus du taux prime du QCA |
| Rendement exigé (taux d'actualisation) | 6,5 % |
| Financement | 50 % du prix net vendeur, à 4,2 % tout compris, remboursé in fine |

## 3. Résultats

| Indicateur | Gestion courante | Repositionnement |
|---|---|---|
| Rendement net initial | 4,6 % | 4,6 % |
| Valeur DCF (acte en mains) | 55,7 M€ | 61,9 M€ |
| VAN au prix demandé | **-3,4 M€** | **+2,7 M€** |
| Valeur de sortie (année 10) | 72,8 M€ | 90,0 M€ |
| **TRI non levé** | **5,8 %** | **7,0 %** |
| **TRI levé (fonds propres)** | **6,8 %** | **8,8 %** |
| Multiple des fonds propres | 1,8x | 2,2x |

![Flux des deux stratégies](outputs/flux_strategies.png)

**Lecture :** le repositionnement coûte cher à court terme (3 M€ de travaux et un flux négatif en année 3, puis de nouveaux travaux en années 6 et 8) et allonge la vacance. En échange, il porte le loyer net de 3,6 M€ à 4,5 M€ en année 11, ce qui augmente la valeur de revente de 17 M€.

## 4. Sensibilité (gestion courante)

![Sensibilité](outputs/sensibilite_tri.png)

- Le **taux de sortie** est la variable clé : +50 pb de taux de sortie coûtent environ 0,8 à 0,9 point de TRI.
- Même avec une croissance des loyers de 3 % par an, le TRI n'atteint 6,5 % que si le taux de sortie reste sous 5 %.

## 5. Risques

- **Vacance** : le marché francilien reste très offreur ; dans le QCA, la vacance a progressé à environ 7 % en 2026. Une relocation plus lente que prévu pèserait d'abord sur la stratégie de repositionnement.
- **Mesures d'accompagnement** : les propriétaires accordent des avantages importants (environ un quart du loyer en Île-de-France) ; la franchise de 12 mois retenue est cohérente avec ce niveau.
- **Dette** : en année 3 (départ du locataire A), le loyer net ne couvre plus les intérêts que 1,2 fois, ce qui pourrait enfreindre un covenant bancaire. Il faut négocier un covenant adapté ou prévoir un compte de réserve.
- **Taux** : le coût de la dette (4,2 %) est proche du rendement initial (4,6 %) ; le levier n'améliore que modestement le TRI.

## 6. Recommandation

**Ne pas acheter au prix demandé pour une simple gestion courante.** Proposer **52 M€ net vendeur maximum**, ou acheter au prix demandé avec un plan de repositionnement validé (budget de travaux, pré-commercialisation, certification environnementale), qui crée environ 2,7 M€ de valeur.

## Limites

- Immeuble et baux fictifs ; modèle annuel sans calcul mensuel de l'indexation.
- Les travaux du repositionnement sont supposés sans dépassement de budget.
- La fiscalité de l'investisseur n'est pas modélisée.

## Lancer le modèle

```bash
pip install -r ../requirements.txt
python dcf_bureaux.py
```

## Sources des hypothèses de marché

- [JLL – Investissement immobilier en France, T3 2026 (taux prime QCA entre 4,25 % et 4,50 %)](https://www.jll.com/fr-fr/newsroom/investissement-immobilier-france-t3-2026)
- [BNP Paribas Real Estate – Bureaux Île-de-France, T1 2026 (loyers moyens QCA neuf et seconde main)](https://www.realestate.bnpparibas.fr/media/france/2026-04/REVIEW%20BUREAUX%20IDF%20-%20T1%202026.pdf)
- [BNP Paribas Real Estate – Bureaux Île-de-France, T2 2026 (loyer prime, mesures d'accompagnement)](https://www.realestate.bnpparibas.fr/media/france/2026-08/REVIEW%20BUREAUX%20IDF%20-%20T2%202026.pdf)
- [Cushman & Wakefield – Réactions Immostat T3 2026 (vacance dans le QCA)](https://www.cushmanwakefield.com/fr-fr/france/news/2026/10/reactions-immostat-t3-2026)
- [Colliers – Marché de l'investissement, bilan 2025 (coût de la dette tout compris)](https://go.colliers.com/rs/427-KXE-423/images/Colliers%20March%c3%a9%20Investissement%20-%20Bilan%202025.pdf?version=0)
