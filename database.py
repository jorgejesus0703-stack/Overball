import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

import pandas as pd

DB_PATH = Path(__file__).parent / "palpites.db"


def get_connection():
    return sqlite3.connect(DB_PATH)


def init_db():
    with closing(get_connection()) as conn, conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS palpites (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                data TEXT, liga TEXT, jogo TEXT, mercado TEXT, palpite TEXT,
                odd REAL, confianca TEXT, fonte TEXT, descricao TEXT,
                notas TEXT, criado_em TEXT
            )
        """)
        colunas = [c[1] for c in conn.execute("PRAGMA table_info(palpites)")]
        if "dono" not in colunas:
            conn.execute("ALTER TABLE palpites ADD COLUMN dono TEXT DEFAULT ''")


def inserir_palpite(liga="", jogo="", mercado="", palpite="", odd=None,
                    confianca="", fonte="", descricao="", notas="", data=None, dono=""):
    """Guarda o palpite. Devolve False se já existir (mesmo jogo, data e escolha)."""
    if data is None:
        data = datetime.now().strftime("%Y-%m-%d")
    with closing(get_connection()) as conn, conn:
        cur = conn.execute("""
            INSERT INTO palpites
            (data, liga, jogo, mercado, palpite, odd, confianca, fonte, descricao, notas, criado_em, dono)
            SELECT ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
            WHERE NOT EXISTS (
                SELECT 1 FROM palpites
                WHERE data = ? AND liga = ? AND jogo = ? AND mercado = ? AND palpite = ? AND dono = ?
            )
        """, (data, liga, jogo, mercado, palpite, odd, confianca, fonte, descricao, notas,
              datetime.now().isoformat(), dono,
              data, liga, jogo, mercado, palpite, dono))
        return cur.rowcount == 1


def buscar_palpites(liga=None, mercado=None, dono="") -> pd.DataFrame:
    query = "SELECT * FROM palpites WHERE dono = ?"
    params = [dono]
    if liga:
        query += " AND liga LIKE ?"
        params.append(f"%{liga}%")
    if mercado:
        query += " AND mercado = ?"
        params.append(mercado)
    query += " ORDER BY criado_em DESC"
    with closing(get_connection()) as conn:
        return pd.read_sql_query(query, conn, params=params)


def remover_palpite(palpite_id):
    with closing(get_connection()) as conn, conn:
        conn.execute("DELETE FROM palpites WHERE id = ?", (int(palpite_id),))


def limpar_palpites(dono=""):
    with closing(get_connection()) as conn, conn:
        conn.execute("DELETE FROM palpites WHERE dono = ?", (dono,))