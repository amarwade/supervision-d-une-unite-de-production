================================================================
README — Supervision graphique — Unité de production de jus
Réseaux industriels et supervision — EILCO ING1
================================================================

AUTEUR
------
Nom    :
Prénom :
Groupe :
Date   : 2025-2026


DESCRIPTION
-----------
Application de supervision industrielle développée en Python.
Elle se connecte à un automate simulé via Modbus TCP, lit
l'état du procédé, affiche une interface graphique opérateur,
envoie des commandes, gère des alarmes et enregistre un
historique CSV.


BIBLIOTHÈQUES NÉCESSAIRES
--------------------------
  pip install pyModbusTCP
  pip install pygame

Python recommandé : 3.12


ORDRE DE LANCEMENT
------------------
1. Lancer l'automate simulé (dans un premier terminal) :
     python automate_jus_visuel.py

2. Lancer la supervision graphique (dans un second terminal) :
     python supervision_graphique.py

3. (Optionnel) Lancer la version terminal de diagnostic :
     python supervision_terminal.py


COMMANDES DISPONIBLES
---------------------
  Interface graphique :
    M  ou bouton  -> Démarrer le cycle
    A  ou bouton  -> Arrêt d'urgence
    R  ou bouton  -> Reset arrêt d'urgence
    1  ou bouton  -> Modifier débit D1 (jus orange)
    2  ou bouton  -> Modifier débit D2 (jus pomme)
    3  ou bouton  -> Modifier débit D3 (sortie)
    C             -> Reconnecter manuellement
    Q  ou bouton  -> Quitter

  Version terminal :
    m -> Démarrer        a -> Arrêt urgence
    r -> Reset arrêt     1/2/3 -> Modifier débits
    q -> Quitter


STRUCTURE DU PROJET
-------------------
  |---supervision_graphique.py          Interface graphique principale
  |---supervision_terminal.py           Version diagnostic terminal
  |---automate_jus_visuel.py            Simulateur fourni (ne pas modifier)
  |---historique_YYYY-MM-DD_HHhMM.csv   Généré automatiquement
  |---src/
      |---__init__.py
      |---constantes.py            Adresses Modbus et paramètres
      |---modbus_client.py         Couche de communication Modbus TCP
      |---etat_procede.py          Modèle d'état + détermination phase
      |---alarmes.py               Gestion des alarmes
      |---historique.py            Enregistrement CSV
  |---test/                        Pour tester les foncionnalités
      |---test_alarmes
      |---test_etat
      |---test_historique
      |---test_modbus

FONCTIONNALITÉS RÉALISÉES
--------------------------
  [x] Connexion Modbus TCP (pyModbusTCP)
  [x] Couche de communication isolée et robuste
  [x] Lecture de tous les coils et registres
  [x] Modèle d'état structuré du procédé
  [x] Détermination automatique de la phase
  [x] Interface graphique pygame (schéma procédé complet)
  [x] Jauge de niveau avec code couleur (orange/jaune/rouge)
  [x] Affichage des pompes P1/P2/P3 (ON/OFF)
  [x] Tuyaux animés (bleus si actifs, gris si inactifs)
  [x] Variables Modbus affichées en temps réel
  [x] Commandes opérateur (démarrer, arrêt urgence, reset)
  [x] Modification des débits avec validation (0-500)
  [x] 7 alarmes (6 instantanées + 1 temporelle)
  [x] Alarme temporelle de niveau bloqué (5 secondes)
  [x] Gestion de la perte de communication (mode dégradé)
  [x] Reconnexion automatique + bouton reconnexion manuel
  [x] Historique CSV horodaté (1 ligne/seconde, non écrasé)
  [x] Horodatage en temps réel dans l'interface
  [x] Compteur de cycles automatique
  [x] Version terminal de diagnostic


FONCTIONNALITÉS NON RÉALISÉES
------------------------------
  [ ] Authentification opérateur
  [ ] Graphique historique du niveau en temps réel
  [ ] Journal d'événements dans l'interface
  [ ] Seuils d'alarme configurables depuis l'interface
  [ ] Export PDF du rapport


LIMITES CONNUES
---------------
  - La supervision ne persiste pas l'état entre deux sessions
  - La reconnexion automatique dépend de auto_open de pyModbusTCP
  - Le compteur de cycles se remet à 0 au redémarrage


FICHIERS DE TEST
----------------
  test_modbus.py       Teste la couche de communication
  test_etat.py         Teste le modèle d'état
  test_alarmes.py      Teste les 7 alarmes
  test_historique.py   Teste l'enregistrement CSV
================================================================
