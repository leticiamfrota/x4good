from pathlib import Path
import sys
import networkx as nx

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.database import Neo4jConnection


class LouvainRecommender:
    """Executa detecção de comunidades Louvain sobre o grafo social e persiste (:Community)."""

    def __init__(self, db: Neo4jConnection):
        self.db = db

    def _carregar_arestas_grafo(self) -> list[dict]:
        """Extrai do Neo4j as interações ponderadas entre User, Post, Topic e Advertisement."""
        query = """
        // 1. Conexoes sociais entre usuarios (respeitando bloqueios)
        MATCH (u1:User)-[r:FOLLOWS|FRIEND_OF]->(u2:User)
        WHERE u1 <> u2
          AND NOT (u1)-[:BLOCKED]-(u2)
          AND (type(r) = 'FRIEND_OF' OR r.status = 'ativo')
        RETURN 'User:' + u1.user_id AS origem,
               'User:' + u2.user_id AS destino,
               CASE type(r) WHEN 'FRIEND_OF' THEN 4.0 ELSE 2.5 END AS peso

        UNION ALL

        // 2. Interacoes de usuarios com posts (publicacao, curtida, compartilhamento)
        MATCH (u:User)-[r:POSTED|LIKES|SHARES]->(p:Post)
        RETURN 'User:' + u.user_id AS origem,
               'Post:' + p.post_id AS destino,
               CASE type(r)
                   WHEN 'POSTED' THEN 3.0
                   WHEN 'SHARES' THEN 3.0
                   ELSE 2.0
               END AS peso

        UNION ALL

        // 3. Usuarios que comentaram em posts
        MATCH (u:User)-[:POSTED]->(:Comment)-[:COMMENTS_ON]->(p:Post)
        RETURN 'User:' + u.user_id AS origem,
               'Post:' + p.post_id AS destino,
               2.5 AS peso

        UNION ALL

        // 4. Ponte semantica via Topicos (liga Posts e Anuncios ao mesmo interesse)
        MATCH (p:Post)-[:HAS_TOPIC]->(t:Topic)
        RETURN 'Post:' + p.post_id AS origem,
               'Topic:' + t.nome AS destino,
               2.0 AS peso

        UNION ALL

        MATCH (a:Advertisement)-[:TARGETS_TOPIC]->(t:Topic)
        RETURN 'Advertisement:' + a.ad_id AS origem,
               'Topic:' + t.nome AS destino,
               2.5 AS peso
        """
        return self.db.execute_read(query)

    def executar_clusterizacao(self, resolution: float = 1.0, seed: int = 42) -> dict:
        """
        Constrói o grafo em memória, aplica Louvain e grava os nós (:Community)
        e relacionamentos [:MEMBER_OF] no Neo4j.
        """
        arestas = self._carregar_arestas_grafo()
        if not arestas:
            return {"comunidades": 0, "modularidade": 0.0, "membros_alocados": 0}

        G = nx.Graph()
        for row in arestas:
            u, v, w = row["origem"], row["destino"], float(row["peso"])
            if G.has_edge(u, v):
                G[u][v]["weight"] += w
            else:
                G.add_edge(u, v, weight=w)

        # Executa o algoritmo de Louvain ponderado
        comunidades = nx.community.louvain_communities(
            G,
            weight="weight",
            resolution=resolution,
            seed=seed,
        )
        modularidade = nx.community.modularity(G, comunidades, weight="weight")

        # Prepara lote para gravacao atomica no Neo4j
        registros_cluster = []
        for idx, grupo in enumerate(comunidades, start=1):
            comm_id = f"comm_{idx}"
            topicos_do_grupo = [n.split(":", 1)[1] for n in grupo if n.startswith("Topic:")]
            nome_comm = (
                f"Comunidade {idx} ({', '.join(topicos_do_grupo[:2])})"
                if topicos_do_grupo
                else f"Comunidade {idx}"
            )

            for node_key in grupo:
                tipo, raw_id = node_key.split(":", 1)
                if tipo in {"User", "Post", "Advertisement"}:
                    registros_cluster.append(
                        {
                            "community_id": comm_id,
                            "nome": nome_comm,
                            "modularidade": round(float(modularidade), 4),
                            "tipo": tipo,
                            "entity_id": raw_id,
                        }
                    )

        # Limpa comunidades antigas e grava a nova particao de forma atomica
        write_query = """
        OPTIONAL MATCH (old_c:Community)
        DETACH DELETE old_c
        WITH count(*) AS _
        UNWIND $registros AS item
        MERGE (c:Community {community_id: item.community_id})
        ON CREATE SET
            c.nome = item.nome,
            c.modularidade = item.modularidade,
            c.atualizado_em = datetime()
        WITH c, item
        CALL {
            WITH c, item
            WITH c, item WHERE item.tipo = 'User'
            MATCH (u:User {user_id: item.entity_id})
            MERGE (u)-[:MEMBER_OF {algoritmo: 'Louvain'}]->(c)
        }
        CALL {
            WITH c, item
            WITH c, item WHERE item.tipo = 'Post'
            MATCH (p:Post {post_id: item.entity_id})
            MERGE (p)-[:MEMBER_OF {algoritmo: 'Louvain'}]->(c)
        }
        CALL {
            WITH c, item
            WITH c, item WHERE item.tipo = 'Advertisement'
            MATCH (a:Advertisement {ad_id: item.entity_id})
            MERGE (a)-[:MEMBER_OF {algoritmo: 'Louvain'}]->(c)
        }
        RETURN count(DISTINCT c) AS total_comunidades
        """
        self.db.execute_write(write_query, {"registros": registros_cluster})

        return {
            "comunidades": len(comunidades),
            "modularidade": round(float(modularidade), 4),
            "membros_alocados": len(registros_cluster),
        }


if __name__ == "__main__":
    db = Neo4jConnection()
    try:
        recommender = LouvainRecommender(db)
        resultado = recommender.executar_clusterizacao()
        print(f"Clusterização Louvain concluída: {resultado}")
    finally:
        db.close()