# Supervision d'une unité de production de jus

[![Tests](https://github.com/amarwade/supervision-d-une-unite-de-production/actions/workflows/tests.yml/badge.svg)](https://github.com/amarwade/supervision-d-une-unite-de-production/actions/workflows/tests.yml)

Application Python de supervision industrielle pour une unité simulée de production de jus. Elle communique avec un automate en Modbus TCP, affiche le procédé dans une interface Pygame, transmet les commandes de l'opérateur, gère les alarmes et conserve un historique CSV.

Projet réalisé dans le cadre du cours **Réseaux industriels et supervision — EILCO ING1**. L'automate simulé (`automate_jus_visuel.py`) est fourni par le sujet et n'est pas modifié.

## Aperçu

![Phase de remplissage, cuve à 52 %](docs/captures/remplissage.webp)
<p align="center"><sub>Phase de remplissage, cuve à 52 %</sub></p>

<table>
<tr>
<td width="33%" valign="top"><a href="docs/captures/arret-urgence.webp"><img src="docs/captures/arret-urgence.webp" alt="Arrêt d'urgence : alarme à acquitter et journal des événements" width="100%"></a><br><sub>Arrêt d'urgence : alarme à acquitter et journal des événements</sub></td>
<td width="33%" valign="top"><a href="docs/captures/embouteillage.webp"><img src="docs/captures/embouteillage.webp" alt="Phase d'embouteillage" width="100%"></a><br><sub>Phase d'embouteillage</sub></td>
<td width="33%" valign="top"><a href="docs/captures/automate.webp"><img src="docs/captures/automate.webp" alt="Automate simulé côté serveur Modbus" width="100%"></a><br><sub>Automate simulé côté serveur Modbus</sub></td>
</tr>
</table>

## Fonctionnalités

- Interface opérateur temps réel : phases, pompes, tuyaux, niveau de cuve et variables Modbus
- Commandes démarrage, arrêt d'urgence, reset et réglage des débits, avec un retour affiché pour chaque commande (envoyée ou non transmise)
- Sept alarmes, dont une alarme temporelle (niveau bloqué)
- Alarmes horodatées, acquittement par l'opérateur et journal des événements
- Mode dégradé en cas de perte de communication, reconnexion automatique ou manuelle
- Compteur de cycles et historique CSV horodaté
- Interface terminal de diagnostic
- Couches séparées : Modbus, modèle d'état, alarmes, historique
- 59 tests automatisés (pytest), exécutés par GitHub Actions à chaque push

## Prérequis

- Python 3.12 recommandé

```powershell
python -m pip install -r requirements.txt
```

## Démarrage

Laisser le terminal sur la racine du projet.

1. Dans un premier terminal, lancer l'automate simulé :

```powershell
python automate_jus_visuel.py
```

2. Dans un second terminal, lancer la supervision graphique :

```powershell
python supervision_graphique.py
```

La supervision utilise le serveur Modbus TCP `127.0.0.1:9502` (voir `src/constantes.py`).

Une interface terminal de diagnostic est également disponible :

```powershell
python supervision_terminal.py
```

## Commandes opérateur

### Interface graphique

| Action | Clavier | Bouton |
|---|---:|---|
| Démarrer le cycle | `M` | Démarrer |
| Arrêt d'urgence | `A` | Arrêt URG. |
| Reset de l'arrêt | `R` | Reset |
| Acquitter les alarmes | `K` | Acquitter les alarmes |
| Modifier D1 — jus orange | `1` | D1 |
| Modifier D2 — jus pomme | `2` | D2 |
| Modifier D3 — sortie | `3` | D3 |
| Reconnexion | `C` | Reconnecter |
| Quitter | `Q` ou `Échap` | Quitter |

- Les débits acceptés sont des entiers compris entre `0` et `500`.
- L'arrêt d'urgence (`A`) reste disponible pendant la saisie d'un débit.
- Le résultat de chaque commande s'affiche sous les boutons pendant quelques secondes. Si l'automate ne répond pas, l'opérateur le voit tout de suite.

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
|-- automate_jus_visuel.py       Automate simulé et serveur Modbus TCP (fourni)
|-- supervision_graphique.py     Interface opérateur Pygame
|-- supervision_terminal.py      Interface de diagnostic en terminal
|-- src/
|   |-- constantes.py            Adresses, limites et constantes du procédé
|   |-- modbus_client.py         Connexion et accès Modbus TCP
|   |-- etat_procede.py          Construction de l'état et validation des débits
|   |-- alarmes.py               Détection des alarmes, acquittement et journal
|   `-- historique.py            Enregistrement CSV
|-- test/                        Tests pytest (serveur Modbus démarré automatiquement)
`-- historique/                  Historiques CSV générés (non versionnés)
```

### Accès Modbus depuis deux threads

La supervision lit l'automate dans un thread, pendant que l'interface envoie les commandes depuis la boucle principale. Le client pyModbusTCP ne protège pas son socket : deux requêtes simultanées mélangent leurs trames. Tous les échanges passent donc par un verrou unique dans `modbus_client.py`. Un test de régression lance lectures et écritures en parallèle et vérifie qu'aucune n'échoue.

### Lecture groupée

Chaque cycle de lecture envoie trois requêtes : les deux bits de commande (201–202), les six bits d'état (300–305) et les registres (11–30). Les valeurs d'une même plage sont donc lues au même instant. Si une plage est illisible, l'état passe en « communication perdue » : il n'est jamais complété par des valeurs par défaut, qui pourraient masquer un arrêt d'urgence.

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

Chaque alarme est horodatée à son apparition. Une alarme non acquittée est affichée en rouge et clignote. L'opérateur l'acquitte avec `K` ou le bouton **Acquitter les alarmes**. Une alarme brève qui disparaît avant d'avoir été acquittée reste affichée jusqu'à son acquittement, pour qu'un défaut passager ne passe pas inaperçu.

Le journal, sous la liste des alarmes, note chaque événement avec son heure : début, acquittement, fin.

En cas de perte de communication, les commandes sont bloquées et l'interface affiche l'état dégradé. La reconnexion est tentée automatiquement ; elle peut aussi être déclenchée avec `C` ou le bouton **Reconnecter**.

## Historique CSV

La supervision graphique crée un nouveau fichier à chaque lancement :

```text
historique/historique_AAAA-MM-JJ_HHhMM-SS.csv
```

Une ligne est ajoutée chaque seconde environ avec l'heure, la phase, le niveau brut et en pourcentage, les trois débits, l'état des pompes et les alarmes actives.

## Tests

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```

Il n'est pas nécessaire de lancer l'automate : les tests démarrent eux-mêmes un serveur Modbus TCP local sur un port libre. Ils couvrent :

- la couche Modbus : lecture et écriture, lecture groupée, serveur injoignable, reconnexion et accès simultanés depuis deux threads ;
- le modèle d'état : les sept règles de phase, la validation des débits et un cycle complet piloté avec l'automate du sujet (démarrage, remplissage, embouteillage, arrêt d'urgence, reset) ;
- les alarmes : les sept détections, l'alarme temporelle avec une horloge simulée, l'acquittement et le journal ;
- l'historique : contenu des lignes, cadence d'écriture et erreurs d'écriture.

## Limites connues

- Le compteur de cycles et le journal des alarmes repartent de zéro à chaque lancement.
- Les seuils d'alarme se règlent dans `src/constantes.py`, pas depuis l'interface.

## Dépannage

### Le port 9502 est déjà utilisé

Fermez l'autre simulateur ou l'application qui utilise le port 9502, puis relancez `automate_jus_visuel.py`.

### La supervision reste déconnectée

- Vérifiez que `automate_jus_visuel.py` est lancé avant ou pendant la supervision.
- Vérifiez que le pare-feu autorise les connexions locales.
- Réessayez avec `C` ou le bouton **Reconnecter**.

### Le module Pygame ou pyModbusTCP est introuvable

```powershell
python -m pip install --upgrade -r requirements.txt
```
