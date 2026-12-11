from pathlib import Path
import sys

# Garante que a raiz do projeto esteja no sys.path ao rodar `python src/seed.py`
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.database import Neo4jConnection
from src.recommender import LouvainRecommender
from src.repositories import BaseRepository


def apply_constraints(db: Neo4jConnection):
    cypher_path = ROOT_DIR / "cypher" / "constraints.cypher"
    raw_text = cypher_path.read_text(encoding="utf-8")

    clean_lines = [
        line.strip()
        for line in raw_text.splitlines()
        if line.strip() and not line.strip().startswith("//")
    ]
    statements = [stmt.strip() for stmt in " ".join(clean_lines).split(";") if stmt.strip()]

    for stmt in statements:
        db.execute_write(stmt)


def seed_data(db: Neo4jConnection):
    # Senha padrao '1234' com hash PBKDF2-HMAC-SHA256 compativel com UserRepository.autenticar
    senha_padrao_hash = BaseRepository.hash_senha("1234")

    query = """
    // USUARIOS (2 CLUSTERS TEMATICOS PARA EVIDENCIAR LOUVAIN + SIMILAR_TO)

    // --- CLUSTER 1: CIENCIA DE DADOS & GRAFOS (u1, u2, u3, u4) ---
    MERGE (u1:User {user_id: 'u1'})
    ON CREATE SET
        u1.username = 'leticia_m_frota',
        u1.nome = 'Letícia Frota',
        u1.bio = 'Ciência de Dados • UFC | Grafos & Privacidade Diferencial',
        u1.privacidade = 'privado',
        u1.senha_hash = $senha_hash,
        u1.criado_em = datetime()
    SET u1.senha_hash = coalesce(u1.senha_hash, $senha_hash)

    MERGE (u2:User {user_id: 'u2'})
    ON CREATE SET
        u2.username = 'arturpasc.s',
        u2.nome = 'Artur Saraiva',
        u2.bio = '| fortaleza, ce | ciência de dados • ufc',
        u2.privacidade = 'publico',
        u2.senha_hash = $senha_hash,
        u2.criado_em = datetime()
    SET u2.senha_hash = coalesce(u2.senha_hash, $senha_hash)

    MERGE (u3:User {user_id: 'u3'})
    ON CREATE SET
        u3.username = 'nikellysansil',
        u3.nome = 'Nikelly Santiago',
        u3.bio = 'Ciência de Dados 🎲 | Banco de Dados Não-Relacionais',
        u3.privacidade = 'publico',
        u3.senha_hash = $senha_hash,
        u3.criado_em = datetime()
    SET u3.senha_hash = coalesce(u3.senha_hash, $senha_hash)

    MERGE (u4:User {user_id: 'u4'})
    ON CREATE SET
        u4.username = 'solucasepronto',
        u4.nome = 'Lucas',
        u4.bio = 'Engenharia & Dados 🇧🇷📈🎲',
        u4.privacidade = 'publico',
        u4.senha_hash = $senha_hash,
        u4.criado_em = datetime()
    SET u4.senha_hash = coalesce(u4.senha_hash, $senha_hash)

    // --- CLUSTER 2: ESPORTES, CORRIDA & MUSICA (u5, u6, u7, u8) ---
    MERGE (u5:User {user_id: 'u5'})
    ON CREATE SET
        u5.username = 'artur.garciasb',
        u5.nome = 'Artur Garcia',
        u5.bio = '𝓕𝓸𝓬𝓾𝓼 𝓸𝓷 𝔂𝓸𝓾𝓻𝓼𝓮𝓵𝓯 💡🧠 | Treino & Corrida',
        u5.privacidade = 'publico',
        u5.senha_hash = $senha_hash,
        u5.criado_em = datetime()
    SET u5.senha_hash = coalesce(u5.senha_hash, $senha_hash)

    MERGE (u6:User {user_id: 'u6'})
    ON CREATE SET
        u6.username = 'vinicius.fisio',
        u6.nome = 'Vinícius Rocha',
        u6.bio = 'Fisioterapia Esportiva • Fortaleza 🏃‍♂️🏐',
        u6.privacidade = 'publico',
        u6.senha_hash = $senha_hash,
        u6.criado_em = datetime()
    SET u6.senha_hash = coalesce(u6.senha_hash, $senha_hash)

    MERGE (u7:User {user_id: 'u7'})
    ON CREATE SET
        u7.username = 'mariana.mpb',
        u7.nome = 'Mariana Frota',
        u7.bio = 'MPB, violão e ciclismo aos domingos 🎶🚲',
        u7.privacidade = 'publico',
        u7.senha_hash = $senha_hash,
        u7.criado_em = datetime()
    SET u7.senha_hash = coalesce(u7.senha_hash, $senha_hash)

    MERGE (u8:User {user_id: 'u8'})
    ON CREATE SET
        u8.username = 'pedro.volei',
        u8.nome = 'Pedro Henrique',
        u8.bio = 'Vôlei de quadra e música brasileira 🏐🎸',
        u8.privacidade = 'publico',
        u8.senha_hash = $senha_hash,
        u8.criado_em = datetime()
    SET u8.senha_hash = coalesce(u8.senha_hash, $senha_hash)

    // TOPICOS E HASHTAGS

    MERGE (t1:Topic {nome: 'Ciencia de Dados'})
    MERGE (t2:Topic {nome: 'Bancos em Grafos'})
    MERGE (t3:Topic {nome: 'Esportes e Saude'})
    MERGE (t4:Topic {nome: 'Musica Brasileira'})

    MERGE (h1:Hashtag {tag: 'neo4j'})
    MERGE (h2:Hashtag {tag: 'datascience'})
    MERGE (h3:Hashtag {tag: 'corrida'})
    MERGE (h4:Hashtag {tag: 'mpb'})

    // POSTS ORGANICOS E POSTS PATROCINADOS (:Post:Advertisement)

    MERGE (p1:Post {post_id: 'p1'})
    ON CREATE SET
        p1.texto = 'Modelando redes sociais com #Neo4j e #DataScience para o trabalho de bancos não-relacionais!',
        p1.criado_em = datetime() - duration('PT4H')

    MERGE (p2:Post {post_id: 'p2'})
    ON CREATE SET
        p2.texto = 'Algoritmo de Louvain rodando limpo na detecção de comunidades em #DataScience!',
        p2.criado_em = datetime() - duration('PT3H')

    MERGE (p3:Post {post_id: 'p3'})
    ON CREATE SET
        p3.texto = 'Treino de #corrida concluído hoje cedo na Beira-Mar! Preparação para os 5km.',
        p3.criado_em = datetime() - duration('PT2H')

    MERGE (p4:Post {post_id: 'p4'})
    ON CREATE SET
        p4.texto = 'Ouvindo clássicos da #mpb para relaxar depois do treino de vôlei.',
        p4.criado_em = datetime() - duration('PT1H')

    // Posts Patrocinados (Multi-Label :Post:Advertisement)
    MERGE (ad1:Post:Advertisement {post_id: 'p_ad1'})
    ON CREATE SET
        ad1.ad_id = 'ad_1',
        ad1.texto = 'Curso Avançado de Grafos com Neo4j: domine Cypher, GDS e detecção de comunidades na prática.',
        ad1.url_destino = 'https://neo4j.com/graphacademy/',
        ad1.criado_em = datetime() - duration('PT30M')

    MERGE (ad2:Post:Advertisement {post_id: 'p_ad2'})
    ON CREATE SET
        ad2.ad_id = 'ad_2',
        ad2.texto = 'Assessoria de Corrida & Fisioterapia Preventiva em Fortaleza: agende sua avaliação.',
        ad2.url_destino = 'https://exemplo.com/assessoria-esportiva',
        ad2.criado_em = datetime() - duration('PT15M')

    // COMENTARIOS, EVENTOS, DISPOSITIVOS E LOCALIZACAO
    
    MERGE (c1:Comment {comment_id: 'c1'})
    ON CREATE SET
        c1.texto = 'Ficou excelente a modelagem do grafo!',
        c1.criado_em = datetime()

    MERGE (c2:Comment {comment_id: 'c2'})
    ON CREATE SET
        c2.texto = 'Bora fechar o pace abaixo de 5 min/km na próxima!',
        c2.criado_em = datetime()

    MERGE (ev1:Event {event_id: 'ev_1'})
    ON CREATE SET
        ev1.titulo = 'Workshop de Bancos Não-Relacionais - UFC',
        ev1.data_evento = '2026-12-15 18:00',
        ev1.link_virtual = 'https://meet.google.com/exemplo-ufc'

    MERGE (d1:Device {device_id: 'd1'})
    ON CREATE SET d1.tipo = 'mobile', d1.so = 'Android'

    MERGE (d2:Device {device_id: 'd2'})
    ON CREATE SET d2.tipo = 'desktop', d2.so = 'Linux'

    MERGE (l1:Location {location_id: 'loc_fortaleza'})
    ON CREATE SET l1.cidade = 'Fortaleza', l1.estado = 'CE', l1.pais = 'Brasil'

    MERGE (al1:AccessLog {log_id: 'log_init_1'})
    ON CREATE SET al1.timestamp = datetime(), al1.status = 'sucesso'

    MERGE (al2:AccessLog {log_id: 'log_init_2'})
    ON CREATE SET al2.timestamp = datetime(), al2.status = 'sucesso'

    // RELACIONAMENTOS SOCIAIS (DENSIDADE INTRA-CLUSTER + PONTE FRACA)

    // Cluster 1 (Ciencia de Dados): u1 segue u2 e u3; u2-u3 e u3-u4 sao amigos mutuos.

    MERGE (u1)-[:FOLLOWS {timestamp: datetime(), status: 'ativo'}]->(u2)
    MERGE (u1)-[:FOLLOWS {timestamp: datetime(), status: 'ativo'}]->(u3)

    MERGE (u2)-[:FOLLOWS {timestamp: datetime(), status: 'ativo'}]->(u3)
    MERGE (u3)-[:FOLLOWS {timestamp: datetime(), status: 'ativo'}]->(u2)
    MERGE (u2)-[:FRIEND_OF {desde: datetime()}]->(u3)
    MERGE (u3)-[:FRIEND_OF {desde: datetime()}]->(u2)

    MERGE (u3)-[:FOLLOWS {timestamp: datetime(), status: 'ativo'}]->(u4)
    MERGE (u4)-[:FOLLOWS {timestamp: datetime(), status: 'ativo'}]->(u3)
    MERGE (u3)-[:FRIEND_OF {desde: datetime()}]->(u4)
    MERGE (u4)-[:FRIEND_OF {desde: datetime()}]->(u3)

    // Cluster 2 (Esportes & Musica): u5-u6 amigos mutuos; u6-u7 amigos mutuos; u7 e u8 seguem u5/u6.

    MERGE (u5)-[:FOLLOWS {timestamp: datetime(), status: 'ativo'}]->(u6)
    MERGE (u6)-[:FOLLOWS {timestamp: datetime(), status: 'ativo'}]->(u5)
    MERGE (u5)-[:FRIEND_OF {desde: datetime()}]->(u6)
    MERGE (u6)-[:FRIEND_OF {desde: datetime()}]->(u5)

    MERGE (u6)-[:FOLLOWS {timestamp: datetime(), status: 'ativo'}]->(u7)
    MERGE (u7)-[:FOLLOWS {timestamp: datetime(), status: 'ativo'}]->(u6)
    MERGE (u6)-[:FRIEND_OF {desde: datetime()}]->(u7)
    MERGE (u7)-[:FRIEND_OF {desde: datetime()}]->(u6)

    MERGE (u8)-[:FOLLOWS {timestamp: datetime(), status: 'ativo'}]->(u6)
    MERGE (u8)-[:FOLLOWS {timestamp: datetime(), status: 'ativo'}]->(u7)
    MERGE (u7)-[:FOLLOWS {timestamp: datetime(), status: 'ativo'}]->(u8)

    // Ponte fraca entre os dois clusters (nao impede o Louvain de separa-los)
    MERGE (u5)-[:FOLLOWS {timestamp: datetime(), status: 'ativo'}]->(u3)

    // PUBLICACOES, TOPICOS, HASHTAGS E ENGAJAMENTO POR CLUSTER
    
    // Publicacoes Cluster 1
    MERGE (u2)-[:POSTED {timestamp: datetime()}]->(p1)
    MERGE (p1)-[:HAS_TOPIC]->(t1)
    MERGE (p1)-[:HAS_HASHTAG]->(h1)
    MERGE (p1)-[:HAS_HASHTAG]->(h2)

    MERGE (u4)-[:POSTED {timestamp: datetime()}]->(p2)
    MERGE (p2)-[:HAS_TOPIC]->(t2)
    MERGE (p2)-[:HAS_HASHTAG]->(h2)

    MERGE (u2)-[:POSTED {timestamp: datetime()}]->(ad1)
    MERGE (ad1)-[:HAS_TOPIC]->(t1)

    // Publicacoes Cluster 2
    MERGE (u6)-[:POSTED {timestamp: datetime()}]->(p3)
    MERGE (p3)-[:HAS_TOPIC]->(t3)
    MERGE (p3)-[:HAS_HASHTAG]->(h3)

    MERGE (u7)-[:POSTED {timestamp: datetime()}]->(p4)
    MERGE (p4)-[:HAS_TOPIC]->(t4)
    MERGE (p4)-[:HAS_HASHTAG]->(h4)

    MERGE (u6)-[:POSTED {timestamp: datetime()}]->(ad2)
    MERGE (ad2)-[:HAS_TOPIC]->(t3)

    // Evento
    MERGE (u2)-[:CREATED_EVENT {timestamp: datetime()}]->(ev1)
    MERGE (ev1)-[:AT_LOCATION]->(l1)

    // Curtidas e Comentarios dentro do Cluster 1 (gera alto SIMILAR_TO entre u1 e u4!)
    MERGE (u1)-[:LIKES {timestamp: datetime(), reaction: 'love'}]->(p1)
    MERGE (u3)-[:LIKES {timestamp: datetime(), reaction: 'love'}]->(p1)
    MERGE (u4)-[:LIKES {timestamp: datetime(), reaction: 'love'}]->(p1)
    MERGE (u1)-[:POSTED {timestamp: datetime()}]->(c1)
    MERGE (c1)-[:COMMENTS_ON {timestamp: datetime()}]->(p1)

    MERGE (u1)-[:LIKES {timestamp: datetime(), reaction: 'love'}]->(p2)
    MERGE (u3)-[:LIKES {timestamp: datetime(), reaction: 'love'}]->(p2)

    // Curtidas e Comentarios dentro do Cluster 2 (gera alto SIMILAR_TO entre u5 e u8!)
    MERGE (u5)-[:LIKES {timestamp: datetime(), reaction: 'love'}]->(p3)
    MERGE (u7)-[:LIKES {timestamp: datetime(), reaction: 'love'}]->(p3)
    MERGE (u8)-[:LIKES {timestamp: datetime(), reaction: 'love'}]->(p3)
    MERGE (u5)-[:POSTED {timestamp: datetime()}]->(c2)
    MERGE (c2)-[:COMMENTS_ON {timestamp: datetime()}]->(p3)

    MERGE (u5)-[:LIKES {timestamp: datetime(), reaction: 'love'}]->(p4)
    MERGE (u8)-[:LIKES {timestamp: datetime(), reaction: 'love'}]->(p4)

    // DISPOSITIVOS E LOCALIZACAO INICIAIS

    MERGE (u1)-[:USES_DEVICE {primeiro_acesso: datetime(), ultimo_acesso: datetime()}]->(d1)
    MERGE (u1)-[:USES_DEVICE {primeiro_acesso: datetime(), ultimo_acesso: datetime()}]->(d2)
    MERGE (u1)-[:LOGGED_IN]->(al1)
    MERGE (al1)-[:FROM_DEVICE]->(d1)
    MERGE (al1)-[:AT_LOCATION]->(l1)
    MERGE (u1)-[:LOCATED_IN {timestamp: datetime()}]->(l1)
    MERGE (u1)-[:LOGGED_IN]->(al2)
    MERGE (al2)-[:FROM_DEVICE]->(d2)
    MERGE (al2)-[:AT_LOCATION]->(l1)
    """
    db.execute_write(query, {"senha_hash": senha_padrao_hash})


if __name__ == "__main__":
    db = Neo4jConnection()
    try:
        apply_constraints(db)
        seed_data(db)
        recommender = LouvainRecommender(db)
        metricas = recommender.executar_clusterizacao()
        print("Constraints aplicadas e dados iniciais inseridos (senha padrão: 1234).")
        print(f"Clusterização inicial: {metricas}")
    finally:
        db.close()