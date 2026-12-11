// GERENCIAMENTO DE USUÁRIOS, PERFIS E AUTENTICAÇÃO

-- name: listar_usuarios
// Lista todos os perfis cadastrados para selecao de sessao ou visao geral
MATCH (u:User)
RETURN u.user_id AS user_id,
       u.username AS username,
       u.nome AS nome,
       u.bio AS bio,
       u.privacidade AS privacidade
ORDER BY u.nome;

-- name: obter_usuario_auth
// Busca dados do usuario (incluindo senha_hash e bio) para validacao de login e acoes sensiveis
MATCH (u:User {username: toLower(trim($username))})
RETURN u.user_id AS user_id,
       u.username AS username,
       u.nome AS nome,
       u.bio AS bio,
       u.privacidade AS privacidade,
       u.senha_hash AS senha_hash;

-- name: criar_perfil
// Cria um novo perfil aplicando constraints de unicidade e propriedades obrigatorias
CREATE (u:User {
    user_id: $user_id,
    username: toLower(trim($username)),
    nome: trim($nome),
    bio: coalesce($bio, ''),
    privacidade: toLower(trim($privacidade)),
    senha_hash: $senha_hash,
    criado_em: datetime()
});

-- name: buscar_usuarios
// Pesquisa perfis por nome ou username, respeitando bloqueios e privacidade
MATCH (u:User {user_id: $user_id})
MATCH (buscado:User)
WHERE buscado <> u
  AND NOT (u)-[:BLOCKED]-(buscado)
  AND (
      toLower(buscado.nome) CONTAINS toLower(trim($termo))
      OR toLower(buscado.username) CONTAINS toLower(trim($termo))
  )
  AND (
      buscado.privacidade = 'publico'
      OR EXISTS((u)-[:FOLLOWS {status: 'ativo'}]->(buscado))
      OR toLower(buscado.username) = toLower(trim($termo))
  )
RETURN buscado.user_id AS user_id,
       buscado.username AS username,
       buscado.nome AS nome,
       buscado.bio AS bio,
       buscado.privacidade AS privacidade
ORDER BY buscado.nome;

-- name: obter_perfil_detalhado
// Retorna dados completos de um perfil, status de relacionamento e lista de seguidores (respeitando privacidade)
MATCH (u:User {user_id: $user_id})
MATCH (alvo:User {user_id: $alvo_id})
WHERE NOT (u)-[:BLOCKED]-(alvo)
OPTIONAL MATCH (u)-[f_out:FOLLOWS]->(alvo)
OPTIONAL MATCH (alvo)-[f_in:FOLLOWS {status: 'ativo'}]->(u)
OPTIONAL MATCH (u)-[m:MUTED]->(alvo)
WHERE m IS NULL OR m.expira_em IS NULL OR m.expira_em > datetime()
WITH u, alvo, f_out, f_in, m,
     (alvo = u OR alvo.privacidade = 'publico' OR f_out.status = 'ativo') AS pode_ver_conteudo
OPTIONAL MATCH (seg:User)-[:FOLLOWS {status: 'ativo'}]->(alvo)
WHERE pode_ver_conteudo AND NOT (u)-[:BLOCKED]-(seg)
RETURN alvo.user_id AS user_id,
       alvo.username AS username,
       alvo.nome AS nome,
       alvo.bio AS bio,
       alvo.privacidade AS privacidade,
       alvo.criado_em AS criado_em,
       f_out.status AS status_seguindo,
       (f_in IS NOT NULL) AS me_segue,
       (m IS NOT NULL) AS silenciado,
       pode_ver_conteudo,
       collect(DISTINCT CASE WHEN seg IS NOT NULL THEN {
           user_id: seg.user_id,
           username: seg.username,
           nome: seg.nome,
           privacidade: seg.privacidade
       } END) AS seguidores;


// GRAFO SOCIAL: SEGUIMENTO, AMIZADE MÚTUA, BLOQUEIO E SILENCIAMENTO

-- name: seguir_usuario
// Cria FOLLOWS ('pendente' se perfil privado, 'ativo' se publico) e promove para FRIEND_OF se reciproco
MATCH (u1:User {user_id: $seguidor_id}), (u2:User {user_id: $seguido_id})
WHERE u1 <> u2
  AND NOT (u1)-[:BLOCKED]-(u2)
WITH u1, u2,
     CASE WHEN u2.privacidade = 'privado' THEN 'pendente' ELSE 'ativo' END AS novo_status
MERGE (u1)-[f:FOLLOWS]->(u2)
ON CREATE SET
    f.timestamp = datetime(),
    f.status = novo_status
WITH u1, u2, f
FOREACH (_ IN CASE WHEN f.status = 'ativo' AND EXISTS((u2)-[:FOLLOWS {status: 'ativo'}]->(u1)) THEN [1] ELSE [] END |
    MERGE (u1)-[:FRIEND_OF {desde: datetime()}]->(u2)
    MERGE (u2)-[:FRIEND_OF {desde: datetime()}]->(u1)
)
RETURN f.status AS status;

-- name: aceitar_seguidor
// Aprova solicitacao pendente e cria amizade mutua (FRIEND_OF) caso ja siga o solicitante
MATCH (seguidor:User {user_id: $seguidor_id})-[f:FOLLOWS {status: 'pendente'}]->(seguido:User {user_id: $seguido_id})
WHERE NOT (seguidor)-[:BLOCKED]-(seguido)
SET f.status = 'ativo',
    f.timestamp = datetime()
WITH seguidor, seguido, f
FOREACH (_ IN CASE WHEN EXISTS((seguido)-[:FOLLOWS {status: 'ativo'}]->(seguidor)) THEN [1] ELSE [] END |
    MERGE (seguidor)-[:FRIEND_OF {desde: datetime()}]->(seguido)
    MERGE (seguido)-[:FRIEND_OF {desde: datetime()}]->(seguidor)
)
RETURN f.status AS status;

-- name: listar_solicitacoes_pendentes
// Lista pedidos de seguimento aguardando aprovacao de um perfil privado
MATCH (seguidor:User)-[f:FOLLOWS {status: 'pendente'}]->(u:User {user_id: $user_id})
WHERE NOT (u)-[:BLOCKED]-(seguidor)
RETURN seguidor.user_id AS user_id,
       seguidor.username AS username,
       seguidor.nome AS nome,
       f.timestamp AS timestamp
ORDER BY f.timestamp DESC;

-- name: parar_seguir
// Deixa de seguir um usuario e desfaz amizade mutua caso existisse
MATCH (u1:User {user_id: $seguidor_id}), (u2:User {user_id: $seguido_id})
OPTIONAL MATCH (u1)-[fr:FRIEND_OF]-(u2)
DELETE fr
WITH u1, u2
MATCH (u1)-[f:FOLLOWS]->(u2)
DELETE f;

-- name: remover_seguidor
// Remove um seguidor da propria base e desfaz amizade mutua caso existisse
MATCH (u1:User {user_id: $seguidor_id}), (u2:User {user_id: $seguido_id})
OPTIONAL MATCH (u1)-[fr:FRIEND_OF]-(u2)
DELETE fr
WITH u1, u2
MATCH (u2)-[f:FOLLOWS]->(u1)
DELETE f;

-- name: listar_seguidos_de
// Lista perfis seguidos por um usuario, respeitando privacidade do perfil e bloqueios
MATCH (u:User {user_id: $user_id})
MATCH (perfil:User {user_id: $perfil_id})
WHERE NOT (u)-[:BLOCKED]-(perfil)
  AND (
      perfil = u
      OR perfil.privacidade = 'publico'
      OR EXISTS((u)-[:FOLLOWS {status: 'ativo'}]->(perfil))
  )
MATCH (perfil)-[:FOLLOWS {status: 'ativo'}]->(seguido:User)
WHERE NOT (u)-[:BLOCKED]-(seguido)
RETURN seguido.user_id AS user_id,
       seguido.username AS username,
       seguido.nome AS nome,
       seguido.bio AS bio,
       seguido.privacidade AS privacidade
ORDER BY seguido.nome;

-- name: bloquear
// Encerra qualquer vinculo FOLLOWS/FRIEND_OF em ambas as direcoes e registra BLOCKED
MATCH (u1:User {user_id: $bloqueador_id}), (u2:User {user_id: $bloqueado_id})
WHERE u1 <> u2
OPTIONAL MATCH (u1)-[f:FOLLOWS]-(u2)
DELETE f
WITH u1, u2
OPTIONAL MATCH (u1)-[fr:FRIEND_OF]-(u2)
DELETE fr
WITH u1, u2
MERGE (u1)-[b:BLOCKED]->(u2)
ON CREATE SET
    b.timestamp = datetime(),
    b.motivo = coalesce($motivo, '');

-- name: desbloquear
// Remove o bloqueio entre dois usuarios
MATCH (u1:User {user_id: $bloqueador_id})-[b:BLOCKED]->(u2:User {user_id: $bloqueado_id})
DELETE b;

-- name: mutar
// Silencia um usuario sem deixar de segui-lo
MATCH (u1:User {user_id: $mutador_id}), (u2:User {user_id: $mutado_id})
WHERE u1 <> u2
MERGE (u1)-[m:MUTED]->(u2)
SET m.timestamp = datetime(),
    m.duracao = coalesce($duracao, 'indeterminado'),
    m.expira_em = CASE $duracao
        WHEN '24 horas' THEN datetime() + duration('P1D')
        WHEN '7 dias' THEN datetime() + duration('P7D')
        WHEN '30 dias' THEN datetime() + duration('P30D')
        ELSE null
    END;

-- name: desmutar
// Reativa a exibicao de posts de um usuario silenciado
MATCH (u1:User {user_id: $mutador_id})-[m:MUTED]->(u2:User {user_id: $mutado_id})
DELETE m;

-- name: listar_bloqueados_e_mutados
// Retorna listas de usuarios bloqueados e silenciados para gerenciamento na interface
MATCH (u:User {user_id: $user_id})
OPTIONAL MATCH (u)-[b:BLOCKED]->(bloq:User)
OPTIONAL MATCH (u)-[m:MUTED]->(mut:User)
RETURN collect(DISTINCT {user_id: bloq.user_id, username: bloq.username, nome: bloq.nome, motivo: b.motivo}) AS bloqueados,
       collect(DISTINCT {user_id: mut.user_id, username: mut.username, nome: mut.nome, duracao: m.duracao}) AS mutados;


// CONTEÚDO, FEED E ENGAJAMENTO (POSTS, MÍDIAS, COMENTÁRIOS, CURTIDAS, REPOSTS)

-- name: listar_marcaveis
// Lista perfis publicos e usuarios com seguimento ativo (sem bloqueio) para marcacao em posts
MATCH (u:User {user_id: $user_id})
MATCH (m:User)
WHERE m <> u
  AND NOT (u)-[:BLOCKED]-(m)
  AND (
      m.privacidade = 'publico'
      OR EXISTS((u)-[:FOLLOWS {status: 'ativo'}]->(m))
      OR EXISTS((m)-[:FOLLOWS {status: 'ativo'}]->(u))
  )
RETURN m.user_id AS user_id,
       m.username AS username,
       m.nome AS nome
ORDER BY m.nome;

-- name: obter_feed
// Retorna posts visiveis ao usuario, filtrando bloqueados, mutados e respeitando perfis privados
MATCH (u:User {user_id: $user_id})
MATCH (autor:User)-[:POSTED]->(p:Post)
WHERE NOT (u)-[:BLOCKED]-(autor)
  AND NOT p:Advertisement
  AND NOT EXISTS {
      MATCH (u)-[m:MUTED]->(autor)
      WHERE m.expira_em IS NULL OR m.expira_em > datetime()
  }
  AND (
      autor = u
      OR EXISTS((u)-[:FOLLOWS {status: 'ativo'}]->(autor))
  )
OPTIONAL MATCH (p)-[:HAS_TOPIC]->(t:Topic)
OPTIONAL MATCH (p)-[:HAS_HASHTAG]->(h:Hashtag)
OPTIONAL MATCH (p)-[:HAS_MEDIA]->(m:Media)
OPTIONAL MATCH (marc:User)-[:TAGGED_IN]->(p)
WHERE marc IS NULL OR NOT (u)-[:BLOCKED]-(marc)
RETURN p.post_id AS post_id,
       p.texto AS texto,
       p.criado_em AS criado_em,
       autor.user_id AS autor_id,
       autor.username AS autor_username,
       autor.nome AS autor_nome,
       t.nome AS topico,
       collect(DISTINCT h.tag) AS hashtags,
       collect(DISTINCT marc.username) AS marcados,
       collect(DISTINCT {media_id: m.media_id, tipo: m.tipo, url: m.url}) AS midias
ORDER BY p.criado_em DESC;

-- name: listar_posts_usuario
// Lista os posts de um usuario especifico se o perfil for publico ou se o visitante for seguidor ativo
MATCH (u:User {user_id: $user_id})
MATCH (alvo:User {user_id: $alvo_id})-[:POSTED]->(p:Post)
WHERE NOT (u)-[:BLOCKED]-(alvo)
  AND NOT p:Advertisement
  AND (
      alvo = u
      OR alvo.privacidade = 'publico'
      OR EXISTS((u)-[:FOLLOWS {status: 'ativo'}]->(alvo))
  )
OPTIONAL MATCH (p)-[:HAS_TOPIC]->(t:Topic)
OPTIONAL MATCH (p)-[:HAS_HASHTAG]->(h:Hashtag)
OPTIONAL MATCH (p)-[:HAS_MEDIA]->(m:Media)
OPTIONAL MATCH (marc:User)-[:TAGGED_IN]->(p)
WHERE marc IS NULL OR NOT (u)-[:BLOCKED]-(marc)
RETURN p.post_id AS post_id,
       p.texto AS texto,
       p.criado_em AS criado_em,
       alvo.user_id AS autor_id,
       alvo.username AS autor_username,
       alvo.nome AS autor_nome,
       t.nome AS topico,
       collect(DISTINCT h.tag) AS hashtags,
       collect(DISTINCT marc.username) AS marcados,
       collect(DISTINCT {media_id: m.media_id, tipo: m.tipo, url: m.url}) AS midias
ORDER BY p.criado_em DESC;

-- name: obter_compartilhamentos
// Retorna reposts realizados na rede, respeitando bloqueios, silenciamentos com expiracao e seguimento
MATCH (u:User {user_id: $user_id})
MATCH (sharer:User)-[s:SHARES]->(p:Post)<-[:POSTED]-(autor:User)
WHERE NOT (u)-[:BLOCKED]-(sharer)
  AND NOT (u)-[:BLOCKED]-(autor)
  AND NOT EXISTS {
      MATCH (u)-[m1:MUTED]->(sharer)
      WHERE m1.expira_em IS NULL OR m1.expira_em > datetime()
  }
  AND NOT EXISTS {
      MATCH (u)-[m2:MUTED]->(autor)
      WHERE m2.expira_em IS NULL OR m2.expira_em > datetime()
  }
  AND (
      autor = u
      OR EXISTS((u)-[:FOLLOWS {status: 'ativo'}]->(autor))
  )
RETURN p.post_id AS post_id,
       p.texto AS texto,
       autor.username AS autor_username,
       autor.nome AS autor_nome,
       sharer.user_id AS sharer_id,
       sharer.username AS compartilhado_por,
       s.comentario AS comentario_repost,
       s.timestamp AS data_compartilhamento
ORDER BY s.timestamp DESC;

-- name: postar
// Cria publicacao e vincula opcionalmente Topico, Hashtags, Marcacoes e Midias
MATCH (u:User {user_id: $user_id})
CREATE (p:Post {
    post_id: $post_id,
    texto: $texto,
    criado_em: datetime()
})
CREATE (u)-[:POSTED {timestamp: datetime()}]->(p)

WITH u, p
FOREACH (_ IN CASE WHEN $topico IS NOT NULL AND trim($topico) <> '' THEN [1] ELSE [] END |
    MERGE (t:Topic {nome: trim($topico)})
    MERGE (p)-[:HAS_TOPIC]->(t)
)

WITH u, p
FOREACH (tag IN coalesce($hashtags, []) |
    MERGE (h:Hashtag {tag: toLower(trim(tag))})
    MERGE (p)-[:HAS_HASHTAG]->(h)
)

WITH u, p
OPTIONAL MATCH (m:User)
WHERE m.user_id IN coalesce($marcados_ids, [])
  AND m <> u
  AND NOT (u)-[:BLOCKED]-(m)
  AND (
      m.privacidade = 'publico'
      OR EXISTS((u)-[:FOLLOWS {status: 'ativo'}]->(m))
      OR EXISTS((m)-[:FOLLOWS {status: 'ativo'}]->(u))
  )
FOREACH (_ IN CASE WHEN m IS NOT NULL THEN [1] ELSE [] END |
    MERGE (m)-[:TAGGED_IN {timestamp: datetime()}]->(p)
)

WITH u, p
FOREACH (midia IN coalesce($midias, []) |
    CREATE (m:Media {
        media_id: midia.media_id,
        tipo: midia.tipo,
        url: midia.url,
        criado_em: datetime()
    })
    CREATE (p)-[:HAS_MEDIA {ordem: coalesce(midia.ordem, 1)}]->(m)
)

WITH DISTINCT u, p
OPTIONAL MATCH (u)-[:MEMBER_OF]->(c:Community)
FOREACH (_ IN CASE WHEN coalesce($patrocinado, false) = true THEN [1] ELSE [] END |
    SET p:Advertisement,
        p.ad_id = coalesce($ad_id, p.post_id),
        p.url_destino = trim($url_destino)
    FOREACH (__ IN CASE WHEN c IS NOT NULL THEN [1] ELSE [] END |
        MERGE (p)-[:MEMBER_OF]->(c)
    )
)
RETURN DISTINCT p.post_id AS post_id;

-- name: comentar
// Cria comentario em um post e extrai hashtags opcionais
MATCH (autor_post:User)-[:POSTED]->(p:Post {post_id: $post_id})
MATCH (u:User {user_id: $user_id})
WHERE NOT (u)-[:BLOCKED]-(autor_post)
CREATE (c:Comment {
    comment_id: $comment_id,
    texto: $texto,
    criado_em: datetime()
})
CREATE (u)-[:POSTED {timestamp: datetime()}]->(c)
CREATE (c)-[:COMMENTS_ON {timestamp: datetime()}]->(p)
WITH c
FOREACH (tag IN coalesce($hashtags, []) |
    MERGE (h:Hashtag {tag: toLower(trim(tag))})
    MERGE (c)-[:HAS_HASHTAG]->(h)
)
RETURN c.comment_id AS comment_id;

-- name: compartilhar
// Registra repost de um post publico ou de perfil seguido (sem bloqueio)
MATCH (autor_post:User)-[:POSTED]->(p:Post {post_id: $post_id})
MATCH (u:User {user_id: $user_id})
WHERE NOT (u)-[:BLOCKED]-(autor_post)
  AND (
      autor_post = u
      OR autor_post.privacidade = 'publico'
      OR EXISTS((u)-[:FOLLOWS {status: 'ativo'}]->(autor_post))
  )
MERGE (u)-[s:SHARES]->(p)
SET s.timestamp = datetime(),
    s.comentario = coalesce($comentario, '')
RETURN p.post_id AS post_id;

-- name: like_post
// Registra ou atualiza reacao de curtida em um Post
MATCH (autor:User)-[:POSTED]->(p1:Post {post_id: $post_id})
MATCH (u1:User {user_id: $user_id})
WHERE NOT (u1)-[:BLOCKED]-(autor)
MERGE (u1)-[l:LIKES]->(p1)
SET l.timestamp = datetime(),
    l.reaction = coalesce($reacao, 'like');

-- name: descurtir_post
// Remove a curtida de um usuario em um Post
MATCH (u1:User {user_id: $user_id})-[l:LIKES]->(p1:Post {post_id: $post_id})
DELETE l;

-- name: like_comment
// Registra ou atualiza reacao de curtida em um Comment
MATCH (autor:User)-[:POSTED]->(c1:Comment {comment_id: $comment_id})
MATCH (u1:User {user_id: $user_id})
WHERE NOT (u1)-[:BLOCKED]-(autor)
MERGE (u1)-[l:LIKES]->(c1)
SET l.timestamp = datetime(),
    l.reaction = coalesce($reacao, 'like');

-- name: like_advertisement
// Registra ou atualiza reacao de curtida em um Advertisement
MATCH (a1:Advertisement {ad_id: $ad_id})
MATCH (u1:User {user_id: $user_id})
MERGE (u1)-[l:LIKES]->(a1)
SET l.timestamp = datetime(),
    l.reaction = coalesce($reacao, 'like');

-- name: obter_curtidas_post
// Lista curtidas de um post (mais recentes primeiro), omitindo usuarios bloqueados
MATCH (u:User {user_id: $user_id})
MATCH (curtidor:User)-[l:LIKES]->(p:Post {post_id: $post_id})
WHERE NOT (u)-[:BLOCKED]-(curtidor)
RETURN curtidor.user_id AS user_id,
       curtidor.username AS username,
       curtidor.nome AS nome,
       l.reaction AS reacao,
       l.timestamp AS timestamp
ORDER BY l.timestamp DESC;

-- name: obter_comentarios_post
// Lista comentarios de um post, omitindo autores bloqueados
MATCH (u:User {user_id: $user_id})
MATCH (autor_c:User)-[:POSTED]->(c:Comment)-[:COMMENTS_ON]->(p:Post {post_id: $post_id})
WHERE NOT (u)-[:BLOCKED]-(autor_c)
RETURN c.comment_id AS comment_id,
       c.texto AS texto,
       c.criado_em AS criado_em,
       autor_c.user_id AS autor_id,
       autor_c.username AS autor_username,
       autor_c.nome AS autor_nome
ORDER BY c.criado_em DESC;

-- name: registrar_visualizacao
// Registra ou incrementa contagem de visualizacoes de um Post por um usuario
MATCH (u:User {user_id: $user_id}), (p:Post {post_id: $post_id})
MERGE (u)-[v:VIEWED]->(p)
ON CREATE SET
    v.timestamp = datetime(),
    v.contagem = 1
ON MATCH SET
    v.timestamp = datetime(),
    v.contagem = coalesce(v.contagem, 1) + 1;


// EVENTOS E PARTICIPAÇÕES

-- name: criar_evento
// Cria um evento virtual ou presencial (com Location opcional)
MATCH (u:User {user_id: $user_id})
CREATE (e:Event {
    event_id: $event_id,
    titulo: $titulo,
    data_evento: $data_evento,
    link_virtual: coalesce($link_virtual, '')
})
CREATE (u)-[:CREATED_EVENT {timestamp: datetime()}]->(e)
WITH e
OPTIONAL MATCH (l:Location {location_id: $location_id})
FOREACH (_ IN CASE WHEN $location_id IS NOT NULL AND trim($location_id) <> '' THEN [1] ELSE [] END |
    MERGE (e)-[:AT_LOCATION]->(l)
)
RETURN e.event_id AS event_id;

-- name: listar_eventos
// Lista eventos disponiveis e o status de participacao do usuario logado
MATCH (criador:User)-[:CREATED_EVENT]->(e:Event)
MATCH (u:User {user_id: $user_id})
WHERE NOT (u)-[:BLOCKED]-(criador)
OPTIONAL MATCH (e)-[:AT_LOCATION]->(l:Location)
OPTIONAL MATCH (u)-[att:ATTENDS]->(e)
RETURN e.event_id AS event_id,
       e.titulo AS titulo,
       e.data_evento AS data_evento,
       e.link_virtual AS link_virtual,
       criador.nome AS criador_nome,
       l.cidade AS cidade,
       att.status AS meu_status
ORDER BY e.data_evento ASC;

-- name: participar_evento
// Confirma ou atualiza status de presenca em um evento
MATCH (u:User {user_id: $user_id}), (e:Event {event_id: $event_id})
MERGE (u)-[a:ATTENDS]->(e)
SET a.status = $status,
    a.timestamp = datetime()
RETURN a.status AS status;


// RECOMENDAÇÕES BASEADAS EM COMUNIDADES (LOUVAIN) E AFINIDADE (SIMILAR_TO)

-- name: listar_recomendacoes_perfis
// Sugere perfis da mesma comunidade Louvain ordenados pela afinidade [:SIMILAR_TO]
MATCH (u:User {user_id: $user_id})-[:MEMBER_OF]->(c:Community)<-[:MEMBER_OF]-(sugerido:User)
WHERE sugerido <> u
  AND NOT (u)-[:BLOCKED]-(sugerido)
  AND NOT (u)-[:FOLLOWS]->(sugerido)
OPTIONAL MATCH (u)-[sim:SIMILAR_TO]->(sugerido)
WITH sugerido, sim,
     head(collect(DISTINCT {id: c.community_id, nome: c.nome})) AS comunidade
RETURN sugerido.user_id AS user_id,
       sugerido.username AS username,
       sugerido.nome AS nome,
       sugerido.bio AS bio,
       comunidade.id AS community_id,
       comunidade.nome AS comunidade_nome,
       coalesce(sim.score, 0.0) AS afinidade,
       sim.motivo AS motivo_afinidade
ORDER BY afinidade DESC, sugerido.nome ASC
LIMIT 5;

-- name: listar_recomendacoes_posts
// Sugere posts organicos nao visualizados da mesma comunidade Louvain, ordenados pela afinidade com o autor
MATCH (u:User {user_id: $user_id})-[:MEMBER_OF]->(c:Community)<-[:MEMBER_OF]-(p:Post)
MATCH (autor:User)-[:POSTED]->(p)
WHERE autor <> u
  AND NOT p:Advertisement
  AND NOT (u)-[:BLOCKED]-(autor)
  AND NOT EXISTS {
      MATCH (u)-[m:MUTED]->(autor)
      WHERE m.expira_em IS NULL OR m.expira_em > datetime()
  }
  AND NOT (u)-[:VIEWED]->(p)
  AND (
      autor.privacidade = 'publico'
      OR EXISTS((u)-[:FOLLOWS {status: 'ativo'}]->(autor))
  )
OPTIONAL MATCH (u)-[sim:SIMILAR_TO]->(autor)
OPTIONAL MATCH (p)-[:HAS_TOPIC]->(t:Topic)
WITH p, autor, t, sim,
     head(collect(DISTINCT {id: c.community_id, nome: c.nome})) AS comunidade
RETURN p.post_id AS post_id,
       p.texto AS texto,
       p.criado_em AS criado_em,
       autor.user_id AS autor_id,
       autor.username AS autor_username,
       autor.nome AS autor_nome,
       t.nome AS topico,
       comunidade.id AS community_id,
       comunidade.nome AS comunidade_nome,
       coalesce(sim.score, 0.0) AS afinidade
ORDER BY afinidade DESC, p.criado_em DESC
LIMIT 5;

-- name: listar_anuncios_sugeridos
// Sugere posts patrocinados (:Post:Advertisement) da mesma comunidade Louvain, ordenados pela afinidade com o anunciante
MATCH (u:User {user_id: $user_id})-[:MEMBER_OF]->(c:Community)<-[:MEMBER_OF]-(p:Post:Advertisement)
MATCH (autor:User)-[:POSTED]->(p)
WHERE NOT (u)-[:BLOCKED]-(autor)
OPTIONAL MATCH (u)-[sim:SIMILAR_TO]->(autor)
OPTIONAL MATCH (p)-[:HAS_MEDIA]->(m:Media)
WITH p, autor, sim,
     head(collect(DISTINCT {id: c.community_id, nome: c.nome})) AS comunidade,
     collect(DISTINCT CASE WHEN m IS NOT NULL THEN {media_id: m.media_id, tipo: m.tipo, url: m.url} END) AS midias
RETURN p.post_id AS post_id,
       p.ad_id AS ad_id,
       p.texto AS texto,
       p.url_destino AS url_destino,
       autor.nome AS autor_nome,
       autor.username AS autor_username,
       comunidade.nome AS comunidade_nome,
       midias,
       coalesce(sim.score, 0.0) AS afinidade
ORDER BY afinidade DESC, p.criado_em DESC
LIMIT 3;


// AUDITORIA DE SEGURANÇA, DISPOSITIVOS E HISTÓRICO DE ACESSO

-- name: registrar_login
// Registra log de acesso e detecta dispositivo ou localizacao inedita para alerta de seguranca
MATCH (u:User {user_id: $user_id})
WITH u,
     NOT EXISTS((u)-[:USES_DEVICE]->(:Device {device_id: $device_id})) AS dispositivo_novo,
     NOT EXISTS((u)-[:LOCATED_IN]->(:Location {location_id: $location_id})) AS local_novo
MERGE (d:Device {device_id: $device_id})
ON CREATE SET
    d.tipo = $tipo_dev,
    d.so = $so
MERGE (l:Location {location_id: $location_id})
ON CREATE SET
    l.cidade = $cidade,
    l.estado = $estado,
    l.pais = $pais
CREATE (al:AccessLog {log_id: $log_id, timestamp: datetime(), status: 'sucesso'})
CREATE (u)-[:LOGGED_IN]->(al)
CREATE (al)-[:FROM_DEVICE]->(d)
CREATE (al)-[:AT_LOCATION]->(l)
MERGE (u)-[:USES_DEVICE]->(d)
MERGE (u)-[:LOCATED_IN]->(l)
RETURN (dispositivo_novo OR local_novo) AS alerta_seguranca,
       dispositivo_novo,
       local_novo;

-- name: remover_dispositivo
// Desvincula um dispositivo confiavel mediante confirmacao da senha do perfil
MATCH (u:User {user_id: $user_id})-[rel:USES_DEVICE]->(d:Device {device_id: $device_id})
WHERE u.senha_hash = $senha_hash
DELETE rel
RETURN d.device_id AS device_id_removido;

-- name: listar_historico_acesso
// Lista linha do tempo de logins com detalhes do dispositivo e localizacao
MATCH (u:User {user_id: $user_id})-[:LOGGED_IN]->(al:AccessLog)
OPTIONAL MATCH (al)-[:FROM_DEVICE]->(d:Device)
OPTIONAL MATCH (al)-[:AT_LOCATION]->(l:Location)
RETURN al.log_id AS log_id,
       al.timestamp AS timestamp,
       al.status AS status,
       d.tipo AS dispositivo,
       d.so AS so,
       l.cidade AS cidade,
       l.estado AS estado,
       l.pais AS pais
ORDER BY al.timestamp DESC;