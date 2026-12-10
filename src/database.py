from neo4j import GraphDatabase
from dotenv import load_dotenv
import os
from pathlib import Path
import re

load_dotenv()


class Neo4jConnection:
    def __init__(self):
        uri = os.getenv("NEO4J_URI")
        user = os.getenv("NEO4J_USER", "neo4j")
        password = os.getenv("NEO4J_PASSWORD")

        if not uri or not password:
            raise ValueError("NEO4J_URI e NEO4J_PASSWORD devem estar definidos no arquivo .env")

        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def verify_connectivity(self):
        self.driver.verify_connectivity()

    def close(self):
        self.driver.close()

    def execute_read(self, query: str, parameters: dict | None = None) -> list[dict]:
        with self.driver.session() as session:
            return session.execute_read(
                lambda tx: [record.data() for record in tx.run(query, parameters or {})]
            )

    def execute_write(self, query: str, parameters: dict | None = None) -> list[dict]:
        with self.driver.session() as session:
            return session.execute_write(
                lambda tx: [record.data() for record in tx.run(query, parameters or {})]
            )


def load_queries(filepath: str | Path = "cypher/queries.cypher") -> dict[str, str]:
    """Lê o arquivo .cypher e retorna um dicionário {nome_da_query: codigo_cypher}."""
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"Arquivo de queries não encontrado: {path.resolve()}")

    queries: dict[str, str] = {}
    current_name: str | None = None
    buffer: list[str] = []

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()

        if not line or line.startswith("//"):
            continue

        match = re.match(r"^--\s*name:\s*([a-zA-Z0-9_]+)\s*$", line)
        if match:
            if current_name and buffer:
                queries[current_name] = "\n".join(buffer).strip().rstrip(";")
            current_name = match.group(1)
            buffer = []
        elif current_name:
            buffer.append(raw_line)

    if current_name and buffer:
        queries[current_name] = "\n".join(buffer).strip().rstrip(";")

    return queries


if __name__ == "__main__":
    db = Neo4jConnection()
    try:
        db.verify_connectivity()
        print("Conexao com o Neo4j AuraDB estabelecida com sucesso!")
    finally:
        db.close()