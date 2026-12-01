# CASINO DEALER ACADEMY

*« La précision du calcul, la maîtrise du jeu. »*

Simulateur de formation au métier de croupier : calcul mental, exercices de la
fiche « Le jeu de cartes » (0 → 180 → 0), tables de multiplication et paiements
de la roulette, composition des jetons, table de blackjack où l'apprenti tient
la place du croupier, examen final et suivi de la progression.

Fonctionne hors connexion. Tout est dessiné par le programme (cartes, jetons,
tapis) et les sons sont synthétisés au premier lancement : aucun fichier à
télécharger en plus de PySide6.

## Jouer en ligne

**https://rtazboulm.github.io/casino-dealer-academy/**

La version web (dossier `web/`) reprend les mêmes modules dans le navigateur,
sans installation : calcul mental, cartes, tables et roulette, jetons, table de
blackjack, examen, parties classées, statistiques et réglages. Elle est pensée
pour un ordinateur ; sur téléphone elle s'ouvre mais reste moins confortable.

- La progression est enregistrée dans le navigateur (localStorage), sur
  l'appareil utilisé. Réglages → « Exporter ma progression » la sauvegarde dans
  un fichier .json, « Importer une sauvegarde » la recharge ailleurs.
- Elle est indépendante de la version Windows : les deux progressions ne se
  mélangent pas.
- Tester en local : `.venv\Scripts\python -m http.server 8765 -d web`, puis
  ouvrir http://localhost:8765 ; tests de la logique : `node --test "web/tests/*.test.js"`.
- Publication : chaque push sur `main` relance le workflow
  `.github/workflows/pages.yml` (tests puis mise en ligne).

## Installation (Windows)

Python 3.10 ou plus récent est nécessaire. Dans le dossier du projet :

```powershell
py -3.12 -m venv .venv
```

```powershell
.venv\Scripts\python -m pip install -r requirements.txt
```

## Lancement

Double-cliquez sur **`Lancer.bat`**, ou :

```powershell
.venv\Scripts\python main.py
```

## Les modules

| Module | Ce que l'on travaille |
|---|---|
| 1. Calcul mental | Séries de 10 calculs chronométrés, 4 niveaux (additions, euros, demi-euros et paiements 3:2 / 6:5, enchaînements). |
| 2. Simulateur blackjack | Table vue depuis la place du croupier, 1 à 5 joueurs. Vous distribuez (animation depuis le sabot), annoncez chaque main, servez les joueurs (cartes, doubles, séparations), ramassez les mains crevées, jouez la main du croupier (tirer / rester), puis réglez de droite à gauche : ramasser, payer avec le rack, égalité. Mode « Situations de paiement » : le coup est déjà joué, vous ne faites que le règlement. |
| 3. Distribution des jetons | Composition (« Composez 187,50 € ») par clic ou glisser-déposer, avec contrôle du nombre de jetons ; décomposition (valeur d'une pile). |
| 4. Tables de multiplication | x5, x8, x11, x17, x35 de x1 à x20, tableau de référence, mode roulette (plein 35:1, cheval 17:1, transversale 11:1, carré 8:1, sixain 5:1). |
| 5. Exercices avec les cartes | Fidèle à la fiche : 36 cartes de l'As au 9 ; exercice 1 (0 → 180), 2 (180 → 0), 3 (enchaînement). Contrôle à chaque carte ou contrôle surprise. Tableau des 25 essais (temps, OK / KO). |
| 6. Mode examen | 25 questions mélangées en 12 minutes, note sur 100, points forts et points à améliorer, verdict Insuffisant / En progression / Maîtrisé. |
| ★ Partie classée | 12 questions mélangées et chronométrées qui font gagner ou perdre des points de rang (voir « Parties classées »). |
| 7. Statistiques | Courbes d'exactitude et de durée, historique, résultats par module, tableaux des essais. |

## Raccourcis clavier

- **Entrée** : valider une réponse ou un paiement.
- **Espace** : action principale de la table (distribuer, donner une carte…) et carte suivante en mode surprise.
- **Échap** : retour au menu.
- Montants : la virgule et le point sont acceptés (`22,50` ou `22.5`).
- Annonce d'une main avec un As : `17` ou `7/17` ; un blackjack : `bj`.

## Règles du blackjack (Réglages)

Par défaut : règles européennes (pas de carte cachée, le croupier reçoit sa
seconde carte après le jeu des joueurs), 6 jeux, blackjack payé 3 contre 2, le
croupier reste sur tous les 17, égalité = mise rendue. Tout est modifiable :
paiement 3:2 / 6:5 / 1:1, règles américaines (carte cachée et vérification du
blackjack), tirage sur 17 souple, égalité perdue, nombre de jeux, doublement,
séparation, nombre de joueurs.

Quand un paiement de blackjack tombe sur un montant non payable (par exemple
6:5 sur 7 €), il est arrondi au jeton de 0,50 € inférieur, et la correction le
signale.

## Progression

Chaque essai rapporte de l'expérience selon l'exactitude, la rapidité, la
meilleure série de bonnes réponses et la régularité (jours d'entraînement
consécutifs). Grades : Débutant, Apprenti croupier (500 XP), Croupier junior
(1 500), Croupier confirmé (3 500), Croupier expert (7 000).

Les résultats sont enregistrés automatiquement dans `data/academy.db` (SQLite).
Pour repartir de zéro : Réglages → « Remettre le profil à zéro » (efface aussi le rang classé).

## Parties classées

Le rang classé mesure le niveau réel, à côté de l'XP qui récompense le travail.

- Rangs : Cuivre, Bronze, Argent, Or, Platine, Émeraude, Diamant (5 divisions
  de V à I, 100 points de rang chacune), puis Champion à partir de 3 500 PR.
- Une partie : 12 questions (calcul, cartes, tables, roulette, blackjack,
  jetons, plusieurs joueurs). Victoire à partir de 60 % de bonnes réponses.
- Victoire : +20 à +36 PR selon le score et la série de victoires.
  Défaite : −15 à −30 PR.
- Les 5 premières parties servent au placement (au plus Platine V).
- Après une montée de rang, 2 parties de protection : pas de descente sous ce rang.
- Plus le rang est haut, plus les questions sont dures et le temps court
  (5 min en Cuivre et Bronze, 4 min en Argent et Or, 3 min 30 au-delà).
- Quitter une partie en cours compte comme une défaite.

## Organisation du code

```
main.py              point d'entrée
config.py            couleurs, jetons, grades, règles par défaut
database.py          sauvegarde SQLite
modules/             logique métier sans interface (testée par pytest)
  cards.py  card_training.py  mental_math.py  multiplication.py
  chip_training.py  blackjack.py  exam.py  progression.py  questions.py
  ranked.py (rangs classés et points de rang)
ui/                  interface PySide6
  theme.py  graphics.py (cartes, jetons)  widgets.py  sound.py  context.py
  main_window.py  main_menu.py  training_screen.py  chip_screen.py
  blackjack_table.py  exam_screen.py  ranked_screen.py  rank_badge.py
  statistics_screen.py  settings_screen.py
tests/               tests automatiques (logique + parties pilotées dans l'interface)
tools/capture_ecrans.py   captures PNG des écrans (vérification visuelle)
```

## Tests

```powershell
.venv\Scripts\python -m pytest
```
