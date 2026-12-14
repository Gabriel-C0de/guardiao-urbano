
import sqlite3

from flask import current_app, g


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")

    return g.db


def init_db():
    db = get_db()

    # Mantém a tabela de ocorrências existente.
    db.execute("""
        CREATE TABLE IF NOT EXISTS ocorrencias (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            descricao TEXT NOT NULL,
            endereco TEXT NOT NULL,
            latitude REAL,
            longitude REAL,
            imagem TEXT NOT NULL,
            categoria TEXT DEFAULT 'Aguardando análise',
            problema TEXT DEFAULT 'Aguardando análise',
            gravidade TEXT DEFAULT 'Indeterminada',
            confianca TEXT DEFAULT 'Indeterminada',
            risco TEXT DEFAULT 'Análise pendente',
            solucao TEXT DEFAULT 'Aguardando análise',
            status TEXT DEFAULT 'Pendente',
            criado_em DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Banners da página inicial.
    db.execute("""
        CREATE TABLE IF NOT EXISTS banners (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            titulo TEXT NOT NULL,
            subtitulo TEXT,
            imagem TEXT,
            ativo INTEGER DEFAULT 1,
            criado_em DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Textos editáveis da página inicial.
    db.execute("""
        CREATE TABLE IF NOT EXISTS configuracoes_site (
            chave TEXT PRIMARY KEY,
            valor TEXT
        )
    """)

    # Migração segura: adiciona a coluna somente se ela não existir.
    colunas = {
        linha["name"]
        for linha in db.execute(
            "PRAGMA table_info(ocorrencias)"
        ).fetchall()
    }

    if "resolvida_em" not in colunas:
        db.execute("""
            ALTER TABLE ocorrencias
            ADD COLUMN resolvida_em DATETIME
        """)

    if "atualizado_em" not in colunas:
        db.execute("""
            ALTER TABLE ocorrencias
            ADD COLUMN atualizado_em DATETIME
        """)

    db.commit()


def close_db(error=None):
    db = g.pop("db", None)

    if db is not None:
        db.close()
