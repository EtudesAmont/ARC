import pymssql
import pandas as pd
import logging
from typing import Union

class SQLServerConnector:
    def __init__(self, server: str, database: str, username: str, password: str):
        """
        Initialise la connexion au serveur SQL Server
        
        Args:
            server (str): Nom du serveur ou adresse IP
            database (str): Nom de la base de données
            username (str): Nom d'utilisateur pour l'authentification
            password (str): Mot de passe pour l'authentification
        """
        self.server = server
        self.database = database
        self.username = username
        self.password = password
        self.connection = None
        
    def connect(self) -> bool:
        """
        Établit une connexion à la base de données
        
        Returns:
            bool: True si la connexion est établie avec succès, False sinon
        """
        try:
            self.connection = pymssql.connect(
                server=self.server,
                database=self.database,
                user=self.username,
                password=self.password,
                as_dict=True,
                login_timeout=30
            )
            logging.info(f"Connexion établie à {self.database} sur {self.server}")
            return True
        except Exception as e:
            logging.error(f"Erreur de connexion: {e}")
            return False
    
    def close(self) -> None:
        """
        Ferme la connexion à la base de données
        """
        if self.connection:
            try:
                self.connection.close()
                logging.info("Connexion fermée")
            except Exception as e:
                logging.error(f"Erreur lors de la fermeture: {e}")
            finally:
                self.connection = None
    
    def execute_query(self, query: str, params: tuple = None) -> Union[pd.DataFrame, int]:
        """
        Exécute une requête SQL et retourne les résultats
        
        Args:
            query (str): Requête SQL à exécuter
            params (tuple, optional): Paramètres pour la requête préparée
            
        Returns:
            Union[pd.DataFrame, int]: DataFrame pour les SELECT, nombre de lignes affectées pour les autres
        """
        if not self.connection:
            if not self.connect():
                return None
        
        try:
            cursor = self.connection.cursor()
            
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            
            # Vérifie si c'est une requête SELECT
            if query.strip().upper().startswith("SELECT"):
                results = cursor.fetchall()
                df = pd.DataFrame(results)
                cursor.close()
                return df
            else:
                # Pour INSERT, UPDATE, DELETE
                affected_rows = cursor.rowcount
                self.connection.commit()
                cursor.close()
                return affected_rows
                
        except Exception as e:
            logging.error(f"Erreur lors de l'exécution de la requête: {e}")
            if self.connection:
                self.connection.rollback()
            return None
    
    def __enter__(self):
        """Permet l'utilisation du gestionnaire de contexte 'with'"""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Ferme la connexion à la sortie du bloc 'with'"""
        self.close()


# Exemple d'utilisation
if __name__ == "__main__":
    from dotenv import load_dotenv
    import os
    load_dotenv()


    logging.basicConfig(level=logging.INFO)
    
    # Paramètres de connexion
    server = os.getenv("DB_SERVER")
    database = os.getenv("DATABASE")
    username = os.getenv("DB_USERNAME")
    password = os.getenv("DB_PASSWORD")
    
    # Utilisation directe
    db = SQLServerConnector(server, database, username, password)
    query = open("db/get_num_art_plan.sql", "r").read()
    param = ("20258",)
    if db.connect():
        df = db.execute_query(query, param)
        print(df)
        db.close()
