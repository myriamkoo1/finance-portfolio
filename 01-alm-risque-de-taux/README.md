# Simulation ALM et risque de taux d'un assureur vie (Python)

**Résultat clé :** l'assureur modélisé est exposé à la **baisse des taux**. Un choc de -200 pb réduit ses fonds propres économiques de **33 M€ (-33 %)**, car ses engagements (duration 10,8 ans) sont plus longs que ses obligations (8,9 ans). Réallouer 80 M€ d'OAT courte vers de l'OAT longue ramène la perte à presque zéro.

## Objectif

Mesurer comment une variation de la courbe des taux affecte le bilan économique d'un assureur vie :
- **à l'actif**, un portefeuille de 8 obligations (OAT, Bund, crédit investment grade) d'environ 1 040 M€ ;
- **au passif**, les prestations futures d'un portefeuille d'épargne (provision de 1 000 M€ revalorisée à 2,5 % par an) ;
- **les fonds propres économiques** = valeur de marché de l'actif − valeur actuelle du passif (environ 101 M€).

## Méthode

| Étape | Ce que fait le code |
|---|---|
| Courbe des taux | Courbe zéro-coupon de **Nelson-Siegel** (environ 2,2 % à 1 an, 3,1 % à 30 ans) |
| Valorisation | Actualisation de chaque flux ; les obligations d'entreprise ajoutent un **spread de crédit** |
| Sensibilités | **Duration effective**, **convexité**, duration de Macaulay (contrôle), DV01 des fonds propres |
| Stress-tests | **9 scénarios** : chocs parallèles ±100 et ±200 pb, pentification, aplatissement, chocs sur les taux courts, choc relatif inspiré de **Solvabilité II** |
| VaR | **Monte Carlo** (20 000 tirages) sur 3 facteurs de taux (niveau, pente, courbure) : VaR et Expected Shortfall à 1 jour (99 %) et à 1 an (99,5 %) |
| Couverture | Test d'un arbitrage **neutre en valeur** pour réduire le gap de duration |
| Contrôles | Assertions automatiques : cohérence des durations, sens des chocs, précision de l'approximation de Taylor, neutralité de l'arbitrage |

## Résultats

### Bilan initial

| | Actif | Passif | Fonds propres |
|---|---|---|---|
| Valeur de marché (M€) | 1 042,2 | 941,1 | 101,1 |
| Duration effective (ans) | 8,94 | 10,81 | |
| Convexité | 127,6 | 202,0 | |

### Stress-tests

![Stress-tests](outputs/stress_tests_fonds_propres.png)

- Les scénarios de **baisse des taux** et d'**aplatissement** sont les plus coûteux : le passif, plus long, gagne plus de valeur que l'actif.
- La perte est **asymétrique** (-33 M€ à -200 pb contre +9 M€ à +200 pb) : la convexité du passif (202) est bien plus forte que celle de l'actif (128).

### Approximation duration-convexité (passif)

| Choc | Réévaluation complète | Duration seule | Duration + convexité |
|---|---|---|---|
| -200 pb | +248,3 M€ | +203,4 M€ | +241,5 M€ |
| +100 pb | -92,9 M€ | -101,7 M€ | -92,2 M€ |

La duration seule se trompe de 45 M€ pour un choc de 200 pb ; ajouter la convexité ramène l'écart à 7 M€.

### VaR des fonds propres

| Mesure | Montant |
|---|---|
| VaR 99 % à 1 jour | 1,4 M€ |
| VaR 99,5 % à 1 an | 46,6 M€ |
| Expected Shortfall 99,5 % à 1 an | 56,8 M€ |

![Distribution](outputs/distribution_var.png)

### Piste de couverture

Vendre 80 M€ (en valeur de marché) d'OAT 2029 pour acheter de l'OAT 2056 :

| Indicateur | Avant | Après |
|---|---|---|
| Gap de duration | -1,86 an | -0,64 an |
| Variation des fonds propres si -200 pb | -33,0 M€ | +2,4 M€ |
| Variation des fonds propres si +200 pb | +8,8 M€ | -10,9 M€ |

Le bon objectif n'est pas un gap de duration nul mais une **duration en valeur** équilibrée (actif × duration ≈ passif × duration) : l'actif étant plus gros que le passif, il faut moins de duration à l'actif pour couvrir le passif.

## Limites

- Données **illustratives** : portefeuille, courbe et passif sont fictifs mais construits avec des ordres de grandeur réalistes.
- Le passif est modélisé sans options (pas de rachats dynamiques ni de taux minimum garanti), et le reliquat de provision est versé en année 30.
- Les volatilités de la VaR sont des hypothèses, non estimées sur des données de marché historiques.
- La duration de l'actif est calculée sur les flux agrégés, sans les spreads de crédit.

## Lancer le projet

```bash
pip install -r ../requirements.txt
python src/main.py
```

Les tableaux (CSV) et graphiques (PNG) sont enregistrés dans `outputs/`.

## Structure

```
01-alm-risque-de-taux/
├── src/
│   ├── alm.py     # courbe, valorisation, scénarios, VaR
│   └── main.py    # lance l'analyse, les contrôles et les graphiques
└── outputs/       # résultats CSV et graphiques PNG
```
