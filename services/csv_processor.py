#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
CSV Post-processor
This script reorganizes and renames columns in a CSV file according to a specified format.
"""

import csv
import argparse
from pathlib import Path
from datetime import datetime


def process_csv(input_file, output_file, delimiter=';'):
    """
    Process the CSV file to rearrange and rename columns.
    
    Parameters:
    -----------
    input_file : str
        Path to the input CSV file
    output_file : str
        Path to save the processed CSV file
    delimiter : str
        Delimiter used in the CSV file (default: ';')
    """
    # Define column mappings from current to desired format
    column_mappings = {
        'numéro ligne de commande': 'Ligne',
        'numéro de commande client': 'Numéro de commande client',
        'numéro article': 'Description',  # This column isn't in the desired output
        'numéro plan': 'Numéro de plan',
        'quantite': 'Quantité',
        'prix_unitaire': 'Prix par unité',
        'date_livraison': 'Livraison confirmée'
    }
    
    # Define the desired order of columns
    desired_column_order = [
        'Numéro de commande client',
        'Ligne',
        'Numéro de plan',
        'Description',
        'Quantité',
        'Prix par unité',
        'Livraison confirmée'
    ]

    # Read the input CSV file
    with open(input_file, 'r', newline='', encoding='utf-8') as infile:
        reader = csv.DictReader(infile, delimiter=delimiter)
        rows = list(reader)
    
    # Process each row
    processed_rows = []
    for row in rows:
        new_row = {}
        
        # Map the columns
        for current_col, desired_col in column_mappings.items():
            if desired_col and current_col in row:
                value = row[current_col]
                
                # Strip spaces from Description column
                if desired_col == 'Description':
                    value = value.strip()
                
                # Format date for Livraison confirmée column
                if desired_col == 'Livraison confirmée' and value:
                    try:
                        # Parse date assuming format dd/MM/yy
                        date_obj = datetime.strptime(value, '%d/%m/%y')
                        # Format as dd/MM/YYYY
                        value = date_obj.strftime('%d/%m/%Y')
                    except ValueError:
                        # If date parsing fails, keep original value
                        pass
                
                new_row[desired_col] = value
        
        # Add any columns that need to be empty
        for col in desired_column_order:
            if col not in new_row:
                new_row[col] = ""
        
        processed_rows.append(new_row)
    
    # Write to the output CSV file
    with open(output_file, 'w', newline='', encoding='utf-8') as outfile:
        writer = csv.DictWriter(outfile, fieldnames=desired_column_order, delimiter=delimiter)
        writer.writeheader()
        writer.writerows(processed_rows)
    
    print(f"CSV successfully processed. Output saved to {output_file}")


def main():
    parser = argparse.ArgumentParser(description="Post-process CSV files to rearrange and rename columns.")
    parser.add_argument("input_file", help="Path to the input CSV file")
    parser.add_argument("output_file", help="Path to save the processed CSV file")
    parser.add_argument("--delimiter", default=';', help="Delimiter used in the CSV file (default: ';')")
    
    args = parser.parse_args()
    
    # Check if the input file exists
    input_path = Path(args.input_file)
    if not input_path.exists():
        print(f"Error: Input file '{args.input_file}' does not exist.")
        return
    
    # Process the CSV file
    process_csv(args.input_file, args.output_file, args.delimiter)


if __name__ == "__main__":
    main()
