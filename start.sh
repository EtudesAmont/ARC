#!/bin/bash

echo "🚀 Démarrage de l'application ARC en arrière-plan"
cd /opt/repo/ARC2
source .venv/bin/activate
# Créer un répertoire pour les logs s'il n'existe pas
mkdir -p logs

# Démarrer l'application avec nohup pour qu'elle persiste après la fermeture du terminal
nohup streamlit run app.py --server.port=8502 > logs/app.log 2>&1 &

# Récupérer et afficher le PID du processus
PID=$!
echo "✅ Application démarrée avec le PID: $PID"
echo "📝 Les logs sont disponibles dans logs/app.log"
echo "🌐 L'application est accessible à l'adresse http://localhost:8502"

# Pour arrêter l'application, utilisez : kill $PID
echo "🔴 Pour arrêter l'application, utilisez la commande : kill $PID"