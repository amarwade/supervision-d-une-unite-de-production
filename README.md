# Supervision d'une unité de production de jus

Application Python de supervision industrielle pour une unité simulée de production de jus. Elle communique avec un automate Modbus TCP, affiche le procédé dans une interface Pygame, permet les commandes opérateur, surveille les alarmes et conserve un historique CSV.

Projet réalisé dans le cadre du cours **Réseaux industriels et supervision — EILCO ING1**.

## Fonctionnalités

- Serveur Modbus TCP simulant une unité de production de jus
- Interface graphique opérateur temps réel avec Pygame
- Interface terminal de diagnostic
- Lecture des coils et des registres Modbus
- Visualisation des phases, pompes, tuyaux et niveau de cuve
- Commandes démarrage, arrêt d'urgence, reset et réglage des débits
- Détection de sept alarmes, dont une alarme temporelle
- Mode dégradé et reconnexion automatique ou manuelle
- Compteur de cycles et horodatage
- Export d'un historique horodaté au format CSV
- Couche Modbus, modèle d'état, alarmes et historique séparés

## Prérequis

- Python 3.12 recommandé
- Pygame
- pyModbusTCP

```powershell
python -m pip install pygame pyModbusTCP
```

## Démarrage

Laisser le terminal de lancement sur la racine du projet.

1. Dans le premier terminal, lancer l'automate simulé :

```powershell
python automate_jus_visuel.py
```

2. Dans le second terminal, lancer la supervision graphique :

```powershell
python supervision_graphique.py
```

La supervision utilise le serveur Modbus TCP sur `127.0.0.1:9502`.

Une interface terminal de diagnostic est également disponible :

```powershell
python supervision_terminal.py
```

## Commandes opérateur

### Interface graphique

| Action | Clavier | Bouton |
|---|---:|---|
| Démarrer le cycle | `M` | Démarrer |
| Arrêt d'urgence | `A` | Arrêt d'urgence |
| Reset de l'arrêt | `R` | Reset |
| Modifier D1 — jus orange | `1` | D1 |
| Modifier D2 — jus pomme | `2` | D2 |
| Modifier D3 — sortie | `3` | D3 |
| Reconnexion | `C` | Reconnecter |
| Quitter | `Q` ou `Échap` | Quitter |

Les débits acceptés sont des entiers compris entre `0` et `500`.

### Interface terminal

| Action | Touche |
|---|---|
| Démarrer | `m` |
| Arrêt d'urgence | `a` |
| Reset | `r` |
| Débit D1 | `1` |
| Débit D2 | `2` |
| Débit D3 | `3` |
| Quitter | `q` |

## Architecture

```text
.
|-- automate_jus_visuel.py       Simulateur graphique et serveur Modbus TCP
|-- supervision_graphique.py     Interface opérateur Pygame
|-- supervision_terminal.py      Interface de diagnostic en terminal
|-- src/
|   |-- constantes.py            Adresses, limites et constantes du procédé
|   |-- modbus_client.py         Connexion et accès Modbus TCP
|   |-- etat_procede.py          Construction de l'état et validation des débits
|   |-- alarmes.py               Alarmes instantanées et temporelles
|   `-- historique.py            Gestionnaire d'enregistrement CSV
|-- test/
|   |-- test_modbus.py
|   |-- test_etat.py
|   |-- test_alarmes.py
|   `-- test_historique.py
|-- historique_YYYY-MM-DD_HHhMM.csv
`-- README.md
```

## Adresses Modbus

### Coils

| Adresse | Nom | Rôle |
|---:|---|---|
| 201 | `FORC_MAR` | Démarrage |
| 202 | `FORC_ARR` | Arrêt d'urgence |
| 300 | `SUP_CYC_R` | Remplissage / mélange |
| 301 | `SUP_CYC_V` | Embouteillage |
| 302 | `SUP_CYC_M` | Système en marche |
| 303 | `SUP_CONV1` | Pompe P1 — jus orange |
| 304 | `SUP_CONV2` | Pompe P2 — jus pomme |
| 305 | `SUP_CONV3` | Pompe P3 — sortie |

### Registres

| Adresse | Nom | Plage | Rôle |
|---:|---|---:|---|
| 11 | `DEBIT_1` | 0–500 | Débit jus orange |
| 12 | `DEBIT_2` | 0–500 | Débit jus pomme |
| 13 | `DEBIT_3` | 0–500 | Débit de sortie |
| 30 | `SUP_NIV_C` | 0–10000 | Niveau de cuve |

Les adresses et limites sont centralisées dans [src/constantes.py](src/constantes.py).

## Alarmes

1. Perte de communication Modbus
2. Arrêt d'urgence actif
3. Deux phases actives simultanément
4. Niveau hors plage
5. Débit hors plage
6. Pompe incohérente avec la phase
7. Niveau bloqué pendant au moins cinq secondes

En cas de perte de communication, les commandes sont bloquées et l'interface affiche explicitement l'état dégradé. La reconnexion est tentée automatiquement ; elle peut aussi être déclenchée avec `C` ou le bouton **Reconnecter**.

## Historique CSV

La supervision graphique crée un nouveau fichier à chaque lancement :

```text
historique_YYYY-MM-DD_HHhMM.csv
```

Une ligne est ajoutée chaque seconde environ avec :

- l'heure
- la phase
- le niveau brut et en pourcentage
- les trois débits
- les états des pompes
- les alarmes actives

## Tests

Lancer l'automate dans un premier terminal, puis exécuter les scripts de test dans un second terminal.

```powershell
python test\test_modbus.py
python test\test_etat.py
python test\test_alarmes.py
python test\test_historique.py
```

Chaque script affiche ses résultats directement dans la console. Les tests utilisent le serveur local à `127.0.0.1:9502`.

## Dépannage

### Le port 9502 est déjà utilisé

Fermez l'autre simulateur ou l'application qui utilise le port 9502, puis relancez `automate_jus_visuel.py`.

### La supervision reste déconnectée

- Vérifiez que `automate_jus_visuel.py` est lancé avant ou pendant la supervision.
- Vérifiez que le pare-feu autorise les connexions locales.
- Réessayez avec `C` ou le bouton **Reconnecter**.

### Le module Pygame ou pyModbusTCP est introuvable

Réinstallez les dépendances :

```powershell
python -m pip install --upgrade pygame pyModbusTCP
```
