import streamlit as st
import pandas as pd
import json
import os
import sys
from pathlib import Path
import tempfile
import shutil
import base64

# Ajouter le répertoire racine au path Python
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

# Maintenant on peut importer depuis les modules de ARC2
from pipes.arc_pipeline_sans_prefect import run_arc_pipeline, clean_document

# Fonction pour afficher un PDF avec Streamlit
def display_pdf(file_path):
    # Ouvrir le fichier PDF en mode binaire
    try:
        with open(file_path, "rb") as f:
            base64_pdf = base64.b64encode(f.read()).decode('utf-8')
        
        # Afficher le PDF en utilisant un objet <iframe> avec une largeur augmentée
        pdf_display = f'''
            <div style="width: 100%;"> 
                <iframe
                    src="data:application/pdf;base64,{base64_pdf}"
                    width="100%"
                    height="700px"
                    type="application/pdf"
                    style="min-width: 100%;"
                >
                </iframe>
            </div>
        '''
        st.markdown(pdf_display, unsafe_allow_html=True)
        st.caption(f"Fichier affiché: {os.path.basename(file_path)}")
        return True
    except Exception as e:
        st.error(f"Erreur lors de l'affichage du PDF: {e}")
        return False

# Configuration de la page
st.set_page_config(
    page_title="ARC Pipeline - Extraction de données",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Titre de l'application
st.title("ARC Pipeline - Extraction de données")

# Chargement des fournisseurs depuis le fichier de configuration
try:
    with open("config/mapping_suppliers.json", "r") as f:
        suppliers_config = json.load(f)
except FileNotFoundError:
    st.error("Le fichier de configuration 'config/mapping_suppliers.json' n'a pas été trouvé.")
    suppliers_config = {}

# Sidebar pour la configuration
with st.sidebar:
    st.header("Configuration")
    
    # Ajout d'un bouton pour afficher le formulaire d'ajout de fournisseur
    if st.button("Ajouter fournisseur"):
        st.session_state["show_supplier_form"] = True
    
    # Formulaire d'ajout de fournisseur
    if st.session_state.get("show_supplier_form", False):
        with st.form("add_supplier_form"):
            st.subheader("Ajouter un nouveau fournisseur")
            new_supplier_name = st.text_input("Nom du fournisseur")
            new_instruction_order_number = st.text_area("Instruction pour l'extraction du numéro de commande")
            new_instruction_delivery_date = st.text_area("Instruction pour l'extraction de la date de livraison")
            new_type_number = st.selectbox("Type de numéro à utiliser", ["plan", "article"])
            
            submitted = st.form_submit_button("Enregistrer")
            
            if submitted and new_supplier_name:
                try:
                    # Ajouter le nouveau fournisseur au dictionnaire
                    suppliers_config[new_supplier_name] = {
                        "instruction_order_number": new_instruction_order_number,
                        "instruction_delivery_date": new_instruction_delivery_date,
                        "type_number": new_type_number
                    }
                    
                    # Enregistrer le dictionnaire mis à jour dans le fichier JSON
                    with open("config/mapping_suppliers.json", "w") as f:
                        json.dump(suppliers_config, f, indent=4)
                    
                    st.success(f"Fournisseur '{new_supplier_name}' ajouté avec succès!")
                    st.session_state["show_supplier_form"] = False
                    # Force rerun pour actualiser la liste des fournisseurs
                    st.rerun()
                except Exception as e:
                    st.error(f"Erreur lors de l'enregistrement du fournisseur: {str(e)}")
            
            # Bouton pour annuler
            if st.form_submit_button("Annuler"):
                st.session_state["show_supplier_form"] = False
                st.rerun()
    
    # Sélection du fournisseur
    supplier = st.selectbox("Fournisseur", list(suppliers_config.keys()))
    
    # Affichage des paramètres du fournisseur sélectionné
    if supplier:
        # st.subheader("Paramètres du fournisseur")
        # st.json(suppliers_config[supplier])
        
        # Possibilité de modifier les instructions
        st.subheader("Modifier les instructions (optionnel)")
        instruction_order_number = st.text_area(
            "Instruction pour l'extraction du numéro de commande",
            suppliers_config[supplier]["instruction_order_number"]
        )
        instruction_delivery_date = st.text_area(
            "Instruction pour l'extraction de la date de livraison",
            suppliers_config[supplier]["instruction_delivery_date"]
        )
        type_number = st.selectbox(
            "Type de numéro à utiliser",
            ["plan", "article"],
            index=0 if suppliers_config[supplier]["type_number"] == "plan" else 1
        )
        
        # Bouton pour mettre à jour les modifications
        if st.button("Mettre à jour"):
            try:
                # Mettre à jour le fournisseur dans le dictionnaire
                suppliers_config[supplier] = {
                    "instruction_order_number": instruction_order_number,
                    "instruction_delivery_date": instruction_delivery_date,
                    "type_number": type_number
                }
                
                # Enregistrer le dictionnaire mis à jour dans le fichier JSON
                with open("config/mapping_suppliers.json", "w") as f:
                    json.dump(suppliers_config, f, indent=4)
                
                st.success(f"Fournisseur '{supplier}' mis à jour avec succès!")
            except Exception as e:
                st.error(f"Erreur lors de la mise à jour du fournisseur: {str(e)}")

# Zone principale
# Upload du document
uploaded_file = st.file_uploader("Charger un document (PDF ou Markdown)", type=["pdf", "md"])

if uploaded_file:
    # Affichage des informations du fichier
    st.write(f"Fichier chargé: {uploaded_file.name}")
    
    # Créer un dossier temporaire pour enregistrer le fichier
    temp_dir = Path("data/temp")
    temp_dir.mkdir(exist_ok=True, parents=True)
    
    # Chemin pour sauvegarder le fichier
    file_path = temp_dir / uploaded_file.name
    
    # Sauvegarder le fichier uploadé
    with open(file_path, "wb") as f:
        f.write(uploaded_file.getbuffer())
    
    # Diviser l'affichage en deux colonnes avec plus d'espace pour le PDF
    left_col, right_col = st.columns([1, 1])
    
    # Colonne de gauche : affichage du document source dès l'upload
    with left_col:
        st.subheader("Document source")
        
        # Afficher le document source dès l'upload
        if file_path.suffix.lower() == '.pdf':
            display_pdf(file_path)
        elif file_path.suffix.lower() == '.md':
            with open(file_path, "r") as f:
                st.markdown(f.read())
    
    # Option pour sauter la conversion PDF vers Markdown
    skip_conversion = st.checkbox("Sauter la conversion PDF vers Markdown", value=False)
    
    # Bouton pour lancer l'extraction
    if st.button("Lancer l'extraction"):
        # Afficher une barre de progression
        progress_bar = st.progress(0)
        status_text = st.empty()
        
        # Mise à jour de la configuration si modifiée
        temp_config = suppliers_config.copy()
        temp_config[supplier] = {
            "instruction_order_number": instruction_order_number,
            "instruction_delivery_date": instruction_delivery_date,
            "type_number": type_number
        }
        
        with open("config/mapping_suppliers_temp.json", "w") as f:
            json.dump(temp_config, f, indent=4)
        
        try:
            # Indication de traitement en cours
            status_text.text("Traitement en cours...")
            progress_bar.progress(25)
            
            # Utiliser les colonnes déjà créées pour les résultats
            # La colonne de gauche contient déjà le PDF qui s'affiche automatiquement
            
            # Colonne de droite : traitement et résultats
            with right_col:
                # Traitement du fichier selon son type
                processed_file_path = None
                if file_path.suffix.lower() == '.pdf':
                    status_text.text("Conversion du PDF en Markdown...")
                    # La pipeline gère la conversion
                    # Récupérer le chemin du fichier après renommage
                    directory = os.path.dirname(file_path)
                    # Calculer le nouveau nom de fichier après ajout du préfixe fournisseur
                    new_filename = f"{supplier}_{file_path.name}"
                    processed_file_path = os.path.join(directory, new_filename)
                    result_df = run_arc_pipeline(str(file_path), supplier, skip_conversion=skip_conversion)
                else:
                    # Fichier déjà en markdown
                    cleaned_path = clean_document(str(file_path))
                    status_text.text("Extraction des données...")
                    # Exécuter la pipeline en commençant après la conversion
                    processed_file_path = file_path
                    # Garder une référence au fichier original aussi
                    original_file_path = file_path
                    # Pour les fichiers MD, on force skip_conversion=True car ce sont déjà des fichiers Markdown
                    result_df = run_arc_pipeline(str(file_path), supplier, skip_conversion=True)
                    
                progress_bar.progress(100)
                status_text.text("Extraction terminée avec succès!")
            
            # Note: Suppression du bouton "Afficher la version transformée du document" comme demandé
            
            # Afficher les résultats dans la colonne de droite
            with right_col:
                st.subheader("Résultats de l'extraction")
                
                # Afficher le DataFrame résultant
                if result_df is not None and not result_df.empty:
                    st.dataframe(result_df, use_container_width=True)
                    
                    # Trouver le fichier CSV le plus récent dans data/processed
                    csv_files = []
                    if os.path.exists("data/processed"):
                        for file in os.listdir("data/processed"):
                            if file.endswith(".csv"):
                                csv_files.append(os.path.join("data/processed", file))
                    
                    # Si des fichiers ont été trouvés, utilisez le plus récent
                    if csv_files:
                        # Trier par date de modification (le plus récent en premier)
                        csv_files.sort(key=os.path.getmtime, reverse=True)
                        csv_path = csv_files[0]
                        st.success(f"CSV généré trouvé: {os.path.basename(csv_path)}")
                        
                        # Créer un endpoint Streamlit pour servir le fichier CSV
                        import base64
                        import uuid
                        
                        # Générer un ID unique pour ce téléchargement
                        download_id = str(uuid.uuid4())
                        csv_filename = f"resultats_extraction_{os.path.basename(csv_path)}"
                        
                        # Lire le fichier CSV en mode binaire et l'encoder en base64
                        with open(csv_path, "rb") as file:
                            csv_bytes = file.read()
                            b64 = base64.b64encode(csv_bytes).decode()
                        
                        # Créer un lien de téléchargement qui fonctionne sans recharger la page
                        href = f'<a href="data:text/csv;base64,{b64}" download="{csv_filename}" id="csv_download_{download_id}" style="text-decoration: none;">' \
                               f'<button style="background-color:#4CAF50; color:white; padding:0.5em 1em; ' \
                               f'border:none; border-radius:4px; cursor:pointer; font-weight:bold;">' \
                               f'Télécharger en CSV</button></a>'
                        
                        # Afficher le lien de téléchargement
                        st.markdown(href, unsafe_allow_html=True)
                    else:
                        st.warning("Aucun fichier CSV généré n'a été trouvé.")
                else:
                    st.info("Aucun résultat à afficher.")
        
        except Exception as e:
            progress_bar.progress(100)
            status_text.text("Erreur lors du traitement")
            st.error(f"Une erreur est survenue: {str(e)}")
    
    # Nettoyer les fichiers temporaires si l'option est choisie
    if st.checkbox("Supprimer le fichier après traitement", value=False):
        if os.path.exists(file_path):
            os.remove(file_path)
            st.info(f"Fichier {uploaded_file.name} supprimé.")

# Ajouter un peu d'informations sur l'utilisation
st.markdown("---")
st.markdown("""
### Comment utiliser cette application
1. Sélectionnez un fournisseur dans la barre latérale
2. Chargez un document PDF ou Markdown
3. Lancez l'extraction
4. Visualisez et téléchargez les résultats
""")
