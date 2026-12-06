import time
import json
import logging
from threading import Lock
from agents.schema_service import get_db, get_database_metadata

log = logging.getLogger("schema_full")
if not log.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("[%(name)s] %(levelname)s %(message)s"))
    log.addHandler(h)
log.setLevel(logging.INFO)

ENUM_CACHE = {}
LAST_REFRESH = 0
CACHE_LOCK = Lock()
REFRESH_INTERVAL = 24 * 60 * 60  # 24 hours in seconds

# Columns to fetch distinct values for
ENUM_HINTS = {"status", "gender", "marital_status", "type", "blood"}

def _refresh_enum_cache(metadata: dict):
    global ENUM_CACHE, LAST_REFRESH
    
    log.info("Refreshing enum values from database...")
    new_cache = {}
    
    try:
        conn = get_db()
        cursor = conn.cursor()
        
        for table, info in metadata.items():
            for col_name, dtype in info.get("columns", {}).items():
                if any(hint in col_name.lower() for hint in ENUM_HINTS):
                    try:
                        cursor.execute(f"SELECT DISTINCT {col_name} FROM {table} WHERE {col_name} IS NOT NULL LIMIT 20")
                        rows = cursor.fetchall()
                        if rows:
                            values = [str(r[0]) for r in rows if str(r[0]).strip()]
                            if values:
                                new_cache[f"{table}.{col_name}"] = values
                    except Exception as e:
                        log.warning(f"Failed to fetch distinct values for {table}.{col_name}: {e}")
        
        cursor.close()
        conn.close()
        
        ENUM_CACHE = new_cache
        LAST_REFRESH = time.time()
        log.info(f"Enum cache refreshed successfully. Found {len(new_cache)} columns with distinct values.")
    except Exception as e:
        log.error(f"Error during enum cache refresh: {e}")

def get_full_schema_prompt() -> str:
    """
    Build a complete schema string for the LLM.
    Include every table, every column, every FK.
    For columns named status/gender/marital_status/type/blood —
    fetch DISTINCT values live from DB and include them.
    """
    metadata = get_database_metadata()
    
    with CACHE_LOCK:
        if time.time() - LAST_REFRESH > REFRESH_INTERVAL or not ENUM_CACHE:
            _refresh_enum_cache(metadata)
            
    # Build a clean JSON representation of the schema enriched with enum values
    schema_output = {}
    
    for table, info in metadata.items():
        table_obj = {
            "columns": {},
            "primary_keys": info.get("primary_keys", []),
            "foreign_keys": info.get("foreign_keys", [])
        }
        
        for col_name, dtype in info.get("columns", {}).items():
            col_info = dtype
            enum_key = f"{table}.{col_name}"
            
            if enum_key in ENUM_CACHE:
                values = ENUM_CACHE[enum_key]
                col_info = f"{dtype} -> known values: {', '.join(repr(v) for v in values)}"
                
            table_obj["columns"][col_name] = col_info
            
        schema_output[table] = table_obj
        
    return json.dumps(schema_output, indent=2)
