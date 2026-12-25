# 📦 Smart Delivery Management System (SDMS) — SmartLogi

Application web et API REST modulaire conçue pour moderniser, centraliser et automatiser la gestion des opérations logistiques et le suivi des colis de **SmartLogi** à travers le Maroc. Le système remplace les registres papier et fichiers Excel par une plateforme robuste dotée d'une traçabilité complète et d'un chatbot de support client propulsé par un LLM.

---

## 📋 Table des matières

1. [Contexte et Objectifs](#-contexte-et-objectifs)
2. [Rôles et Fonctionnalités](#-rôles-et-fonctionnalités)
3. [Architecture et Stack Technique](#-architecture-et-stack-technique)
4. [Modèle de Données et Règles Métier](#-modèle-de-données-et-règles-métier)
5. [Structure du Projet](#-structure-du-projet)
6. [Installation et Configuration](#-installation-et-configuration)
7. [Documentation de l'API](#-documentation-de-lapi)

---

## 🎯 Contexte et Objectifs

**SmartLogi** souhaite éliminer les erreurs de saisie, les pertes d'informations et le manque de visibilité liés à ses outils manuels actuels. **SDMS** répond à ce besoin en offrant :

* **Centralisation des données :** Gestion unifiée des clients expéditeurs, destinataires, colis, livreurs et zones géographiques.
* **Suivi du cycle de vie :** Pilotage complet des colis (*création, collecte, stockage, transit, livraison*) avec conservation de l'historique.
* **Affectation intelligente :** Attribution des livraisons aux livreurs selon leur zone de couverture.
* **Recherche avancée :** Filtrage multicritère, tri, recherche par mot-clé et pagination sur les entités principales.
* **Support client intelligent :** Intégration d'un chatbot connecté à un modèle LLM distant via API REST (`httpx`).

---

## 👥 Rôles et Fonctionnalités

| Rôle | Fonctionnalités principales |
| :--- | :--- |
| **Gestionnaire logistique** | • Superviser l'ensemble des opérations et consulter l'historique complet.<br>• Gérer les clients, les colis, les livreurs et les zones (CRUD).<br>• Affecter les colis aux livreurs par zone.<br>• Rechercher, filtrer (statut, zone, ville, priorité), trier et paginer les listes. |
| **Livreur** | • Consulter la liste de ses colis assignés avec leurs priorités et zones.<br>• Mettre à jour le statut des livraisons et joindre une preuve de livraison. |
| **Client expéditeur** | • Créer des demandes de livraison.<br>• Consulter ses colis en cours ou livrés et suivre leur évolution.<br>• Interroger le chatbot sur les services et démarches d'expédition. |
| **Destinataire** | • Suivre l'état d'avancement et l'historique d'un colis via son numéro de suivi.<br>• Obtenir des informations sur la réception via le chatbot. |

---

## 🛠️ Architecture et Stack Technique

Le backend suit une architecture modulaire stricte respectant les bonnes pratiques de développement Python :

* **Framework Web :** FastAPI (API REST haute performance)
* **Validation & Configuration :** Pydantic v2 & `pydantic-settings` (`.env`)
* **Base de données & ORM :** PostgreSQL & SQLAlchemy 2.0
* **Migrations :** Alembic
* **Architecture modulaire :** Chaque domaine possède ses propres `router.py`, `schemas.py`, `mapper.py`, `repository.py` et, lorsque nécessaire, `services.py`
* **Mapping Explicite :** Fonctions dédiées dans un fichier `mapper.py` par module (séparation stricte entre modèles SQLAlchemy et schémas Pydantic)
* **Injection de dépendances :** Utilisation native de `Depends()` (sessions DB, services, règles métier)
* **Client HTTP Asynchrone :** `httpx` pour la communication avec l'API REST du modèle LLM
* **Observabilité & Docs :** Module standard `logging` et documentation interactive OpenAPI / Swagger (`/docs`)
* **Gestion de projet :** Git / GitHub & Jira

---

## Installation et démarrage

Python 3.10+ est requis. Pour démarrer localement, SQLite est utilisé par
défaut. Pour PostgreSQL, copiez `.env.example` vers `.env` et renseignez
`DATABASE_URL`.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m alembic upgrade head
python -m uvicorn app.main:app --reload
```

L'API est disponible sur `http://localhost:8000`, Swagger sur `/docs`, et le
contrôle de disponibilité sur `/health`. Sans fichier `.env`, la base locale
est `sqlite:///./sdms.db`. Après un changement de modèle, créez une migration
avec `python -m alembic revision --autogenerate -m "description"`, puis
appliquez-la avec `python -m alembic upgrade head`.

### Routes actuellement disponibles

| Méthode | Route | Description |
|---|---|---|
| `POST`, `GET`, `PUT`, `DELETE` | `/zones` | Gérer les zones |
| `POST`, `GET`, `PUT`, `DELETE` | `/senders`, `/recipients`, `/couriers` | Gérer les acteurs |
| `POST`, `GET`, `PUT`, `DELETE` | `/parcels` | Gérer et rechercher les colis (filtres, tri, pagination) |
| `GET` | `/senders/{id}/parcels` | Consulter les colis d'un expéditeur |
| `GET` | `/couriers/{id}/parcels` | Consulter les colis affectés à un livreur |
| `GET` | `/parcels/{id}` | Consulter un colis |
| `POST` | `/parcels/{id}/assign` | Affecter un livreur de la même zone |
| `POST` | `/parcels/{id}/proof` | Téléverser une preuve JPEG, PNG ou PDF (5 Mo maximum) |
| `GET` | `/delivery-proofs/{filename}` | Télécharger une preuve de livraison |
| `PATCH` | `/parcels/{id}/status` | Changer le statut ; preuve obligatoire pour livraison |
| `GET` | `/tracking/{tracking_number}` | Consulter le suivi et l'historique |
| `GET` | `/parcels/{id}/history` | Consulter l'historique d'un colis |
| `POST` | `/chatbot` | Transmettre une question au LLM configuré |

Les statuts suivent l'ordre `created` → `collected` → `stored` →
`in_transit` → `delivered`. Les sauts et retours en arrière sont refusés ; une
preuve de livraison est obligatoire pour le dernier changement.
La preuve doit être téléversée lorsque le colis est en transit ; son type est
vérifié à partir de sa signature et sa taille est limitée par
`MAX_PROOF_SIZE_BYTES`. Les fichiers sont stockés sous `UPLOAD_DIR` (par défaut
`uploads/`, à conserver sur un volume persistant en déploiement).

Le chatbot attend une API LLM REST qui accepte `{"message": "..."}` (et
`"model"` si configuré) et retourne `{"answer": "..."}`. Configurez son URL et,
si nécessaire, son jeton via `LLM_API_URL`, `LLM_API_KEY` et `LLM_MODEL`.
Lancer les tests avec `python -m pytest`.

### Démarrage avec Docker

Docker Compose démarre l'API FastAPI, PostgreSQL et un volume persistant pour les
preuves de livraison :

```powershell
docker compose up --build
```

L'API est disponible sur `http://localhost:8000` et les migrations Alembic sont
appliquées automatiquement au démarrage. Pour modifier les secrets ou la
configuration du chatbot, définissez `JWT_SECRET_KEY`, `LLM_API_URL`,
`LLM_API_KEY` ou `LLM_MODEL` dans votre environnement avant de lancer Compose.

Arrêtez les services avec `docker compose down`. Ajoutez `-v` à cette commande
pour supprimer aussi les données PostgreSQL et les preuves stockées.

## 🗄️ Modèle de Données et Règles Métier

### Entités principales

* **`ClientExpediteur`** : `id`, `nom`, `prenom`, `email`, `telephone`, `adresse`
* **`Destinataire`** : `id`, `nom`, `prenom`, `email`, `telephone`, `adresse`
* **`Zone`** : `id`, `nom`, `code_postal`
* **`Livreur`** : `id`, `nom`, `prenom`, `telephone`, `vehicule`, `id_zone`
* **`Colis`** : `id`, `numero_suivi`, `description`, `poids`, `statut`, `priorite`, `ville_destination`, `id_livreur`, `id_client_expediteur`, `id_destinataire`, `id_zone`, `chemin_preuve_livraison` *(nullable)*, `date_creation`
* **`HistoriqueLivraison`** : `id`, `id_colis`, `statut`, `date_changement`, `commentaire`

### Règles métier appliquées

1. **Traçabilité automatique :** Toute création de colis ou modification de son statut génère automatiquement une entrée datée dans `HistoriqueLivraison`.
2. **Preuve de livraison obligatoire :** Un colis ne peut passer au statut *Livré* sans qu'un `chemin_preuve_livraison` valide ne soit renseigné.
3. **Cohérence géographique :** Un colis ne peut être affecté qu'à un livreur rattaché à la même `Zone` que le colis.

---

## 📁 Structure du Projet

```text
sdms-smartlogi/
├── alembic/                  # Scripts de migration de base de données
├── app/
│   ├── core/                 # Configuration (.env), base de données, logging
│   ├── modules/              # Architecture modulaire par domaine métier
│   │   ├── parcels/          # router, schemas, mapper, repository, services
│   │   ├── people/           # router, schemas, mapper, repository
│   │   ├── zones/            # router, schemas, mapper, repository
│   │   └── chatbot/          # router, schemas, mapper, repository
│   └── main.py               # Point d'entrée FastAPI et enregistrement des routeurs
├── .env.example              # Modèle des variables d'environnement
├── alembic.ini               # Configuration Alembic
├── requirements.txt          # Dépendances Python
└── README.md