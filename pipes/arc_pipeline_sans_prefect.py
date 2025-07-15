import os
import sys
import pandas as pd
from pathlib import Path
from typing import Optional, List
import json
import logging

# Ajouter le répertoire racine au path Python
repo_root = Path("/opt/repo/ARC2")
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from api.openai.llm_caller import OpenAIWrapper, OutputFormat
from api.llmwhisperer.llmwhisperer_api import WhispererAPI
from db.sql_server import SQLServerConnector
from services.document_cleaner import process_markdown_file
from services.csv_processor import process_csv

from dotenv import load_dotenv

# Configuration du logger
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger("ARC_Pipeline")

load_dotenv()


def rename_file_with_supplier(file_path: str, supplier: str):
    """
    STEP 0: Conversion PDF vers Markdown
    """
    logger.info(f"📄 Ajout du nom du fournisseur au nom du fichier ARC: {file_path}")
    
    # Extraire le chemin du répertoire et le nom du fichier
    directory = os.path.dirname(file_path)
    filename = os.path.basename(file_path)
    
    # Concaténer le nom du fournisseur au début du nom du fichier
    new_filename = f"{supplier}_{filename}"
    
    # Créer le nouveau chemin complet
    new_file_path = os.path.join(directory, new_filename)
    
    # Renommer physiquement le fichier sur le disque
    os.rename(file_path, new_file_path)
    logger.info(f"📄 Fichier renommé avec succès: {new_file_path}")
    
    return new_file_path


def convert_pdf_to_markdown(file_path: str) -> str:
    """
    STEP 1: Conversion PDF vers Markdown
    """
    logger.info(f"📄 Conversion PDF vers Markdown: {file_path}")
    
    try:
        if not Path(file_path).exists():
            raise FileNotFoundError(f"Le fichier PDF {file_path} n'existe pas")
        
        file_name = Path(file_path).stem
        api = WhispererAPI(poll_interval=3)
        
        logger.info("⏳ Extraction en cours...")
        result = api.extract_document(file_path, output_mode="layout_preserving", verbose=True)
        markdown_path = api.save_as_markdown(
            result, filename=file_name, 
            directory=os.getenv("DATA_DIR") + "/raw")
        
        if not Path(markdown_path).exists():
            raise Exception("Le fichier Markdown n'a pas été créé")
        
        logger.info(f"✅ Fichier Markdown créé: {markdown_path}")
        return markdown_path
        
    except Exception as e:
        logger.error(f"❌ Erreur lors de la conversion PDF: {e}")
        raise


def clean_document(markdown_path: str) -> str:
    """
    STEP 2: Nettoyage du document
    """
    logger.info(f"🧹 Nettoyage du document: {markdown_path}")
    
    try:
        if not Path(markdown_path).exists():
            raise FileNotFoundError(f"Le fichier Markdown {markdown_path} n'existe pas")
        
        processed_path = process_markdown_file(
            input_file=markdown_path, 
            output_filename=os.path.basename(markdown_path).split('.')[0],
            output_directory=os.getenv("DATA_DIR") + "/processed",
            debug=True)
        
        if not Path(processed_path).exists():
            raise Exception("Le fichier nettoyé n'a pas été créé")
        
        with open(processed_path, 'r', encoding='utf-8') as f:
            content = f.read()
            if len(content.strip()) == 0:
                raise Exception("Le fichier nettoyé est vide")
        
        logger.info(f"✅ Document nettoyé sauvegardé à: {processed_path}")
        return processed_path
        
    except Exception as e:
        logger.error(f"❌ Erreur lors du nettoyage: {e}")
        raise


def extract_order_number(cleaned_file_path: str, supplier: str, slicing_ind: int = 600) -> Optional[str]:
    """
    Extrait le numéro de commande d'un document avec gestion améliorée des prompts par fournisseur
    
    Args:
        cleaned_file_path: Chemin vers le document nettoyé
        
    Returns:
        Numéro de commande ou None si non trouvé
    """
    try:
        logger.info(f"🔍 Extraction du numéro de commande depuis: {cleaned_file_path}")
        
        # Initialisation avec chargement automatique des prompts
        ai = OpenAIWrapper(model="gpt-4o", temperature=0.1)
        
        # Chargement automatique depuis le répertoire prompts/
        ai.auto_load_prompts()
        document_content = open(cleaned_file_path).read()
        # Génération avec le prompt d'extraction
        result = ai.generate(
            prompt_name="default_order_extraction",
            variables={
                "document_content": document_content[:slicing_ind],
                "order_number_extraction_instructions": json.load(open("config/mapping_suppliers.json"))[supplier]["instruction_order_number"]
            },
            output_format=OutputFormat.JSON,
            temperature=0.1
        )
        return result
        
    except Exception as e:
        logger.error(f"❌ Erreur lors de l'extraction du numéro de commande: {e}")
        raise


def extract_divalto_data(order_number: str) -> Optional[pd.DataFrame]:
    """
    Extrait les data divalto à partir du numéro de commande
    
    Args:
        order_number: Numéro de commande
        
    Returns:
        DataFrame contenant les numéros de plan et numéros articles
    """
    # Paramètres de connexion
    server = os.getenv("DB_SERVER")
    database = os.getenv("DATABASE")
    username = os.getenv("DB_USERNAME")
    password = os.getenv("DB_PASSWORD")
    
    # Utilisation directe
    db = SQLServerConnector(server, database, username, password)
    query = open("db/get_num_art_plan.sql", "r").read()
    param = (order_number,)
    if db.connect():
        df = db.execute_query(query, param)
        print(df)
        db.close()

    return df


def get_num_plan_and_articles(df: pd.DataFrame) -> Optional[List[str]]:
    """
    Extrait le numéro de commande d'un document avec gestion améliorée des prompts par fournisseur
    
    Args:
        df: DataFrame contenant les numéros de plan et numéros articles
        
    Returns:
        Numéro de commande ou None si non trouvé
    """
    num_articles = df["numéro article"]
    num_plan = df["numéro plan"]
    return num_articles, num_plan


def select_ref_num_to_use(
    num_articles: List[str], 
    num_plan: List[str], 
    supplier: str, 
    mapping_fournisseurs_path: str = "config/mapping_suppliers.json") -> Optional[List[str]]:
    try:
        mapping_fournisseurs = json.load(open(mapping_fournisseurs_path))
        if mapping_fournisseurs[supplier]["type_number"] == "plan":
            return "numéro plan", num_plan
        elif mapping_fournisseurs[supplier]["type_number"] == "article":
            return "numéro article", num_articles
    except Exception as e:
        logging.error(f"Erreur lors de la sélection des numéros de référence: {e}")
        return None


def extract_arc_data_to_df(
    raw_data_path: str, 
    reference_numbers: List[str],
    merge_column: str,
    supplier: str) -> Optional[pd.DataFrame]:
    # Initialisation avec chargement automatique des prompts
    ai = OpenAIWrapper(model="gpt-4.1-2025-04-14", temperature=0.1)
    
    # Chargement automatique depuis le répertoire prompts/
    ai.auto_load_prompts()
    
    # Arguments du prompt
    document_content = open(raw_data_path).read()
    reference_numbers = reference_numbers
    if "arc_num_plan" in ai.list_prompts():
        print("\n=== Test du prompt d'extraction arc_num_plan ===")
        
        # Génération avec le prompt d'extraction
        result = ai.generate(
            prompt_name="arc_num_plan",
            variables={
                "document_content": document_content,
                "reference_numbers": "\n".join(f"- {ref}" for ref in reference_numbers),
                "instruction_delivery_date": json.load(open("config/mapping_suppliers.json"))[supplier]["instruction_delivery_date"]
            },
            output_format=OutputFormat.JSON,
            temperature=0.1
        )
        arc_df = pd.DataFrame(result["items"])
        arc_df = arc_df.rename(columns={"numero": merge_column})
        return arc_df


def merge_divalto_and_arc_df(divalto_df: pd.DataFrame, arc_df: pd.DataFrame, merge_column, how='left', suffix_df1='', suffix_df2='_right') -> Optional[pd.DataFrame]:
   # Vérifier que les deux entrées sont bien des DataFrames
    if not isinstance(divalto_df, pd.DataFrame) or not isinstance(arc_df, pd.DataFrame):
        raise TypeError("Les deux arguments doivent être des DataFrames pandas")
    
    # Vérifier que la colonne de fusion existe dans les deux DataFrames
    if merge_column not in divalto_df.columns:
        raise ValueError(f"La colonne '{merge_column}' n'existe pas dans le premier DataFrame")
    if merge_column not in arc_df.columns:
        raise ValueError(f"La colonne '{merge_column}' n'existe pas dans le deuxième DataFrame")
    
    # Nettoyer les valeurs dans la colonne de jointure
    divalto_df[merge_column] = divalto_df[merge_column].astype(str).str.strip()
    arc_df[merge_column] = arc_df[merge_column].astype(str).str.strip()

    # Effectuer la fusion
    merged_df = divalto_df.merge(
        arc_df,
        on=merge_column,  # Colonne de jointure
        how=how,          # Type de jointure
        suffixes=(suffix_df1, suffix_df2)  # Suffixes pour les colonnes en doublon
    )
    
    return merged_df.drop_duplicates()


def save_results_as_csv(merged_df: pd.DataFrame, output_path: str):
    merged_df.to_csv(output_path, index=False, sep=';')


def run_arc_pipeline(path_pdf: str, supplier: str, skip_conversion: bool = False):
    logger.info(f"🚀 Démarrage du pipeline ARC V2")
    logger.info(f"📄 Fichier: {path_pdf}")
    logger.info(f"🏢 Fournisseur: {supplier}")

    if not skip_conversion:
        # STEP 0: Rename File with Supplier
        print("=============================================================================")
        print('STEP 0: Rename File with Supplier')
        print("=============================================================================")
        new_path_pdf = rename_file_with_supplier(path_pdf, supplier)
        # STEP 1: Convert PDF to Markdown
        print("=============================================================================")
        print('STEP 1: Convert PDF to Markdown')
        print("=============================================================================")
        markdown_path = convert_pdf_to_markdown(new_path_pdf)
    else:
        # Si on saute la conversion, le fichier est déjà au format Markdown
        markdown_path = f"{os.getenv('DATA_DIR')}/raw/{supplier}_{os.path.basename(path_pdf).split('.')[0]}.md"
    
    #STEP 2: Clean Document
    print("=============================================================================")
    print('STEP 2: Clean Document')
    print("=============================================================================")
    cleaned_file_path = clean_document(markdown_path)
    #STEP 3: Extract Order Number
    print("=============================================================================")
    print('STEP 3: Extract Order Number')
    print("=============================================================================")
    order_number = extract_order_number(cleaned_file_path, supplier, slicing_ind=600)
    if order_number['order_number'] is None:
        order_number = extract_order_number(markdown_path, supplier, slicing_ind=20935)
        logger.info("Numéro de commande non trouvé via le traitement du fichier processed. Traitement via fichier raw")
    logger.info(f"Numéro de commande extrait: {order_number}")
    #STEP 4: Extract Divalto Data
    print("=============================================================================")
    print('STEP 4: Extract Divalto Data')
    print("=============================================================================")
    divalto_data = extract_divalto_data(order_number["order_number"])
    logger.info(f"Numéro de plan et article extrait: {divalto_data}")
    #STEP 5: Get Num Plan and Articles
    print("=============================================================================")
    print('STEP 5: Get Num Plan and Articles')
    print("=============================================================================")
    num_articles, num_plan = get_num_plan_and_articles(divalto_data)
    #STEP 6: Select Ref Num to use
    print("=============================================================================")
    print('STEP 6: Select Ref Num to use')
    print("=============================================================================")
    merge_col, ref_num = select_ref_num_to_use(num_articles=num_articles, num_plan=num_plan, supplier=supplier)
    logger.info(f"Numéro de référence sélectionné: {ref_num}")
    #STEP 7: Extract ARC data
    print("=============================================================================")
    print('STEP 7: Extract ARC data')
    print("=============================================================================")
    arc_data = extract_arc_data_to_df(markdown_path, ref_num, merge_col, supplier) 
    logger.info(f"Données ARC extraites: {arc_data}")
    #STEP 8: Return Dataframe divalto + ARC data
    print("=============================================================================")
    print('STEP 8: Return Dataframe divalto + ARC data')
    print("=============================================================================")
    merged_df = merge_divalto_and_arc_df(divalto_data, arc_data, merge_col, how='left', suffix_df1='_divalto', suffix_df2='_arc')   
    #STEP 9: Save results as csv
    print("=============================================================================")
    print('STEP 9: Save results as csv')
    print("=============================================================================")
    csv_output_path = f"{cleaned_file_path.split('.')[0]}.csv"
    save_results_as_csv(merged_df, output_path=csv_output_path)
    
    #STEP 10: Post-process CSV
    print("=============================================================================")
    print('STEP 10: Post-process CSV')
    print("=============================================================================")
    processed_csv_path = f"{cleaned_file_path.split('.')[0]}_processed.csv"
    process_csv(csv_output_path, processed_csv_path)
    logger.info(f"✅ CSV post-traité sauvegardé: {processed_csv_path}")
    
    return merged_df

# Lancement du pipeline
if __name__ == "__main__":
    #print(run_arc_pipeline("data/docs/ARC_21854.pdf", "DEMOUSSIS"))
    run_arc_pipeline(
        "data/docs/mOA 55080897 to the order - 21081A0206A00 L3Y001 Eirotunnel - pos. 8.1 heat detector.pdf", 
        "FOGTEC")
