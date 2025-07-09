import os
from flask_app import create_app

app = create_app()

if __name__ == '__main__':
    # Création des répertoires nécessaires s'ils n'existent pas déjà
    os.makedirs('data/temp', exist_ok=True)
    os.makedirs('data/raw', exist_ok=True)
    os.makedirs('data/processed', exist_ok=True)
    
    # Lancer l'application en mode développement
    app.run(debug=True, host='0.0.0.0', port=5003)
