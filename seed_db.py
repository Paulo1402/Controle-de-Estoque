import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

DB_PATH = Path('/home/paulo/Documents/TCC/Controle de Estoque/Original/Banco/db.sqlite')

# Mesmo esquema definido por DatabaseConnection.create_tables() na versão original.
SCHEMA = '''
CREATE TABLE cliente (
    cliente_id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT
);

CREATE TABLE estufa (
    estufa_id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT
);

CREATE TABLE ciclo (
    ciclo INTEGER PRIMARY KEY,
    estufa TEXT,
    finalidade TEXT,
    entrada TEXT,
    saida TEXT
);

CREATE TABLE nfe_info (
    nfe INTEGER PRIMARY KEY,
    data TEXT,
    cliente TEXT,
    volume REAL,
    fardos INTEGER,
    ciclo_pezinho INTEGER,
    FOREIGN KEY (ciclo_pezinho) REFERENCES ciclo (ciclo)
        ON DELETE CASCADE ON UPDATE CASCADE
);

CREATE TABLE bitola (
    bitola_id INTEGER PRIMARY KEY AUTOINCREMENT,
    ciclo INTEGER,
    bitola TEXT,
    fardos INTEGER,
    volume_tratado REAL,
    FOREIGN KEY (ciclo) REFERENCES ciclo (ciclo)
        ON DELETE CASCADE ON UPDATE CASCADE
);

CREATE TABLE nfe (
    nfe_id INTEGER PRIMARY KEY AUTOINCREMENT,
    bitola_id INTEGER,
    nfe INTEGER,
    volume REAL,
    retrabalho TEXT,
    FOREIGN KEY (bitola_id) REFERENCES bitola (bitola_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (nfe) REFERENCES nfe_info (nfe)
        ON DELETE CASCADE ON UPDATE CASCADE
);

CREATE TABLE pezinho (
    pezinho_id INTEGER PRIMARY KEY AUTOINCREMENT,
    bitola_id INTEGER,
    nfe INTEGER,
    volume REAL,
    FOREIGN KEY (bitola_id) REFERENCES bitola (bitola_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (nfe) REFERENCES nfe_info (nfe)
        ON DELETE CASCADE ON UPDATE CASCADE
);

CREATE TABLE residuo (
    residuo_id INTEGER PRIMARY KEY AUTOINCREMENT,
    bitola_id INTEGER,
    data TEXT,
    volume REAL,
    FOREIGN KEY (bitola_id) REFERENCES bitola (bitola_id)
        ON DELETE CASCADE ON UPDATE CASCADE
);
'''


def seed_b1(conn: sqlite3.Connection) -> None:
    """Massa sintética B1 definida no protocolo de testes funcionais."""
    conn.executemany(
        'INSERT INTO cliente (nome) VALUES (?)',
        [('CLIENTE A',), ('CLIENTE B',)],
    )
    conn.executemany(
        'INSERT INTO estufa (nome) VALUES (?)',
        [('ESTUFA A',), ('ESTUFA B',)],
    )
    conn.executemany(
        '''INSERT INTO ciclo (ciclo, estufa, finalidade, entrada, saida)
           VALUES (?, ?, ?, ?, ?)''',
        [
            (101, 'ESTUFA A', 'KD', '2024-02-01', '2024-02-02'),
            (102, 'ESTUFA B', 'KD', '2024-02-10', '2024-02-11'),
            (201, 'ESTUFA A', 'HT', '2024-02-01', '2024-02-02'),
            (202, 'ESTUFA B', 'HT', '2024-02-10', '2024-02-11'),
        ],
    )
    conn.executemany(
        '''INSERT INTO bitola (ciclo, bitola, fardos, volume_tratado)
           VALUES (?, ?, ?, ?)''',
        [
            (101, '25x100x3000mm', 10, 10.0),
            (101, '50x100x3000mm', 20, 20.0),
            (102, '25x100x3000mm', 15, 15.0),
            (201, '50x50x1000mm', 10, 2.0),
            (202, '50x50x1000mm', 10, 2.0),
        ],
    )


def seed_database(db_path: Path, db_template: str) -> None:
    if db_template not in ('b0', 'b1'):
        raise RuntimeError('Specify b0 or b1')

    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    # Execute com a aplicação fechada. Não substitua um SQLite com
    # arquivos auxiliares de uma transação ou sessão ainda existentes.
    if any(Path(str(db_path) + suffix).exists()
           for suffix in ('-wal', '-shm', '-journal')):
        raise RuntimeError('Close the application and check SQLite auxiliary files')

    # Só substitui o banco anterior depois de criar e validar o novo.
    with TemporaryDirectory(dir=db_path.parent) as tmp_dir:
        tmp_path = Path(tmp_dir) / db_path.name
        with closing(sqlite3.connect(tmp_path)) as conn:
            conn.execute('PRAGMA foreign_keys = ON')
            conn.executescript(SCHEMA)

            with conn:
                if db_template == 'b1':
                    seed_b1(conn)

                if conn.execute('PRAGMA foreign_key_check').fetchall():
                    raise RuntimeError('Foreign key validation failed')

            if conn.execute('PRAGMA integrity_check').fetchone() != ('ok',):
                raise RuntimeError('Database integrity check failed')

        os.replace(tmp_path, db_path)

    # A aplicação cria a view resumo e a tabela derivada estoque ao conectar.
    print(f'Database {db_template.upper()} created: {db_path}')


if __name__ == '__main__':
    db_template = sys.argv[1] if len(sys.argv) > 1 else None
    seed_database(DB_PATH, db_template)
