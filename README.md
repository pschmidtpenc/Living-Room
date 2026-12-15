# Piece-Of-Mind

Conveying Embodied Experiences

## Description

Ce dépôt contient la boucle de traitement utilisée pour relier des données
motion-capture à un retour haptique et à une séquence audiovisuelle.
`Sensorimotor_loop.py` fournit l'interface Tkinter, reçoit les données du
système Calc, calcule une moyenne glissante du mouvement, pilote le moteur
Arduino et déclenche éventuellement une vidéo ainsi qu'un message OSC.

## Fonctionnement général

1. Calc envoie les données par paquets UDP.
2. Le script les reçoit sur `127.0.0.1:7012`.
3. Les 30 dernières trames sont analysées dans une fenêtre glissante.
4. Les données gyroscope/accéléromètre sont ramenées dans le référentiel du
   capteur.
5. Une activité élevée peut arrêter le moteur ou déclencher la séquence vidéo.
6. Les informations peuvent être envoyées à Max/MSP par OSC sur
   `127.0.0.1:8000`.
7. Le moteur peut être piloté directement par liaison série avec Arduino.

## Prérequis

- Windows
- Python 3
- Une Arduino connectée en série
- Calc ou un producteur compatible diffusant les données attendues
- Max/MSP uniquement si la communication OSC est utilisée

Installer les dépendances Python :

```powershell
python -m pip install -r requirements.txt
```

Le programme charge aussi un fichier vidéo placé à un chemin Windows absolu.
La variable `video_path` dans `Trig()` doit être adaptée à l'ordinateur utilisé
avant l'exécution.

## Lancement

Branchez l'Arduino puis lancez :

```powershell
python Sensorimotor_loop.py
```

Le port série par défaut est `COM7` avec un débit de `9600 bauds`.
Modifiez le constructeur dans `ArduinoControl.py` si votre Arduino utilise
un autre port :

```python
ArduinoControl(port="COM8")
```

## Interface

- **Send** : active ou désactive la boucle de réception et d'analyse.
- **plot** : affiche l'historique des moyennes glissantes.
- **Intensity** / **Frequency** : valeurs haptique utilisées par les modes
  manuel ou sinusoïdal.
- **Méthode** : choisit le mode `PN`, `Manual`, `Frequency-Manual`,
  `Intensity-Manual`, `Sin` ou `Incremental`.
- **Sensor** : sélectionne le capteur parmi l'avant-bras droit/gauche ou le
  bras droit/gauche.
- **threshold** : seuil minimal de mouvement pour autoriser un déclenchement.
- **Trigger moteur** : démarre ou arrête le moteur. À la première connexion,
  le script attend deux secondes pour laisser l'Arduino redémarrer.

## Ports et communication

| Fonction | Adresse / port |
|---|---|
| Réception des données Calc | UDP `127.0.0.1:7012` |
| OSC vers Max/MSP | OSC `127.0.0.1:8000`, adresse `/trigger` |
| Arduino série | `COM7`, `9600` bauds |
| M5Stick UDP, paramètres historiques | `192.168.2.64:5555` et `192.168.2.63:5555` |

Les adresses réseau et ports sont centralisés près de la fin de
`Sensorimotor_loop.py`. Les commandes série envoyées à l'Arduino sont `M`
(moteur actif) et `S` (moteur arrêté).

## Règles de sécurité du moteur

Quand **Send** est actif :

- une moyenne supérieure à `5` arrête immédiatement le moteur, quel que soit
  l'orientation du capteur ;
- un démarrage automatique en attente est annulé ;
- les déclenchements automatiques sont espacés d'au moins deux secondes ;
- l'arrêt de sécurité reste prioritaire à ces déclenchements ;
- la fermeture de la fenêtre demande l'arrêt du moteur si un port est ouvert ;
- la lecture vidéo suspend une deuxième boucle de réception et continue
  seulement par l'appel interne du script.

Ces protections supposent que le firmware Arduino enregistre correctement les
octets `M` et `S`.

## Tests

Exécuter les tests unitaires disponibles :

```powershell
python -m unittest discover -s tests -p "test_*.py"
```

Les tests couvrent principalement la commande série Arduino et la logique de
démarrage, d'arrêt et de temporisation du moteur.
