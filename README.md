# ARC Pipeline - Application Streamlit

## Description
Cette application Streamlit permet le traitement des documents ARC. 
Elle permet l'upload de fichiers PDF/Markdown, la configuration des paramètres fournisseurs, 
et l'extraction de données à travers le pipeline ARC.

## Structure du projet
```
ARC2/
├── api/                  # APIs externes (OpenAI, LLMWhisperer)
├── config/               # Fichiers de configuration
├── data/                 # Dossiers pour les données
│   ├── processed/        # Fichiers traités
│   ├── raw/              # Fichiers bruts
│   └── temp/             # Fichiers temporaires
├── db/                   # Connecteurs de base de données
├── logs/                 # Logs de l'application
├── pipes/                # Pipeline de traitement
├── prompts/              # Templates de prompts
├── services/             # Services métier
├── app.py                # Application Streamlit
├── start.sh              # Script de démarrage en arrière-plan
└── requirements.txt      # Dépendances
```

## Installation

1. Assurez-vous d'avoir Python 3.8+ installé
2. Installez les dépendances :
```bash
pip install -r requirements.txt
```

## Configuration

1. Créez un fichier `.env` à la racine du projet avec les variables suivantes :
```
SECRET_KEY=votre_clé_secrète
DB_SERVER=serveur_bdd
DATABASE=nom_bdd
DB_USERNAME=utilisateur_bdd
DB_PASSWORD=mot_de_passe_bdd
DATA_DIR=./data
```

2. Assurez-vous que le fichier de configuration des fournisseurs existe :
```
config/mapping_suppliers.json
```

## Démarrage de l'application

### Méthode 1: Démarrage direct

```bash
streamlit run app.py
```

L'application sera accessible à l'adresse http://localhost:8501

### Méthode 2: Démarrage en arrière-plan

Pour lancer l'application en arrière-plan (elle continuera à s'exécuter même si le terminal est fermé) :

```bash
chmod +x start.sh  # Rendre le script exécutable (première fois uniquement)
./start.sh
```

L'application sera accessible à l'adresse http://localhost:8502

Les logs seront disponibles dans le dossier `logs/app.log`

Pour arrêter l'application en arrière-plan, utilisez la commande `kill` avec le PID affiché lors du démarrage.

## Utilisation

1. Sélectionnez un fournisseur dans la liste déroulante
2. Modifiez les instructions si nécessaire
3. Chargez un document PDF ou Markdown
4. Visualisez le document et lancez l'extraction
5. Consultez les résultats et téléchargez-les en CSV

## API REST

L'application expose également une API REST :

- `GET /api/suppliers` : Liste des fournisseurs
- `GET /api/supplier/<supplier>` : Détails d'un fournisseur
- `POST /api/process` : Traitement d'un document
- `GET /api/download/<path:filename>` : Téléchargement d'un fichier de résultat
