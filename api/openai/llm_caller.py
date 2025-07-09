import json
import os
import re
from pathlib import Path
from typing import Dict, Any, Optional, List, Union
from dataclasses import dataclass
from enum import Enum
from openai import OpenAI


class OutputFormat(Enum):
    """Formats de sortie supportés"""
    TEXT = "text"
    JSON = "json_object"
    STRUCTURED = "structured"


@dataclass
class PromptTemplate:
    """Template de prompt avec métadonnées"""
    name: str
    template: str
    variables: List[str]
    description: Optional[str] = None


class OpenAIWrapper:
    """
    Classe globale pour encapsuler l'API OpenAI avec support des prompts,
    RAG et contrôle du format de sortie.
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "gpt-4o",
        temperature: float = 0.7,
        max_tokens: Optional[int] = None
    ):
        """
        Initialise le wrapper OpenAI.
        
        Args:
            api_key: Clé API OpenAI (utilise OPENAI_API_KEY par défaut)
            model: Modèle à utiliser
            temperature: Température pour la génération
            max_tokens: Nombre maximum de tokens
        """
        self.client = OpenAI(api_key=api_key or os.getenv("OPENAI_API_KEY"))
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.prompts: Dict[str, PromptTemplate] = {}
    
    def load_prompts_from_directory(self, directory_path: str = "prompts") -> None:
        """
        Charge tous les prompts depuis un répertoire (fichiers .md uniquement).
        
        Args:
            directory_path: Chemin vers le répertoire des prompts
        """
        prompts_dir = Path(directory_path)
        
        if not prompts_dir.exists():
            raise FileNotFoundError(f"Répertoire des prompts non trouvé: {directory_path}")
        
        # Parcourir tous les fichiers .md du répertoire
        for file_path in prompts_dir.rglob("*.md"):
            if file_path.is_file():
                self._load_markdown_prompt(file_path)
    
    def _load_markdown_prompt(self, file_path: Path) -> None:
        """
        Charge un prompt depuis un fichier markdown.
        Détecte automatiquement les variables entre accolades {variable}.
        
        Args:
            file_path: Chemin vers le fichier markdown
        """
        prompt_name = file_path.stem
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                template = f.read().strip()
            
            # Extraire les variables du template
            variables = re.findall(r'\{(\w+)\}', template)
            variables = list(set(variables))  # Supprimer les doublons
            
            self.prompts[prompt_name] = PromptTemplate(
                name=prompt_name,
                template=template,
                variables=variables,
                description=f"Prompt chargé depuis {file_path.name}"
            )
            
        except Exception as e:
            print(f"Erreur lors du chargement de {file_path}: {str(e)}")
    
    def auto_load_prompts(self, prompts_directory: str = "prompts") -> None:
        """
        Charge automatiquement tous les prompts depuis le répertoire par défaut.
        
        Args:
            prompts_directory: Répertoire des prompts (par défaut: "prompts")
        """
        try:
            self.load_prompts_from_directory(prompts_directory)
            print(f"Prompts chargés depuis {prompts_directory}/")
        except FileNotFoundError:
            print(f"Répertoire {prompts_directory}/ non trouvé. Création du répertoire...")
            Path(prompts_directory).mkdir(exist_ok=True)
            print(f"Répertoire {prompts_directory}/ créé. Ajoutez vos fichiers .md dedans.")
    
    def _format_prompt(
        self,
        prompt_name: str,
        variables: Dict[str, Any],
        rag_context: Optional[str] = None
    ) -> str:
        """
        Formate un prompt avec les variables et le contexte RAG.
        
        Args:
            prompt_name: Nom du prompt
            variables: Variables à injecter
            rag_context: Contexte RAG à ajouter
            
        Returns:
            Prompt formaté
        """
        if prompt_name not in self.prompts:
            raise ValueError(f"Prompt '{prompt_name}' non trouvé")
        
        prompt_template = self.prompts[prompt_name]
        
        # Vérifier que toutes les variables requises sont présentes
        missing_vars = set(prompt_template.variables) - set(variables.keys())
        if missing_vars:
            raise ValueError(f"Variables manquantes: {missing_vars}")
        
        # Formater le prompt
        formatted_prompt = prompt_template.template.format(**variables)
        
        # Ajouter le contexte RAG si présent
        if rag_context:
            formatted_prompt = f"Contexte: {rag_context}\n\n{formatted_prompt}"
        
        return formatted_prompt
    
    def _get_response_format(self, output_format: OutputFormat) -> Optional[Dict[str, Any]]:
        """Configure le format de réponse selon le type demandé."""
        if output_format == OutputFormat.JSON:
            return {"type": "json_object"}
        elif output_format == OutputFormat.STRUCTURED:
            return {"type": "json_object"}
        return None
    
    def generate(
        self,
        prompt_name: str,
        variables: Dict[str, Any],
        rag_context: Optional[str] = None,
        output_format: OutputFormat = OutputFormat.TEXT,
        system_message: Optional[str] = None,
        **kwargs
    ) -> Union[str, Dict[str, Any]]:
        """
        Génère une réponse en utilisant un prompt template.
        
        Args:
            prompt_name: Nom du prompt à utiliser
            variables: Variables pour le prompt
            rag_context: Contexte RAG à injecter
            output_format: Format de sortie désiré
            system_message: Message système personnalisé
            **kwargs: Paramètres supplémentaires pour l'API
            
        Returns:
            Réponse du modèle (str ou dict selon le format)
        """
        formatted_prompt = self._format_prompt(prompt_name, variables, rag_context)
        
        # Messages pour l'API
        messages = []
        if system_message:
            messages.append({"role": "system", "content": system_message})
        messages.append({"role": "user", "content": formatted_prompt})
        
        # Paramètres de l'API
        api_params = {
            "model": kwargs.get("model", self.model),
            "messages": messages,
            "temperature": kwargs.get("temperature", self.temperature),
            "max_tokens": kwargs.get("max_tokens", self.max_tokens),
        }
        
        # Configurer le format de réponse
        response_format = self._get_response_format(output_format)
        if response_format:
            api_params["response_format"] = response_format
        
        try:
            response = self.client.chat.completions.create(**api_params)
            content = response.choices[0].message.content
            
            # Parser le JSON si nécessaire
            if output_format in [OutputFormat.JSON, OutputFormat.STRUCTURED]:
                return json.loads(content)
            
            return content
            
        except Exception as e:
            raise Exception(f"Erreur lors de la génération: {str(e)}")
    
    def list_prompts(self) -> List[str]:
        """Retourne la liste des prompts disponibles."""
        return list(self.prompts.keys())
    
    def get_prompt_info(self, prompt_name: str) -> Optional[PromptTemplate]:
        """Retourne les informations d'un prompt."""
        return self.prompts.get(prompt_name)


# Exemple d'utilisation avec le prompt d'extraction
if __name__ == "__main__":
    # Initialisation avec chargement automatique des prompts
    ai = OpenAIWrapper(model="gpt-4o", temperature=0.1)
    
    # Chargement automatique depuis le répertoire prompts/
    ai.auto_load_prompts()
    
    # Exemple de document de commande
    document_content = open("data/raw/DEMOUSSIS_ARC_21854.md").read()
    
    # Liste des numéros de plan à rechercher
    reference_numbers = [
        "A0312-E02PL07",
        "COW002-01PP06",
        "COW002-01PP19",
        "COW002-01PP20"
    ]
    
    # Lister les prompts disponibles
    print("Prompts disponibles:", ai.list_prompts())
    
    # Vérifier si le prompt d'extraction existe
    # if "arc_num_plan" in ai.list_prompts():
    #     print("\n=== Test du prompt d'extraction arc_num_plan ===")
        
    #     # Génération avec le prompt d'extraction
    #     result = ai.generate(
    #         prompt_name="arc_num_plan",
    #         variables={
    #             "document_content": document_content,
    #             "reference_numbers": "\n".join(f"- {ref}" for ref in reference_numbers)
    #         },
    #         output_format=OutputFormat.JSON,
    #         temperature=0.1
    #     )
        
    #     print("Résultat de l'extraction:")
    #     print(result)

    # Vérifier si le prompt d'extraction existe
    if "default_order_extraction" in ai.list_prompts():
        print("\n=== Test du prompt d'extraction default_order_extraction ===")
        document_content = open("data/processed/FOGTEC_mOA 55080897 to the order - 21081A0206A00 L3Y001 Eirotunnel - pos.md").read()
        # Génération avec le prompt d'extraction
        result = ai.generate(
            prompt_name="default_order_extraction",
            variables={
                "document_content": document_content[:300],
                "order_number_extraction_instructions": json.load(open("config/mapping_orders_supplier.json"))["FOGTEC"]
            },
            output_format=OutputFormat.JSON,
            temperature=0.1
        )
        
        print("Résultat de l'extraction:")
        print(result)
