from collections import defaultdict
import math
from pathlib import Path
import sys
import networkx as nx

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.database import Neo4jConnection


class LouvainRecommender:
    """
    Executa duas tarefas analíticas independentes sobre o grafo:
    1. Louvain (pesos fixos sobre laços sociais, interações e tópicos) -> cria (:Community) e [:MEMBER_OF].
    2. Similaridade de Cosseno Ponderada (User x Post/Topic/Ad) -> cria [:SIMILAR_TO] para ranqueamento.
    """

    def __init__(self, db: Neo4jConnection):
        self.db = db

    def _carregar_arestas_louvain(self) -> list[dict]:
        """Extrai o grafo heterogêneo com pesos fixos para detecção de comunidades Louvain."""
        query = """
        // 1. Conexões sociais entre usuários (respeitando bloqueios)
        MATCH (u1:User)-[r:FOLLOWS|FRIEND_OF]->(u2:User)
        WHERE u1 <> u2
          AND NOT (u1)-[:BLOCKED]-(u2)
          AND (type(r) = 'FRIEND_OF' OR r.status = 'ativo')
        RETURN 'User:' + u1.user_id AS origem,
               'User:' + u2.user_id AS destino,
               CASE type(r) WHEN 'FRIEND_OF' THEN 4.0 ELSE 2.5 END AS peso

        UNION ALL

        // 2. Interações de usuários com posts (inclui :Post:Advertisement)
        MATCH (u:User)-[r:POSTED|LIKES|SHARES]->(p:Post)
        RETURN 'User:' + u.user_id AS origem,
               'Post:' + p.post_id AS destino,
               CASE type(r)
                   WHEN 'POSTED' THEN 3.0
                   WHEN 'SHARES' THEN 3.0
                   ELSE 2.0
               END AS peso

        UNION ALL

        // 3. Comentários em posts
        MATCH (u:User)-[:POSTED]->(:Comment)-[:COMMENTS_ON]->(p:Post)
        RETURN 'User:' + u.user_id AS origem,
               'Post:' + p.post_id AS destino,
               2.5 AS peso

        UNION ALL

        // 4. Ponte semântica via Tópicos (liga posts orgânicos e patrocinados ao mesmo assunto)
        MATCH (p:Post)-[:HAS_TOPIC]->(t:Topic)
        RETURN 'Post:' + p.post_id AS origem,
               'Topic:' + t.nome AS destino,
               CASE WHEN p:Advertisement THEN 2.5 ELSE 2.0 END AS peso
        """
        return self.db.execute_read(query)

    def _carregar_dados_similaridade(self) -> tuple[list[dict], set[tuple[str, str]]]:
        """Extrai interações ponderadas (User -> Post/Topic/Ad) e pares bloqueados."""
        q_interacoes = """
        MATCH (u:User)-[r:POSTED|LIKES|SHARES|VIEWED]->(p:Post)
        OPTIONAL MATCH (p)-[:HAS_TOPIC]->(t:Topic)
        RETURN u.user_id AS user_id,
               p.post_id AS post_id,
               labels(p) AS post_labels,
               t.nome AS topico,
               CASE type(r)
                   WHEN 'POSTED' THEN 3.0
                   WHEN 'SHARES' THEN 3.0
                   WHEN 'LIKES'  THEN 2.0
                   WHEN 'VIEWED' THEN 0.5
                   ELSE 1.0
               END AS peso

        UNION ALL

        MATCH (u:User)-[:POSTED]->(:Comment)-[:COMMENTS_ON]->(p:Post)
        OPTIONAL MATCH (p)-[:HAS_TOPIC]->(t:Topic)
        RETURN u.user_id AS user_id,
               p.post_id AS post_id,
               labels(p) AS post_labels,
               t.nome AS topico,
               2.5 AS peso
        """
        q_bloqueios = """
        MATCH (u1:User)-[:BLOCKED]-(u2:User)
        RETURN DISTINCT u1.user_id AS u1, u2.user_id AS u2
        """
        interacoes = self.db.execute_read(q_interacoes)
        bloqueados = set()
        for b in self.db.execute_read(q_bloqueios):
            bloqueados.add((b["u1"], b["u2"]))
            bloqueados.add((b["u2"], b["u1"]))
        return interacoes, bloqueados

    @staticmethod
    def _calcular_similaridades(
        interacoes: list[dict],
        bloqueados: set[tuple[str, str]],
        limiar: float = 0.15,
    ) -> list[dict]:
        """Calcula Similaridade de Cosseno Ponderada entre usuários."""
        vetores: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        topicos_usuario: dict[str, set[str]] = defaultdict(set)

        for row in interacoes:
            uid = row["user_id"]
            pid = row["post_id"]
            peso = float(row["peso"])
            labels = row.get("post_labels") or []
            topico = row.get("topico")

            prefixo = "Ad" if "Advertisement" in labels else "Post"
            vetores[uid][f"{prefixo}:{pid}"] += peso

            if topico:
                vetores[uid][f"Topic:{topico}"] += peso * 1.2
                topicos_usuario[uid].add(topico)

        normas = {
            uid: math.sqrt(sum(v * v for v in feats.values()))
            for uid, feats in vetores.items()
        }

        usuarios = sorted(vetores.keys())
        pares = []

        for i in range(len(usuarios)):
            u1 = usuarios[i]
            if normas[u1] == 0:
                continue
            for j in range(i + 1, len(usuarios)):
                u2 = usuarios[j]
                if normas[u2] == 0 or (u1, u2) in bloqueados:
                    continue

                comuns = vetores[u1].keys() & vetores[u2].keys()
                if not comuns:
                    continue

                dot = sum(vetores[u1][k] * vetores[u2][k] for k in comuns)
                score = round(dot / (normas[u1] * normas[u2]), 4)

                if score >= limiar:
                    topicos_comuns = sorted(topicos_usuario[u1] & topicos_usuario[u2])
                    motivo = (
                        f"Tópicos em comum: {', '.join(topicos_comuns[:2])}"
                        if topicos_comuns
                        else "Engajamento em conteúdos semelhantes"
                    )
                    pares.append({"u1": u1, "u2": u2, "score": score, "motivo": motivo})

        return pares

    def executar_clusterizacao(
        self,
        resolution: float = 1.0,
        seed: int = 42,
        limiar_similaridade: float = 0.15,
    ) -> dict:
        # 1. LOUVAIN: usa apenas o grafo de interações e tópicos com pesos fixos
        arestas = self._carregar_arestas_louvain()
        if not arestas:
            return {"comunidades": 0, "modularidade": 0.0, "membros_alocados": 0, "pares_similares": 0}

        G = nx.Graph()
        for row in arestas:
            u, v, w = row["origem"], row["destino"], float(row["peso"])
            if G.has_edge(u, v):
                G[u][v]["weight"] += w
            else:
                G.add_edge(u, v, weight=w)

        comunidades = nx.community.louvain_communities(G, weight="weight", resolution=resolution, seed=seed)
        modularidade = nx.community.modularity(G, comunidades, weight="weight")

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
                if tipo in {"User", "Post"}:
                    registros_cluster.append(
                        {
                            "community_id": comm_id,
                            "nome": nome_comm,
                            "modularidade": round(float(modularidade), 4),
                            "tipo": tipo,
                            "entity_id": raw_id,
                        }
                    )

        write_comm_query = """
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
        RETURN count(DISTINCT c) AS total_comunidades
        """
        self.db.execute_write(write_comm_query, {"registros": registros_cluster})

        # 2. SIMILAR_TO: calculado separadamente apenas para ranquear recomendações
        interacoes, bloqueados = self._carregar_dados_similaridade()
        similares = self._calcular_similaridades(interacoes, bloqueados, limiar=limiar_similaridade)

        write_sim_query = """
        OPTIONAL MATCH ()-[old_s:SIMILAR_TO]-()
        DELETE old_s
        WITH count(*) AS _
        UNWIND $pares AS par
        MATCH (u1:User {user_id: par.u1}), (u2:User {user_id: par.u2})
        MERGE (u1)-[s1:SIMILAR_TO]->(u2)
        SET s1.score = par.score,
            s1.motivo = par.motivo,
            s1.atualizado_em = datetime()
        MERGE (u2)-[s2:SIMILAR_TO]->(u1)
        SET s2.score = par.score,
            s2.motivo = par.motivo,
            s2.atualizado_em = datetime()
        """
        self.db.execute_write(write_sim_query, {"pares": similares})

        return {
            "comunidades": len(comunidades),
            "modularidade": round(float(modularidade), 4),
            "membros_alocados": len(registros_cluster),
            "pares_similares": len(similares),
        }