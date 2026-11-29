# Portfolio finance – Myriam Koraichy

Ingénieure diplômée de l'ISEP (data, gestion des risques), étudiante en finance à **UC Berkeley Haas**. Ce dépôt rassemble mes projets d'analyse financière : risque de taux, analyse crédit, investissement, immobilier et financement de projet.

[LinkedIn](https://www.linkedin.com/in/myriam-koraichy-540b48222/)

## Projets

| Projet | Thème | Résultat clé | Outils |
|---|---|---|---|
| [01 – Simulation ALM et risque de taux d'un assureur vie](01-alm-risque-de-taux/) | ALM, risque de taux, stress-tests, VaR | Une baisse des taux de 200 pb réduit les fonds propres de 33 % ; un arbitrage neutre en valeur de 80 M€ neutralise ce risque | Python (pandas, NumPy, SciPy, Matplotlib) |
| [02 – Note de crédit Air France-KLM](02-note-credit-air-france-klm/) | Analyse crédit, ratios, notation | Note proposée **BBB- / stable** (levier de 1,6x, liquidité de 10,5 Md€) | Python, comptes publiés 2024-2026 |
| [03 – Note d'investissement à impact : 3i Infrastructure](03-note-investissement-infrastructure/) | Fonds d'infrastructure, track record, frais, ESG, TRI | **Investir** avec une pondération modérée : TRI central d'environ 9 % sur 5 ans | Python, rapports annuels du fonds |
| [04 – DCF d'un immeuble de bureaux dans le QCA parisien](04-dcf-immobilier-bureaux-paris/) | Immobilier, DCF, TRI levé et non levé, création de valeur | Prix demandé trop élevé en gestion courante (TRI de 5,8 %) ; un repositionnement porte le TRI levé à 8,8 % | Python, études de marché 2026 |
| [05 – Financement de projet d'une centrale solaire de 50 MWc](05-financement-projet-solaire/) | Dette sculptée, DSCR, LLCR, bancabilité | Projet bancable : 30 M€ de dette (80 %), DSCR de 1,27x, TRI actionnaire de 9,5 % | Python, données CRE |
| [06 – Note d'investissement à impact : start-up (étude de cas)](06-note-investissement-startup-impact/) | Capital-risque, revue de BP, méthode VC, impact | Investir 1,5 M€ à 8 M€ de pre-money (12 M€ demandés) ; TRI espéré de 27 % | Python |

Chaque dossier contient un README qui présente l'objectif, la méthode, les résultats, les limites et les sources, ainsi que le code qui reproduit tous les chiffres.

## Lancer les projets

```bash
pip install -r requirements.txt

python 01-alm-risque-de-taux/src/main.py
python 02-note-credit-air-france-klm/credit_analysis.py
python 03-note-investissement-infrastructure/fund_analysis.py
python 04-dcf-immobilier-bureaux-paris/dcf_bureaux.py
python 05-financement-projet-solaire/project_finance.py
python 06-note-investissement-startup-impact/startup_analysis.py
```

Chaque script vérifie automatiquement ses résultats (contrôles de cohérence, comparaison avec les chiffres publiés) et enregistre ses tableaux et graphiques dans un dossier `outputs/`.
