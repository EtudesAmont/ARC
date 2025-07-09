"""
Post-processor amélioré pour nettoyer les footers et headers répétitifs des documents PDF extraits
"""

import re
from typing import List, Set, Dict, Tuple, Optional
from collections import Counter
from difflib import SequenceMatcher
import logging
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)

class DocumentCleaner:
    """
    Classe améliorée pour nettoyer les documents extraits des PDFs en supprimant
    les footers, headers répétitifs et autres éléments parasites
    """
    
    def __init__(self):
        # Patterns existants pour les footers
        self.footer_patterns = [
            r'SARL?\s+au\s+capital\s+de',
            r'S\.A\.S?\s+au\s+capital\s+de',
            r'RCS?\s+[A-Z]+\s+\d+',
            r'SIRET\s*:?\s*\d+',
            r'APE\s*:?\s*\d+[A-Z]',
            r'TVA\s+FR\s+\d+',
            r'www\.[a-zA-Z0-9\-\.]+\.[a-zA-Z]{2,}',
            r'Tél\.?\s*:?\s*\d+',
            r'Fax\s*:?\s*\d+',
            r'Email\s*:?\s*[a-zA-Z0-9\.\-_]+@[a-zA-Z0-9\.\-_]+',
            r'une\s+enseigne\s+du\s+Groupe',
            r'Siège\s+social\s*:',
            r'IBAN\s*:?\s*[A-Z]{2}\s*\d+',
            r'BIC\s*:?\s*[A-Z0-9]+',
            r'Page\s+\d+/\d+',
            r'A\s+suivre\.{0,2}',
            r'^\s*<<<\s*$',
            r'^\s*---+\s*$',
            r'^\s*===+\s*$'
        ]
        
        # Patterns pour détecter les numéros de page
        self.page_patterns = [
            r'Page\s+\d+\s*/\s*\d+',
            r'Page\s+:\s*\d+\s*/\s*\d+',
            r'Page\s+\d+',
            r'^\s*\d+\s*/\s*\d+\s*$'
        ]
        
        # Patterns spécifiques pour les headers répétitifs
        self.header_patterns = [
            r'Z\.I\.\s+les\s+Grands\s+Mortiers',
            r'rue\s+des\s+Grands\s+Mortiers',
            r'ACCUSE\s+DE\s+RECEPTION',
            r'COMMANDE\s+CLIENT',
            r'AR\s+DE\s+COMMANDE',
            r'Tél\s*:\s*[\d\s\.]+',
            r'Email\s*:\s*contact@',
            r'www\.\w+\.com',
            r'^\s*PROLIANS\s*$',
            r'^\s*emoussis\s*$',
            r'^\s*Industrie\s*$'
        ]
        
        # Seuil de similarité pour détecter les répétitions
        self.similarity_threshold = 0.85
    
    def clean_document(self, content: str) -> str:
        """
        Nettoie un document complet en supprimant les footers et headers répétitifs
        
        Args:
            content: Contenu du document à nettoyer
            
        Returns:
            Contenu nettoyé
        """
        # Séparer par pages
        pages = self._split_by_pages(content)
        
        # Détecter les blocs répétitifs entre pages
        repetitive_blocks = self._detect_repetitive_blocks(pages)
        
        # Nettoyer chaque page
        cleaned_pages = []
        for page_idx, page in enumerate(pages):
            cleaned_page = self._clean_page_with_context(page, repetitive_blocks, page_idx)
            if cleaned_page.strip():
                cleaned_pages.append(cleaned_page)
        
        # Rejoindre les pages nettoyées
        cleaned_content = '\n\n'.join(cleaned_pages)
        
        # Nettoyage final
        cleaned_content = self._final_cleanup(cleaned_content)
        
        return cleaned_content
    
    def _split_by_pages(self, content: str) -> List[str]:
        """Sépare le contenu par pages en utilisant les séparateurs détectés"""
        
        # Détecter les séparateurs de pages
        separators = ['<<<', '---', '===', '___']
        
        for sep in separators:
            if sep in content:
                pages = content.split(sep)
                # Filtrer les pages vides
                return [page.strip() for page in pages if page.strip()]
        
        # Si aucun séparateur trouvé, essayer de détecter par patterns de page
        lines = content.split('\n')
        pages = []
        current_page = []
        
        for i, line in enumerate(lines):
            # Vérifier si c'est un indicateur de nouvelle page
            if any(re.search(pattern, line, re.IGNORECASE) for pattern in self.page_patterns):
                if current_page and len(current_page) > 5:  # Éviter les fausses détections
                    pages.append('\n'.join(current_page))
                    current_page = []
            else:
                current_page.append(line)
        
        # Ajouter la dernière page
        if current_page:
            pages.append('\n'.join(current_page))
        
        # Si toujours pas de pages détectées, retourner le contenu entier
        return pages if pages else [content]
    
    def _detect_repetitive_blocks(self, pages: List[str]) -> Dict[str, List[int]]:
        """
        Détecte les blocs de texte qui se répètent entre les pages
        
        Returns:
            Dict avec les blocs répétitifs et leurs positions
        """
        repetitive_blocks = {}
        
        if len(pages) < 2:
            return repetitive_blocks
        
        # Analyser les premières lignes de chaque page
        for num_lines in [5, 10, 15, 20]:  # Tester différentes tailles de blocs
            blocks_counter = Counter()
            
            for page_idx, page in enumerate(pages):
                lines = page.split('\n')[:num_lines]
                # Normaliser le bloc (enlever les numéros de page variables)
                normalized_block = self._normalize_block(lines)
                if normalized_block:
                    blocks_counter[normalized_block] += 1
            
            # Identifier les blocs qui apparaissent sur plus de 50% des pages
            for block, count in blocks_counter.items():
                if count > len(pages) * 0.5:
                    repetitive_blocks[block] = count
        
        return repetitive_blocks
    
    def _normalize_block(self, lines: List[str]) -> str:
        """Normalise un bloc de lignes pour la comparaison"""
        normalized_lines = []
        
        for line in lines:
            # Supprimer les numéros de page
            line = re.sub(r'Page\s*:?\s*\d+\s*/?\s*\d*', 'PAGE_NUM', line)
            # Supprimer les dates
            line = re.sub(r'\d{2}/\d{2}/\d{4}', 'DATE', line)
            # Supprimer les espaces multiples
            line = re.sub(r'\s+', ' ', line.strip())
            
            if line:
                normalized_lines.append(line)
        
        return '\n'.join(normalized_lines)
    
    def _clean_page_with_context(self, page_content: str, repetitive_blocks: Dict[str, List[int]], 
                                 page_idx: int) -> str:
        """Nettoie une page en tenant compte du contexte des blocs répétitifs"""
        
        lines = page_content.split('\n')
        
        # Identifier les zones à supprimer
        lines_to_remove = set()
        
        # Vérifier les headers répétitifs au début
        for i in range(min(20, len(lines))):
            line = lines[i].strip()
            
            # Vérifier contre les patterns de header
            if any(re.search(pattern, line, re.IGNORECASE) for pattern in self.header_patterns):
                lines_to_remove.add(i)
                continue
            
            # Vérifier si fait partie d'un bloc répétitif
            block_text = self._normalize_block(lines[i:i+10])
            if block_text in repetitive_blocks:
                for j in range(i, min(i+10, len(lines))):
                    lines_to_remove.add(j)
        
        # Supprimer les footers (depuis la fin)
        lines = self._remove_footers_improved(lines, lines_to_remove)
        
        # Supprimer les numéros de page
        lines = self._remove_page_numbers(lines)
        
        # Filtrer les lignes marquées pour suppression
        filtered_lines = [line for i, line in enumerate(lines) if i not in lines_to_remove]
        
        # Supprimer les lignes vides excessives
        filtered_lines = self._remove_excessive_empty_lines(filtered_lines)
        
        return '\n'.join(filtered_lines)
    
    def _remove_footers_improved(self, lines: List[str], lines_to_remove: Set[int]) -> List[str]:
        """Version améliorée de la suppression des footers"""
        
        if not lines:
            return lines
        
        # Analyser depuis la fin
        footer_start_idx = len(lines)
        consecutive_footer_lines = 0
        
        for i in range(len(lines) - 1, -1, -1):
            if i in lines_to_remove:
                continue
                
            line = lines[i].strip()
            
            if not line:
                continue
            
            # Vérifier les patterns de footer
            is_footer = any(re.search(pattern, line, re.IGNORECASE) for pattern in self.footer_patterns)
            
            if not is_footer:
                is_footer = self._is_footer_line(line)
            
            if is_footer:
                consecutive_footer_lines += 1
                footer_start_idx = i
            else:
                # Si on a trouvé plusieurs lignes de footer consécutives, les marquer
                if consecutive_footer_lines >= 2:
                    for j in range(footer_start_idx, len(lines)):
                        lines_to_remove.add(j)
                break
        
        return lines
    
    def _is_footer_line(self, line: str) -> bool:
        """Détermine si une ligne est probablement un footer"""
        
        line_lower = line.lower()
        
        # Patterns additionnels pour les footers
        footer_indicators = [
            'siège social', 'capital de', 'rcs', 'siret', 'ape', 'tva',
            'www.', '.com', '.fr', 'cedex', 'iban', 'bic',
            'télécopie', 'email :', 'site web'
        ]
        
        matches = sum(1 for indicator in footer_indicators if indicator in line_lower)
        
        return matches >= 2
    
    def _remove_page_numbers(self, lines: List[str]) -> List[str]:
        """Supprime les lignes contenant uniquement des numéros de page"""
        
        filtered_lines = []
        
        for line in lines:
            line_stripped = line.strip()
            
            # Vérifier si c'est une ligne de numérotation de page
            is_page_number = any(re.search(pattern, line_stripped, re.IGNORECASE) 
                                for pattern in self.page_patterns)
            
            if not is_page_number:
                filtered_lines.append(line)
        
        return filtered_lines
    
    def _remove_excessive_empty_lines(self, lines: List[str]) -> List[str]:
        """Supprime les lignes vides excessives"""
        
        cleaned_lines = []
        previous_empty = False
        
        for line in lines:
            is_empty = not line.strip()
            
            if is_empty:
                if not previous_empty:
                    cleaned_lines.append('')
                previous_empty = True
            else:
                cleaned_lines.append(line)
                previous_empty = False
        
        # Supprimer les lignes vides au début et à la fin
        while cleaned_lines and not cleaned_lines[0].strip():
            cleaned_lines.pop(0)
        
        while cleaned_lines and not cleaned_lines[-1].strip():
            cleaned_lines.pop()
        
        return cleaned_lines
    
    def _final_cleanup(self, content: str) -> str:
        """Nettoyage final du document"""
        
        # Supprimer les espaces multiples
        content = re.sub(r' +', ' ', content)
        
        # Supprimer les lignes vides excessives
        content = re.sub(r'\n\s*\n\s*\n+', '\n\n', content)
        
        # Supprimer les caractères de contrôle
        content = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]', '', content)
        
        # Détecter et supprimer les blocs répétitifs finaux
        lines = content.split('\n')
        unique_lines = []
        seen_blocks = set()
        
        i = 0
        while i < len(lines):
            # Créer un bloc de 5 lignes pour la comparaison
            block = '\n'.join(lines[i:i+5])
            normalized_block = self._normalize_block(lines[i:i+5])
            
            # Si le bloc n'a pas été vu ou est trop court, le garder
            if normalized_block not in seen_blocks or len(normalized_block) < 50:
                unique_lines.append(lines[i])
                if len(normalized_block) > 50:
                    seen_blocks.add(normalized_block)
                i += 1
            else:
                # Sauter le bloc répétitif
                i += 5
        
        return '\n'.join(unique_lines).strip()


def save_processed_content_as_markdown(content: str, filename: Optional[str] = None,
                                directory: str = '/opt/repo/ARC/app/backend/data/processed') -> str:
    """
    Sauvegarde le contenu traité dans un fichier Markdown
    
    Args:
        content: Le contenu traité à sauvegarder
        filename: Nom de fichier optionnel (sans extension)
                 Si None, un nom horodaté sera généré
        directory: Répertoire cible pour sauvegarder le fichier (par défaut: /opt/repo/ARC/app/backend/data/processed)
        
    Returns:
        Chemin vers le fichier Markdown sauvegardé
        
    Raises:
        IOError: Si le fichier ne peut pas être écrit
    """
    # S'assurer que le répertoire cible existe
    Path(directory).mkdir(parents=True, exist_ok=True)
    
    # Générer un nom de fichier si non fourni
    if not filename:
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f'processed_{timestamp}'
    
    # S'assurer que le nom de fichier a l'extension .md
    if not filename.endswith('.md'):
        filename = f'{filename}.md'
    
    # Créer le chemin complet du fichier
    file_path = Path(directory) / filename
    
    # Écrire le contenu dans le fichier
    try:
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        logger.info(f"Contenu traité sauvegardé dans {file_path}")
        return str(file_path)
    except Exception as e:
        raise IOError(f"Échec de la sauvegarde du fichier Markdown: {e}")


def process_markdown_file(input_file: str, output_filename: Optional[str] = None,
                          output_directory: str = '/opt/repo/ARC/app/backend/data/processed',
                          debug: bool = False) -> str:
    """
    Traite un fichier Markdown depuis le répertoire 'raw' et sauvegarde le résultat nettoyé
    dans le répertoire 'processed'
    
    Args:
        input_file: Chemin du fichier Markdown à traiter
        output_filename: Nom du fichier de sortie (sans extension)
                        Si None, le nom du fichier d'entrée sera utilisé
        output_directory: Répertoire de sortie pour le fichier traité
        debug: Si True, affiche des informations de débogage
        
    Returns:
        Chemin vers le fichier traité sauvegardé
        
    Raises:
        FileNotFoundError: Si le fichier d'entrée n'existe pas
        IOError: Si le fichier ne peut pas être lu ou écrit
    """
    input_path = Path(input_file)
    
    # Vérifier si le fichier existe
    if not input_path.exists():
        raise FileNotFoundError(f"Le fichier {input_file} n'existe pas")
    
    # Lire le contenu du fichier
    try:
        with open(input_path, 'r', encoding='utf-8') as f:
            content = f.read()
    except Exception as e:
        raise IOError(f"Impossible de lire le fichier {input_file}: {e}")
    
    # Déterminer le nom du fichier de sortie
    if not output_filename:
        # Utiliser le nom du fichier d'entrée
        output_filename = input_path.stem
    
    if debug:
        logger.info(f"Traitement du fichier {input_file}")
        logger.info(f"Taille avant traitement: {len(content)} caractères")
    
    # Nettoyer le contenu
    cleaned_content = clean_extracted_content(content, debug=debug)
    
    # Sauvegarder le contenu nettoyé
    output_path = save_processed_content_as_markdown(cleaned_content, output_filename, output_directory)
    
    if debug:
        logger.info(f"Fichier traité sauvegardé dans {output_path}")
        logger.info(f"Taille après traitement: {len(cleaned_content)} caractères")
        # logger.info(f"Taux de réduction: {(1 - len(cleaned_content)/len(content))*100:.1f}%")
    
    return output_path


# Fonction utilitaire améliorée
def clean_extracted_content(content: str, debug: bool = False, 
                           save_result: bool = False, 
                           filename: Optional[str] = None) -> str:
    """
    Fonction utilitaire pour nettoyer le contenu extrait
    
    Args:
        content: Contenu à nettoyer
        debug: Si True, affiche des informations de débogage
        save_result: Si True, sauvegarde le résultat dans un fichier Markdown
        filename: Nom de fichier optionnel pour la sauvegarde (sans extension)
        
    Returns:
        Contenu nettoyé
    """
    
    cleaner = DocumentCleaner()
    
    if debug:
        logger.info("Analyse du document avant nettoyage:")
        lines = content.split('\n')
        logger.info(f"Lignes totales: {len(lines)}")
        logger.info(f"Taille: {len(content)} caractères")
    
    cleaned_content = cleaner.clean_document(content)
    
    if debug:
        logger.info(f"Nettoyage terminé. Réduction: {len(content)} -> {len(cleaned_content)} caractères")
        #logger.info(f"Taux de réduction: {(1 - len(cleaned_content)/len(content))*100:.1f}%")
    
    # Sauvegarder le résultat si demandé
    if save_result:
        save_processed_content_as_markdown(cleaned_content, filename)
    
    return cleaned_content