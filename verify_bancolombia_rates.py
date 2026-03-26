"""
Script para verificar si existen créditos de libre inversión en Bancolombia
otorgados a tasas del 9% o 10% para persona natural.

Fuente: Dataset Socrata de datos.gov.co
- ID: qzsc-9esp
- Nombre: Tasas de interés activas por tipo de crédito – Últimos dos meses
"""

import urllib.request
import json
import sys


DATASET_ID = "qzsc-9esp"
BASE_URL = f"https://www.datos.gov.co/resource/{DATASET_ID}.json"


def fetch_columns():
    """Fetch a small sample to discover column names."""
    url = f"{BASE_URL}?$limit=5"
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode())
    if data:
        print("=== COLUMNAS DISPONIBLES ===")
        for key in sorted(data[0].keys()):
            print(f"  - {key}: {data[0][key]}")
        print()
    return data


def search_bancolombia_libre_inversion(target_rates=None):
    """
    Search for Bancolombia records with 'libre inversión' for 'persona natural'.

    Uses SoQL (Socrata Query Language) to filter the dataset.
    We search broadly first, then filter locally for rates.
    """
    if target_rates is None:
        target_rates = [9, 10]

    # First, get column names from a sample
    print("Obteniendo estructura del dataset...")
    sample = fetch_columns()
    if not sample:
        print("ERROR: No se pudieron obtener datos del dataset.")
        return

    # Identify likely column names (they vary by dataset)
    columns = list(sample[0].keys())
    print(f"Columnas encontradas: {columns}\n")

    # Try to find the relevant columns by common patterns
    entity_col = None
    credit_type_col = None
    rate_col = None
    person_type_col = None

    keywords_entity = ["entidad", "banco", "establecimiento", "nombre"]
    keywords_credit = ["tipo_credito", "modalidad", "tipo_de_cr", "credito", "producto", "linea"]
    keywords_rate = ["tasa", "interes", "rate"]
    keywords_person = ["persona", "tipo_persona", "segmento", "natural", "cliente"]

    for col in columns:
        col_lower = col.lower()
        if any(k in col_lower for k in keywords_entity) and not entity_col:
            entity_col = col
        if any(k in col_lower for k in keywords_credit) and not credit_type_col:
            credit_type_col = col
        if any(k in col_lower for k in keywords_rate) and not rate_col:
            rate_col = col
        if any(k in col_lower for k in keywords_person) and not person_type_col:
            person_type_col = col

    print(f"Columna entidad detectada: {entity_col}")
    print(f"Columna tipo crédito detectada: {credit_type_col}")
    print(f"Columna tasa detectada: {rate_col}")
    print(f"Columna tipo persona detectada: {person_type_col}")
    print()

    # Build SoQL query - search for Bancolombia
    # We use $where with UPPER() and LIKE for case-insensitive matching
    where_clauses = []
    if entity_col:
        where_clauses.append(f"upper({entity_col}) like '%BANCOLOMBIA%'")
    if credit_type_col:
        where_clauses.append(f"upper({credit_type_col}) like '%LIBRE%'")
    if person_type_col:
        where_clauses.append(f"upper({person_type_col}) like '%NATURAL%'")

    where_str = " AND ".join(where_clauses) if where_clauses else "1=1"

    url = f"{BASE_URL}?$where={urllib.parse.quote(where_str)}&$limit=50000"
    print(f"Consultando: Bancolombia + Libre Inversión + Persona Natural...")
    print(f"Filtro SoQL: {where_str}")
    print()

    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode())
    except Exception as e:
        print(f"Error en la consulta filtrada: {e}")
        print("Intentando consulta más amplia...")
        # Fallback: just search for Bancolombia
        if entity_col:
            url = f"{BASE_URL}?$where={urllib.parse.quote(f'upper({entity_col}) like ' + chr(39) + '%BANCOLOMBIA%' + chr(39))}&$limit=50000"
            req = urllib.request.Request(url, headers={"Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode())
        else:
            url = f"{BASE_URL}?$limit=50000"
            req = urllib.request.Request(url, headers={"Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode())

    print(f"Registros encontrados: {len(data)}")
    print()

    if not data:
        print("No se encontraron registros con los filtros aplicados.")
        return

    # Show a sample record
    print("=== EJEMPLO DE REGISTRO ===")
    for key, value in data[0].items():
        print(f"  {key}: {value}")
    print()

    # Now filter locally for rates around 9% and 10%
    print(f"=== BUSCANDO TASAS CERCANAS A {target_rates}% ===")
    print()

    # Try to find rate column if not detected
    if not rate_col:
        for col in columns:
            # Try to parse as float
            try:
                float(data[0].get(col, ""))
                rate_col = col
                break
            except (ValueError, TypeError):
                continue

    matches_found = False
    for record in data:
        try:
            rate_value = float(record.get(rate_col, 0))
        except (ValueError, TypeError):
            continue

        # Check if rate is close to 9% or 10% (within 0.5% tolerance)
        for target in target_rates:
            if abs(rate_value - target) <= 0.5:
                matches_found = True
                print(f"  *** MATCH: Tasa = {rate_value}% ***")
                for key, value in record.items():
                    print(f"    {key}: {value}")
                print()

    if not matches_found:
        print(f"  No se encontraron registros con tasas cercanas a {target_rates}%")
        print()

        # Show the range of rates found
        rates = []
        for record in data:
            try:
                rates.append(float(record.get(rate_col, 0)))
            except (ValueError, TypeError):
                continue

        if rates:
            print(f"  Rango de tasas encontradas: {min(rates):.2f}% - {max(rates):.2f}%")
            print(f"  Tasa promedio: {sum(rates)/len(rates):.2f}%")
            print(f"  Total registros con tasa: {len(rates)}")

            # Show distribution
            print()
            print("  Distribución de tasas:")
            from collections import Counter
            rate_buckets = Counter()
            for r in rates:
                bucket = int(r)
                rate_buckets[bucket] += 1
            for bucket in sorted(rate_buckets.keys()):
                print(f"    {bucket}%-{bucket+1}%: {rate_buckets[bucket]} registros")


if __name__ == "__main__":
    import urllib.parse
    search_bancolombia_libre_inversion()
