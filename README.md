# Bus IDFM Widget — Home Assistant

Widget Home Assistant affichant les **horaires temps réel** des bus **186** et **323** près du 48 rue du Général Leclerc, Kremlin-Bicêtre.

Données fournies par l'API **PRIM** (Plateforme Régionale d'Information Multimodale) d'Île-de-France Mobilités via le protocole SIRI.

---

## Aperçu

```
┌─────────────────────────────────────────┐
│ 🚌 Bus Leclerc (Kremlin-Bicêtre)  Màj 14:32 │
├─────────────────────────────────────────┤
│  [186]  2 min   → Villejuif L. Aragon  14:34 ● │
│         9 min   → Villejuif L. Aragon  14:41 ● │
│        17 min   → Villejuif L. Aragon  14:49 ○ │
├─────────────────────────────────────────┤
│  [323]  À l'arrêt → Thiais Village         ● │
│          7 min   → Thiais Village      14:39 ● │
└─────────────────────────────────────────┘
```

Légende : `●` = temps réel · `○` = horaire théorique

---

## Structure du projet

```
bus-widget/
├── custom_components/bus_idfm/   ← Intégration Home Assistant (backend)
│   ├── __init__.py
│   ├── manifest.json
│   ├── const.py
│   └── sensor.py
├── www/
│   └── bus-idfm-card.js          ← Carte Lovelace (frontend)
├── examples/
│   ├── configuration.yaml        ← Exemple de config HA
│   └── lovelace.yaml             ← Exemple de dashboard
└── tools/
    └── find_stops.py             ← Script pour trouver les IDs d'arrêts
```

---

## Prérequis

1. **Clé API PRIM** — Inscription gratuite sur [prim.iledefrance-mobilites.fr](https://prim.iledefrance-mobilites.fr/)
2. Home Assistant ≥ 2023.1
3. Accès SSH ou aux fichiers de configuration HA

---

## Installation

### Étape 1 — Copier les fichiers

```bash
# Depuis la racine de votre config Home Assistant
cp -r bus-widget/custom_components/bus_idfm  config/custom_components/
cp bus-widget/www/bus-idfm-card.js           config/www/
```

### Étape 2 — Trouver les IDs d'arrêts

Les arrêts du **48 rue du Général Leclerc** sont identifiés par des codes IDFM.
Utilisez le script fourni pour les trouver :

```bash
# Recherche par coordonnées GPS (48 rue du Général Leclerc ≈ 48.8071, 2.3543)
python tools/find_stops.py \
  --api-key VOTRE_CLE_PRIM \
  --lat 48.8071 \
  --lon 2.3543 \
  --radius 200

# Ou par nom d'arrêt
python tools/find_stops.py \
  --api-key VOTRE_CLE_PRIM \
  --name "Kremlin-Bicêtre"
```

Le script affiche les `stop_id` et `line_ref` à copier dans votre configuration.

### Étape 3 — Configurer `configuration.yaml`

```yaml
sensor:
  - platform: bus_idfm
    api_key: "VOTRE_CLE_API_PRIM"
    stops:
      - name: "Bus 186 vers Villejuif"
        stop_id: "STIF:StopPoint:Q:XXXXXX:"   # ← depuis find_stops.py
        line_ref: "STIF:Line::C01742:"
        max_departures: 4

      - name: "Bus 186 vers Antony"
        stop_id: "STIF:StopPoint:Q:YYYYYY:"
        line_ref: "STIF:Line::C01742:"
        max_departures: 4

      - name: "Bus 323 direction A"
        stop_id: "STIF:StopPoint:Q:XXXXXX:"
        line_ref: "STIF:Line::C02218:"
        max_departures: 4

      - name: "Bus 323 direction B"
        stop_id: "STIF:StopPoint:Q:YYYYYY:"
        line_ref: "STIF:Line::C02218:"
        max_departures: 4

lovelace:
  resources:
    - url: /local/bus-idfm-card.js
      type: module
```

> **Note :** Un arrêt physique a souvent deux codes différents selon le sens de circulation.
> Utilisez `find_stops.py` pour obtenir les deux sens.

### Étape 4 — Redémarrer Home Assistant

```
Paramètres → Système → Redémarrer
```

### Étape 5 — Ajouter la carte Lovelace

Dans votre dashboard, ajoutez une carte manuelle (YAML) :

```yaml
type: custom:bus-idfm-card
title: Bus Leclerc (Kremlin-Bicêtre)
entities:
  - entity: sensor.bus_186_vers_villejuif
    line: "186"
    color: "#0057A8"
  - entity: sensor.bus_323_direction_a
    line: "323"
    color: "#00796B"
```

---

## Configuration de la carte

| Paramètre | Type | Description |
|-----------|------|-------------|
| `title` | string | Titre affiché en haut de la carte |
| `entities` | liste | Liste des entités à afficher |
| `entities[].entity` | string | ID de l'entité HA (ex: `sensor.bus_186_vers_villejuif`) |
| `entities[].line` | string | Numéro affiché sur le badge (ex: `"186"`) |
| `entities[].color` | string | Couleur du badge en hexadécimal (ex: `"#0057A8"`) |

## Configuration du capteur

| Paramètre | Requis | Description |
|-----------|--------|-------------|
| `api_key` | ✅ | Clé API PRIM |
| `stops[].stop_id` | ✅ | MonitoringRef SIRI de l'arrêt |
| `stops[].line_ref` | — | Filtrer par ligne (optionnel, affiche toutes les lignes si absent) |
| `stops[].name` | — | Nom de l'entité HA |
| `stops[].max_departures` | — | Nombre max de passages (défaut: 4, max: 10) |

---

## Attributs exposés par le capteur

```yaml
state: 2               # Minutes avant le prochain passage
departures:
  - line: "186"
    destination: "Villejuif Louis Aragon"
    minutes: 2
    time: "14:34"
    status: "onTime"
    realtime: true
  - line: "186"
    destination: "Villejuif Louis Aragon"
    minutes: 9
    time: "14:41"
    status: "onTime"
    realtime: true
stop_id: "STIF:StopPoint:Q:411397:"
line_ref: "STIF:Line::C01742:"
```

---

## Fréquence de mise à jour

Le capteur interroge l'API PRIM toutes les **60 secondes**. L'API PRIM est gratuite dans la limite de ses conditions d'usage.

---

## Dépannage

| Problème | Solution |
|----------|----------|
| Capteur indisponible | Vérifiez la clé API et les IDs d'arrêts |
| Aucun passage affiché | L'arrêt est peut-être hors service ou les IDs sont incorrects |
| Erreur 403 | Clé API invalide ou expirée |
| Carte JS non chargée | Vérifiez `lovelace.resources` et videz le cache du navigateur |
