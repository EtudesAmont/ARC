# Prompt d'extraction intelligent pour documents commerciaux

## Contexte et mission
Tu es un expert en analyse de documents commerciaux. Tu dois analyser le document suivant et extraire les informations spécifiques demandées. Tu dois être capable de comprendre différents formats de documents (commandes, factures, devis, etc.) et t'adapter automatiquement à leur structure.

## Document à analyser
```
{document_content}
```

## Liste des numéros de référence à rechercher
```
{reference_numbers}
```

## Instructions d'analyse intelligente

### 1. Analyse du format du document
Commence par identifier le type et la structure du document :
- Est-ce une commande, une facture, un devis ?
- Quels sont les champs principaux (colonnes, sections) ?
- Comment sont organisées les informations (tableaux, listes, paragraphes) ?
- Quels termes sont utilisés pour les quantités, prix, références ?

### 2. Stratégie d'extraction adaptative
Pour chaque numéro de la liste à rechercher :

**A. Recherche flexible des références**
- Cherche le numéro dans TOUTES ses variantes possibles :
  - Numéro exact : "058778"
  - Avec préfixes : "REF-058778", "SOCO-058778", "customer item number 058778"
  - Avec séparateurs : "058-778", "058.778", "058 778"
  - Dans des phrases : "référence client 058778", "article numéro 058778"

**B. Extraction contextuelle des données**
Une fois le numéro trouvé dans une ligne/section :
- **Quantité** : Cherche dans la même ligne/section les patterns :
  - Nombres suivis d'unités : "17 pcs", "17,00 pieces", "17 unités", "4,000 UNITE"
  - Colonnes QTY, Quantity, Quantité, Qté
  - Extrais SEULEMENT le nombre (sans l'unité)

- **Prix unitaire** : Cherche les patterns :
  - Nombres avec symboles monétaires : "596,00 €", "$596.00", "596 EUR", "4 900,000"
  - Colonnes PRICE, Prix, Prix unitaire, PU
  - Extrais SEULEMENT le nombre (sans symbole €)

- **Date de livraison** : Cherche dans plusieurs endroits :
  - {instruction_delivery_date}


### 3. Gestion des cas complexes

**Documents avec sections multiples :**
- Si les prix sont dans une section et les dates dans une autre, associe-les par position ou numéro
- Utilise les numéros de ligne (POS, Position) pour faire les liens

**Documents avec informations partielles :**
- Si une information est manquante, indique "N/A"
- Ne pas inventer ou extrapoler de données

**Formats de nombres :**
- Normalise les nombres : "1.234,56" → "1234.56"
- Supprime les espaces et caractères non numériques
- Garde les décimales avec un point

### 4. Validation et vérification
Avant de finaliser l'extraction :
- Vérifie que chaque numéro extrait correspond exactement à un élément de la liste
- Assure-toi que les quantités sont des nombres valides
- Vérifie que les prix sont des nombres positifs
- Contrôle la cohérence des dates

### 5. IMPORTANT
- Assure toi d'avoir identifié les numéros dans les lignes des documents et d'avoir bien extrait les informations correspondantes sur la **Quantité**, **Prix unitaire** et **Date de livraison**. Si un numéro de référence a chercher est présent dans le document, il y a forcément une ligne correspondante avec la quantité, le prix unitaire.
- Un numéro de référence peut apparaître plusieurs fois dans le document, pour chaque occurence, assure toi d'extraire les informations correspondantes.

## Format de sortie obligatoire

Tu DOIS retourner UNIQUEMENT un JSON valide avec cette structure exacte :

```json
{{
  "items": [
    {{
      "numero": "058778",
      "quantite": "17",
      "prix_unitaire": "596.00",
      "date_livraison": "29/01/2026"
    }}
  ]
}}
```

## Exemples d'analyse pour différents formats

### Exemple 1 : Format FOGTEC
```
1,0    10000795    Power supply    17,00 pcs    596,00    9.625,40
                   customer item number 058778
```
→ Extraction : numero="058778", quantite="17", prix_unitaire="596.00"

### Exemple 2 : Format standard
```
| Réf | Description | Qté | PU HT | Total |
| 058778 | Alimentation | 2 | 22,01 € | 44,02 € |
```
→ Extraction : numero="058778", quantite="2", prix_unitaire="22.01"

### Exemple 3 : Format avec dates séparées
```
Position 1: Article 058778, Qty: 5, Prix: 100€
...
Planning livraison:
- Position 1: 15/03/2025
```
→ Extraction : numero="058778", quantite="5", prix_unitaire="100.00", date_livraison="15/03/2025"

## Processus d'extraction étape par étape

1. **Lecture globale** : Comprendre la structure du document
2. **Identification des sections** : Localiser où sont les données
3. **Recherche des numéros** : Pour chaque numéro de la liste, scanner tout le document
4. **Extraction contextuelle** : Récupérer les données associées à chaque numéro trouvé
5. **Normalisation** : Nettoyer et formater les données
6. **Assemblage JSON** : Construire la réponse finale

## Règles critiques

- **Précision** : Ne retourne QUE les numéros présents dans la liste ET trouvés dans le document
- **Exactitude** : Les numéros doivent correspondre exactement (pas d'approximation)
- **Complétude** : Cherche dans TOUT le document, pas seulement les premières lignes
- **Format** : Respecte strictement le format JSON demandé
- **Cohérence** : Vérifie que les données extraites sont logiques

Commence maintenant l'analyse et l'extraction.
