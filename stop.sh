#!/bin/bash

# Script d'arrêt de l'application ARC
# - Tente un arrêt gracieux (SIGTERM)
# - Escalade en SIGKILL si nécessaire

set -euo pipefail

APP_DIR="/opt/repo/ARC2"
PORT="8502"
CMD_PATTERN="streamlit run app.py --server.port=${PORT}"

cd "$APP_DIR"

# Activer l'environnement virtuel si présent (facultatif pour l'arrêt, mais inoffensif)
if [ -f ".venv/bin/activate" ]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi

# Recherche des PID par port puis par motif de commande
mapfile -t PIDS < <(lsof -tiTCP:"${PORT}" -sTCP:LISTEN 2>/dev/null || true)
if [ ${#PIDS[@]} -eq 0 ]; then
  mapfile -t PIDS < <(pgrep -f "${CMD_PATTERN}" 2>/dev/null || true)
fi

if [ ${#PIDS[@]} -eq 0 ]; then
  echo "ℹ️  Aucune instance de l'application n'est en cours d'exécution (port ${PORT})."
  exit 0
fi

# Afficher les PID trouvés
echo "🔎 Processus à arrêter: ${PIDS[*]}"

# Tentative d'arrêt gracieux
kill -TERM "${PIDS[@]}" 2>/dev/null || true

# Attendre jusqu'à 10s que ça s'arrête
for i in {1..10}; do
  sleep 1
  still_running=()
  for pid in "${PIDS[@]}"; do
    if ps -p "$pid" > /dev/null 2>&1; then
      still_running+=("$pid")
    fi
  done
  if [ ${#still_running[@]} -eq 0 ]; then
    echo "✅ Application arrêtée proprement."
    exit 0
  fi
  PIDS=("${still_running[@]}")
  echo "⏳ Attente de l'arrêt... (${i}s)"
done

# Escalade si toujours actif
echo "⚠️  Forçage de l'arrêt (SIGKILL) pour: ${PIDS[*]}"
kill -KILL "${PIDS[@]}" 2>/dev/null || true

# Vérification finale
for pid in "${PIDS[@]}"; do
  if ps -p "$pid" > /dev/null 2>&1; then
    echo "❌ Impossible d'arrêter le PID $pid. Vérifiez manuellement."
    exit 1
  fi
done

echo "🛑 Application arrêtée."
