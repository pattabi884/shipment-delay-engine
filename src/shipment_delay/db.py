import os 
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text 
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
SQL_DIR = REPO_ROOT / "sql"


load_dotenv()
def get_engine():
    return create_engine(os.environ["DATABASE_URL"])


def run_sql_file(file_name):
    with open(SQL_DIR / file_name, "r") as file:
        sql_query = file.read()
    engine = get_engine()
    with engine.connect() as connection:
        df = pd.read_sql(text(sql_query), connection)
    return df


