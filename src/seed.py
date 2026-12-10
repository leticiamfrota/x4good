from pathlib import Path
import sys

# Garante que a raiz do projeto esteja no sys.path ao rodar `python src/seed.py`
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.database import Neo4jConnection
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
    // 1. Criar Usuarios (Cluster: Ciencia de Dados)
    MERGE (u1:User {user_id: 'u1'})
    ON CREATE SET
        u1.username = 'leticia_m_frota',
        u1.nome = 'Letícia Frota',
        u1.bio = 'eu',
        u1.privacidade = 'privado',
        u1.senha_hash = $senha_hash,
        u1.criado_em = datetime()
    SET u1.senha_hash = coalesce(u1.senha_hash, $senha_hash)

    MERGE (u2:User {user_id: 'u2'})
    ON CREATE SET
        u2.username = 'arturpasc.s',
        u2.nome = 'Artur Saraiva',
        u2.bio = '| fortaleza, ce| ciência de dados • ufc',
        u2.privacidade = 'publico',
        u2.senha_hash = $senha_hash,
        u2.criado_em = datetime()
    SET u2.senha_hash = coalesce(u2.senha_hash, $senha_hash)

    MERGE (u3:User {user_id: 'u3'})
    ON CREATE SET
        u3.username = 'nikellysansil',
        u3.nome = 'Nikelly Santiago',
        u3.bio = 'Ciência de Dados 🎲',
        u3.privacidade = 'publico',
        u3.senha_hash = $senha_hash,
        u3.criado_em = datetime()
    SET u3.senha_hash = coalesce(u3.senha_hash, $senha_hash)

    MERGE (u4:User {user_id: 'u4'})
    ON CREATE SET
        u4.username = 'solucasepronto',
        u4.nome = 'Lucas',
        u4.bio = 'Fui mudar meu @ mas aparentemente todos os que têm Lucas no nome já tinham sido tomados. Então decidi pôr só Lucas e pronto. 🇧🇷📈🍽🛫🥂👷⚛️🎲🏝️',
        u4.privacidade = 'publico',
        u4.senha_hash = $senha_hash,
        u4.criado_em = datetime()
    SET u4.senha_hash = coalesce(u4.senha_hash, $senha_hash)

    MERGE (u5:User {user_id: 'u5'})
    ON CREATE SET
        u5.username = 'artur.garciasb',
        u5.nome = 'Artur Garcia',
        u5.bio = '𝓕𝓸𝓬𝓾𝓼 𝓸𝓷 𝔂𝓸𝓾𝓻𝓼𝓮𝓵𝓯 💡🧠',
        u5.privacidade = 'publico',
        u5.senha_hash = $senha_hash,
        u5.criado_em = datetime()
    SET u5.senha_hash = coalesce(u5.senha_hash, $senha_hash)

    // 2. Criar Topicos, Hashtags e Posts
    MERGE (t1:Topic {nome: 'Ciencia de Dados'})
    MERGE (t2:Topic {nome: 'Quero Férias'})
    MERGE (h1:Hashtag {tag: 'neo4j'})
    MERGE (h2:Hashtag {tag: 'datascience'})

    MERGE (p1:Post {post_id: 'p1'})
    ON CREATE SET
        p1.texto = 'Fazendo o trabalho de sistemas de armazenamento de dados não-relacionais. Modelando redes sociais com #Neo4j #DataScience',
        p1.visibilidade = 'publico',
        p1.criado_em = datetime()

    MERGE (p2:Post {post_id: 'p2'})
    ON CREATE SET
        p2.texto = 'Tive 2h de sono e vocês?',
        p2.visibilidade = 'publico',
        p2.criado_em = datetime()

    // 3. Criar Comentario
    MERGE (c1:Comment {comment_id: 'c1'})
    ON CREATE SET
        c1.texto = 'Eu também',
        c1.criado_em = datetime()

    // 4. Criar Anuncio e Evento iniciais
    MERGE (ad1:Advertisement {ad_id: 'ad_1'})
    ON CREATE SET
        ad1.titulo = 'Curso Avançado de Grafos com Neo4j',
        ad1.descricao = 'Domine Cypher, GDS e algoritmos de detecção de comunidades na prática.',
        ad1.url_destino = 'https://neo4j.com/graphacademy/',
        ad1.criado_em = datetime()

    MERGE (ev1:Event {event_id: 'ev_1'})
    ON CREATE SET
        ev1.titulo = 'Workshop de Bancos Não-Relacionais - UFC',
        ev1.data_evento = '2026-12-15 18:00',
        ev1.link_virtual = 'https://meet.google.com/exemplo-ufc'

    // 5. Criar Devices, Localizacao e Historico de Acesso Inicial
    MERGE (d1:Device {device_id: 'd1'})
    ON CREATE SET
        d1.tipo = 'mobile',
        d1.so = 'Android'

    MERGE (d2:Device {device_id: 'd2'})
    ON CREATE SET
        d2.tipo = 'desktop',
        d2.so = 'Linux'

    MERGE (l1:Location {location_id: 'loc_fortaleza'})
    ON CREATE SET
        l1.cidade = 'Fortaleza',
        l1.estado = 'CE',
        l1.pais = 'Brasil'

    MERGE (al1:AccessLog {log_id: 'log_init_1'})
    ON CREATE SET
        al1.timestamp = datetime(),
        al1.status = 'sucesso'

    MERGE (al2:AccessLog {log_id: 'log_init_2'})
    ON CREATE SET
        al2.timestamp = datetime(),
        al2.status = 'sucesso'

    // 6. Relacionamentos Sociais (Seguimento e Amizade Mutua)
    MERGE (u1)-[:FOLLOWS {timestamp: datetime(), status: 'ativo'}]->(u2)
    MERGE (u3)-[:FOLLOWS {timestamp: datetime(), status: 'ativo'}]->(u2)
    MERGE (u4)-[:FOLLOWS {timestamp: datetime(), status: 'ativo'}]->(u2)
    MERGE (u3)-[:FOLLOWS {timestamp: datetime(), status: 'ativo'}]->(u4)
    MERGE (u4)-[:FOLLOWS {timestamp: datetime(), status: 'ativo'}]->(u3)
    MERGE (u3)-[:FRIEND_OF {desde: datetime()}]->(u4)
    MERGE (u4)-[:FRIEND_OF {desde: datetime()}]->(u3)
    MERGE (u5)-[:FOLLOWS {timestamp: datetime(), status: 'ativo'}]->(u3)

    // 7. Publicacoes, Topicos, Hashtags, Anuncios e Eventos
    MERGE (u2)-[:POSTED {timestamp: datetime()}]->(p1)
    MERGE (p1)-[:HAS_TOPIC]->(t1)
    MERGE (p1)-[:HAS_HASHTAG]->(h1)
    MERGE (p1)-[:HAS_HASHTAG]->(h2)

    MERGE (u1)-[:POSTED {timestamp: datetime()}]->(p2)
    MERGE (p2)-[:HAS_TOPIC]->(t2)

    MERGE (ad1)-[:TARGETS_TOPIC]->(t1)
    MERGE (u2)-[:CREATED_EVENT {timestamp: datetime()}]->(ev1)
    MERGE (ev1)-[:AT_LOCATION]->(l1)

    // 8. Comentarios e Curtidas
    MERGE (u1)-[:LIKES {timestamp: datetime(), reaction: 'love'}]->(p1)
    MERGE (u3)-[:LIKES {timestamp: datetime(), reaction: 'love'}]->(p1)
    MERGE (u4)-[:LIKES {timestamp: datetime(), reaction: 'love'}]->(p1)
    MERGE (u1)-[:POSTED {timestamp: datetime()}]->(c1)
    MERGE (c1)-[:COMMENTS_ON {timestamp: datetime()}]->(p1)

    // 9. Associar Devices e Localizacao ao Usuario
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
        print("Constraints aplicadas e dados iniciais inseridos (senha padrão: 1234).")
    finally:
        db.close()