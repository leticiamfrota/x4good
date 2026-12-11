import streamlit as st
from pathlib import Path
import sys
import base64

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.database import Neo4jConnection, load_queries
from src.recommender import LouvainRecommender
from src.repositories import (
    ContentRepository,
    EventRepository,
    RecommendationRepository,
    SecurityRepository,
    SocialRepository,
    UserRepository,
)

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

# ============================================================================
# CONFIGURAÇÃO DA PÁGINA E INICIALIZAÇÃO DE RECURSOS
# ============================================================================
st.set_page_config(
    page_title="x4good • Neo4j",
    layout="wide",
)


@st.cache_resource
def init_backend():
    """Mantém a conexão com o Neo4j AuraDB e o dicionário de queries em cache."""
    db = Neo4jConnection()
    queries = load_queries("cypher/queries.cypher")
    return db, queries


db, queries = init_backend()
user_repo = UserRepository(db, queries)
social_repo = SocialRepository(db, queries)
content_repo = ContentRepository(db, queries)
event_repo = EventRepository(db, queries)
rec_repo = RecommendationRepository(db, queries)
sec_repo = SecurityRepository(db, queries)
recommender = LouvainRecommender(db)

# Estado inicial da sessão
if "usuario" not in st.session_state:
    st.session_state["usuario"] = None
if "alerta_login" not in st.session_state:
    st.session_state["alerta_login"] = None
if "dispositivo_atual" not in st.session_state:
    st.session_state["dispositivo_atual"] = None


def formatar_data(dt) -> str:
    if hasattr(dt, "strftime"):
        return dt.strftime("%d/%m/%Y %H:%M")
    return str(dt or "")


# ============================================================================
# TELA 1: LOGIN E CADASTRO DE PERFIL (COM TELEMETRIA DE DISPOSITIVO/LOCAL)
# ============================================================================
def render_auth():
    st.title("x4good")
    st.caption("Rede Social Orientada a Grafos • Neo4j AuraDB + Algoritmo Louvain")

    tab_login, tab_cadastro = st.tabs(["Entrar", "Criar Conta"])

    with tab_login:
        with st.form("form_login"):
            col1, col2 = st.columns(2)
            with col1:
                username = st.text_input("Username", placeholder="ex: leticia_m_frota")
                senha = st.text_input("Senha", type="password", placeholder="Senha padrão do seed: 1234")
            with col2:
                st.markdown("**Contexto de Acesso (Auditoria de Segurança)**")
                dispositivo = st.selectbox(
                    "Dispositivo",
                    [
                        ("d1", "mobile", "Android"),
                        ("d2", "desktop", "Linux"),
                        ("d_novo_99", "desktop", "Windows 11 (Inédito)"),
                    ],
                    format_func=lambda x: f"{x[0]} • {x[1].capitalize()} ({x[2]})",
                )
                localizacao = st.selectbox(
                    "Localização",
                    [
                        ("loc_fortaleza", "Fortaleza", "CE", "Brasil"),
                        ("loc_sobral", "Sobral", "CE", "Brasil (Inédita)"),
                        ("loc_sp", "São Paulo", "SP", "Brasil (Inédita)"),
                    ],
                    format_func=lambda x: f"{x[1]} - {x[2]} ({x[3]})",
                )

            submitted = st.form_submit_button("Entrar", type="primary", use_container_width=True)
            if submitted:
                user = user_repo.autenticar(username, senha)
                if not user:
                    st.error("Username ou senha inválidos.")
                else:
                    alerta = sec_repo.registrar_login(
                        user_id=user["user_id"],
                        device_id=dispositivo[0],
                        tipo_dev=dispositivo[1],
                        so=dispositivo[2],
                        location_id=localizacao[0],
                        cidade=localizacao[1],
                        estado=localizacao[2],
                        pais=localizacao[3].replace(" (Inédita)", ""),
                    )
                    st.session_state["usuario"] = user
                    st.session_state["alerta_login"] = alerta
                    st.session_state["dispositivo_atual"] = dispositivo[0]
                    st.rerun()

    with tab_cadastro:
        with st.form("form_cadastro"):
            novo_nome = st.text_input("Nome completo")
            novo_user = st.text_input("Username (sem @)")
            nova_bio = st.text_area("Bio", placeholder="Conte um pouco sobre você...")
            nova_priv = st.selectbox("Privacidade do perfil", ["publico", "privado"])
            nova_senha = st.text_input("Senha (mínimo 4 caracteres)", type="password")

            if st.form_submit_button("Cadastrar Perfil", type="primary", use_container_width=True):
                try:
                    user_repo.criar_perfil(
                        username=novo_user,
                        nome=novo_nome,
                        senha=nova_senha,
                        bio=nova_bio,
                        privacidade=nova_priv,
                    )
                    st.success("Perfil criado com sucesso! Faça login na aba ao lado.")
                except Exception as exc:
                    st.error(f"Erro ao criar perfil: {exc}")


# ============================================================================
# TELA 2: FEED PRINCIPAL + RECOMENDAÇÕES LOUVAIN
# ============================================================================
def render_feed(user: dict):
    uid = user["user_id"]
    col_feed, col_rec = st.columns([2.2, 1], gap="large")

    # --- COLUNA ESQUERDA: PUBLICAR E TIMELINE ---
    with col_feed:
        st.subheader("Publicar no Feed")
        todos_usuarios = [u for u in user_repo.listar_usuarios() if u["user_id"] != uid]

        with st.form("form_postar", clear_on_submit=True):
            texto = st.text_area(
                "O que você está pensando?",
                placeholder="Escreva sua mensagem usando #hashtags...",
                height=90,
            )
            c1, c2 = st.columns(2)
            with c1:
                topico = st.text_input("Tópico (opcional)", placeholder="Ex: Ciencia de Dados")
                patrocinado = st.checkbox("📢 Publicar como conteúdo patrocinado")
                url_destino = st.text_input(
                    "URL de destino (obrigatória se patrocinado)",
                    placeholder="https://...",
                )
            with c2:
                marcados = st.multiselect(
                    "Marcar pessoas (opcional)",
                    options=todos_usuarios,
                    format_func=lambda u: f"{u['nome']} (@{u['username']})",
                )
                arquivo_local = st.file_uploader(
                    "Enviar imagem ou vídeo do computador",
                    type=["png", "jpg", "jpeg", "webp", "gif", "mp4", "webm", "mov"],
                )
                midia_url = st.text_input("Ou cole uma URL externa (opcional)", placeholder="https://...")

            if st.form_submit_button("Publicar", type="primary"):
                try:
                    midias = []

                    # 1. Prioriza arquivo enviado diretamente do computador
                    if arquivo_local is not None:
                        mime = arquivo_local.type or ""
                        dados_bytes = arquivo_local.getvalue()

                        if mime.startswith("image/"):
                            b64 = base64.b64encode(dados_bytes).decode("utf-8")
                            data_uri = f"data:{mime};base64,{b64}"
                            midias.append({"tipo": "imagem", "url": data_uri})

                        elif mime.startswith("video/"):
                            destino = UPLOAD_DIR / f"{uid}_{arquivo_local.name}"
                            destino.write_bytes(dados_bytes)
                            midias.append({"tipo": "video", "url": str(destino)})

                    # 2. Caso contrário, usa a URL externa se foi preenchida
                    elif midia_url.strip():
                        eh_video = any(
                            midia_url.lower().endswith(ext) for ext in (".mp4", ".webm", ".mov")
                        )
                        midias.append(
                            {
                                "tipo": "video" if eh_video else "imagem",
                                "url": midia_url.strip(),
                            }
                        )

                    content_repo.postar(
                        user_id=uid,
                        texto=texto,
                        topico=topico,
                        marcados_ids=[m["user_id"] for m in marcados],
                        midias=midias,
                        patrocinado=patrocinado,
                        url_destino=url_destino,
                    )
                    st.success("Publicação criada!")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

        st.divider()
        st.subheader("Linha do Tempo")

        posts = content_repo.obter_feed(uid)
        if not posts:
            st.info("Nenhuma publicação visível no momento.")

        for post in posts:
            pid = post["post_id"]
            with st.container(border=True):
                cab1, cab2 = st.columns([4, 1])
                with cab1:
                    st.markdown(f"**{post['autor_nome']}** `@{post['autor_username']}`")
                with cab2:
                    st.caption(formatar_data(post["criado_em"]))

                if post.get("topico"):
                    st.caption(f"📌 Tópico: **{post['topico']}**")

                st.write(post["texto"])

                # Renderiza imagens e vídeos associados ao post
                for midia in post.get("midias", []):
                    url = midia.get("url")
                    tipo = midia.get("tipo", "imagem")
                    if not url:
                        continue
                    try:
                        if tipo == "video" or any(
                            url.lower().endswith(ext) for ext in (".mp4", ".webm", ".mov")
                        ):
                            st.video(url)
                        else:
                            st.image(url, width=480)
                    except Exception:
                        st.warning(f"Mídia indisponível: {url}")

                if post.get("hashtags"):
                    st.caption(" ".join(f"`#{tag}`" for tag in post["hashtags"]))

                curtidas = content_repo.obter_curtidas_post(uid, pid)
                comentarios = content_repo.obter_comentarios_post(uid, pid)
                ja_curtiu = any(c["user_id"] == uid for c in curtidas)

                # Barra de ações do post
                a1, a2, a3, a4 = st.columns(4)
                with a1:
                    if ja_curtiu:
                        if st.button(f"💔 Descurtir ({len(curtidas)})", key=f"unlike_{pid}"):
                            content_repo.descurtir_post(uid, pid)
                            st.rerun()
                    else:
                        if st.button(f"❤️ Curtir ({len(curtidas)})", key=f"like_{pid}"):
                            content_repo.like_post(uid, pid, reacao="love")
                            st.rerun()
                with a2:
                    if st.button("🔁 Repostar", key=f"share_{pid}"):
                        try:
                            content_repo.compartilhar(uid, pid)
                            st.toast("Post compartilhado!")
                        except Exception as exc:
                            st.error(str(exc))
                with a3:
                    if st.button("👁️ Marcar Visto", key=f"view_{pid}"):
                        content_repo.registrar_visualizacao(uid, pid)
                        st.toast("Visualização registrada no grafo.")
                with a4:
                    st.caption(f"💬 {len(comentarios)} comentários")

                with st.expander(f"Ver / Adicionar comentários ({len(comentarios)})"):
                    for com in comentarios:
                        st.markdown(
                            f"- **{com['autor_nome']}** (`@{com['autor_username']}`): {com['texto']}"
                        )
                    with st.form(f"form_com_{pid}", clear_on_submit=True):
                        txt_com = st.text_input("Escreva um comentário...", key=f"in_com_{pid}")
                        if st.form_submit_button("Comentar"):
                            try:
                                content_repo.comentar(uid, pid, txt_com)
                                st.rerun()
                            except Exception as exc:
                                st.error(str(exc))

        # Seção de Reposts
        reposts = content_repo.obter_compartilhamentos(uid)
        if reposts:
            st.divider()
            st.subheader("🔁 Compartilhamentos Recentes")
            for rep in reposts[:5]:
                with st.container(border=True):
                    st.caption(
                        f"🔁 **@{rep['compartilhado_por']}** repostou de **{rep['autor_nome']}** (`@{rep['autor_username']}`)"
                    )
                    st.write(rep["texto"])

    # --- COLUNA DIREITA: RECOMENDAÇÕES BASEADAS EM COMUNIDADES LOUVAIN ---
    with col_rec:
        st.subheader("🧭 Descobertas (Louvain)")
        if st.button("🔄 Recalcular Comunidades", use_container_width=True):
            metricas = recommender.executar_clusterizacao()
            st.toast(
                f"Louvain: {metricas['comunidades']} comunidades | "
                f"Modularidade: {metricas['modularidade']} | "
                f"Afinidades: {metricas.get('pares_similares', 0)}"
            )
            st.rerun()

        # 1. Perfis Recomendados
        st.markdown("#### Perfis na sua Comunidade")
        perfis_rec = rec_repo.listar_recomendacoes_perfis(uid)
        if not perfis_rec:
            st.caption("Nenhuma sugestão de perfil no momento.")
        for idx, p_rec in enumerate(perfis_rec):
            with st.container(border=True):
                st.markdown(f"**{p_rec['nome']}** `@{p_rec['username']}`")
                st.caption(f"Cluster: {p_rec['comunidade_nome']}")
                if p_rec.get("afinidade", 0) > 0:
                    pct = int(round(p_rec["afinidade"] * 100))
                    st.caption(f"✨ {pct}% de afinidade • {p_rec.get('motivo_afinidade', '')}")
                if p_rec.get("bio"):
                    st.caption(p_rec["bio"])
                if st.button("Seguir", key=f"rec_follow_{p_rec['user_id']}_{idx}"):
                    status = social_repo.seguir_usuario(uid, p_rec["user_id"])
                    st.toast(f"Status: {status}")
                    st.rerun()

        # 2. Posts Recomendados
        st.markdown("#### Posts Sugeridos")
        posts_rec = rec_repo.listar_recomendacoes_posts(uid)
        if not posts_rec:
            st.caption("Nenhum post inédito sugerido.")
        for idx, pr in enumerate(posts_rec):
            with st.container(border=True):
                st.caption(f"Cluster: {pr['comunidade_nome']} • @{pr['autor_username']}")
                st.write(pr["texto"])
                if st.button("Marcar como lido", key=f"rec_read_{pr['post_id']}_{idx}"):
                    content_repo.registrar_visualizacao(uid, pr["post_id"])
                    st.rerun()

        # 3. Anúncios Patrocinados (Segmentados pelo Cluster)
        st.markdown("#### Patrocinados")
        anuncios = rec_repo.listar_anuncios_sugeridos(uid)
        if not anuncios:
            st.caption("Nenhum anúncio para sua comunidade.")
        for idx, ad in enumerate(anuncios):
            with st.container(border=True):
                st.caption(
                    f"📢 Patrocinado • {ad['comunidade_nome']} • **{ad['autor_nome']}** (`@{ad['autor_username']}`)"
                )
                st.write(ad["texto"])
                for midia in ad.get("midias", []):
                    url = midia.get("url")
                    tipo = midia.get("tipo", "imagem")
                    if not url:
                        continue
                    try:
                        if tipo == "video" or any(
                            url.lower().endswith(ext) for ext in (".mp4", ".webm", ".mov")
                        ):
                            st.video(url)
                        else:
                            st.image(url, use_container_width=True)
                    except Exception:
                        st.warning(f"Mídia indisponível: {url}")
                c_ad1, c_ad2 = st.columns(2)
                with c_ad1:
                    if ad.get("url_destino"):
                        st.link_button("Acessar", ad["url_destino"])
                with c_ad2:
                    if st.button("👍 Curtir", key=f"like_ad_{ad['ad_id']}_{idx}"):
                        content_repo.like_advertisement(uid, ad["ad_id"])
                        st.toast("Anúncio curtido!")


# ============================================================================
# TELA 3: CONEXÕES, SOLICITAÇÕES, BLOQUEIOS E SILENCIAMENTOS
# ============================================================================
def render_conexoes(user: dict):
    uid = user["user_id"]
    st.subheader("👥 Rede Social e Privacidade")

    col1, col2 = st.columns(2, gap="large")

    with col1:
        st.markdown("#### Buscar Usuários")
        termo = st.text_input("Buscar por nome ou @username", placeholder="Digite para filtrar...")
        resultados = (
            user_repo.buscar_usuarios(uid, termo)
            if termo.strip()
            else [u for u in user_repo.listar_usuarios() if u["user_id"] != uid]
        )

        for alvo in resultados:
            alvo_id = alvo["user_id"]
            with st.container(border=True):
                st.markdown(
                    f"**{alvo['nome']}** `@{alvo['username']}` • *{alvo.get('privacidade', 'publico')}*"
                )
                b1, b2, b3, b4 = st.columns(4)
                with b1:
                    if st.button("Seguir", key=f"flw_{alvo_id}"):
                        try:
                            st_res = social_repo.seguir_usuario(uid, alvo_id)
                            st.success(f"Relacionamento: {st_res}")
                            st.rerun()
                        except Exception as exc:
                            st.error(str(exc))
                with b2:
                    with st.popover("Silenciar"):
                        duracao = st.selectbox(
                            "Duração",
                            ["indeterminado", "24 horas", "7 dias", "30 dias"],
                            key=f"dur_mut_{alvo_id}",
                        )
                        if st.button("Confirmar", key=f"mut_{alvo_id}", type="primary"):
                            social_repo.mutar(uid, alvo_id, duracao=duracao)
                            st.toast(f"@{alvo['username']} silenciado ({duracao}).")
                            st.rerun()
                with b3:
                    if st.button("Bloquear", key=f"blk_{alvo_id}"):
                        social_repo.bloquear(uid, alvo_id, motivo="Bloqueio via interface")
                        st.warning(f"@{alvo['username']} bloqueado.")
                        st.rerun()
                with b4:
                    if st.button("Ver seguidos", key=f"ver_seg_{alvo_id}"):
                        st.session_state[f"mostrar_seg_{alvo_id}"] = not st.session_state.get(
                            f"mostrar_seg_{alvo_id}", False
                        )

                if st.session_state.get(f"mostrar_seg_{alvo_id}", False):
                    seguidos_do_alvo = social_repo.listar_seguidos_de(uid, alvo_id)
                    if not seguidos_do_alvo:
                        st.caption("Lista oculta (perfil privado) ou usuário não segue ninguém.")
                    else:
                        st.caption(
                            "Segue: "
                            + ", ".join(
                                f"**{s['nome']}** (`@{s['username']}`)" for s in seguidos_do_alvo
                            )
                        )

    with col2:
        st.markdown("#### Solicitações Pendentes")
        pendentes = social_repo.listar_solicitacoes_pendentes(uid)
        if not pendentes:
            st.caption("Nenhuma solicitação pendente.")
        for pend in pendentes:
            with st.container(border=True):
                st.write(f"**{pend['nome']}** (`@{pend['username']}`) quer seguir você.")
                if st.button("Aceitar Solicitação", key=f"acc_{pend['user_id']}", type="primary"):
                    social_repo.aceitar_seguidor(pend["user_id"], uid)
                    st.success("Solicitação aprovada!")
                    st.rerun()

        st.divider()
        st.markdown("#### Perfis que Você Segue")
        seguidos = social_repo.listar_seguidos_de(uid, uid)
        if not seguidos:
            st.caption("Você ainda não segue ninguém.")
        for seg in seguidos:
            c_s1, c_s2 = st.columns([3, 1])
            with c_s1:
                st.write(f"• **{seg['nome']}** (`@{seg['username']}`)")
            with c_s2:
                if st.button("Deixar de seguir", key=f"unflw_{seg['user_id']}"):
                    social_repo.parar_seguir(uid, seg["user_id"])
                    st.rerun()

        st.divider()
        st.markdown("#### Bloqueados e Silenciados")
        restritos = social_repo.listar_bloqueados_e_mutados(uid)
        for b in restritos["bloqueados"]:
            cb1, cb2 = st.columns([3, 1])
            cb1.write(f"🚫 **{b['nome']}** (`@{b['username']}`)")
            if cb2.button("Desbloquear", key=f"unblk_{b['user_id']}"):
                social_repo.desbloquear(uid, b["user_id"])
                st.rerun()

        for m in restritos["mutados"]:
            cm1, cm2 = st.columns([3, 1])
            cm1.write(f"🔇 **{m['nome']}** (`@{m['username']}`) • *{m.get('duracao', 'indeterminado')}*")
            if cm2.button("Desmutar", key=f"unmut_{m['user_id']}"):
                social_repo.desmutar(uid, m["user_id"])
                st.rerun()


# ============================================================================
# TELA 4: EVENTOS
# ============================================================================
def render_eventos(user: dict):
    uid = user["user_id"]
    st.subheader("📅 Eventos da Comunidade")

    c1, c2 = st.columns([1, 1.5], gap="large")
    with c1:
        st.markdown("#### Criar Novo Evento")
        with st.form("form_evento", clear_on_submit=True):
            titulo = st.text_input("Título do evento")
            data_ev = st.text_input("Data e hora", placeholder="Ex: 2026-12-20 19:00")
            link = st.text_input("Link virtual (opcional)", placeholder="https://meet.google.com/...")
            loc_id = st.selectbox("Localização (opcional)", ["", "loc_fortaleza"])
            if st.form_submit_button("Criar Evento", type="primary"):
                try:
                    event_repo.criar_evento(uid, titulo, data_ev, link, loc_id or None)
                    st.success("Evento criado!")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    with c2:
        st.markdown("#### Próximos Eventos")
        eventos = event_repo.listar_eventos(uid)
        if not eventos:
            st.info("Nenhum evento cadastrado.")
        for ev in eventos:
            with st.container(border=True):
                st.markdown(f"**{ev['titulo']}**")
                st.caption(
                    f"🗓️ {ev['data_evento']} • Organizador: {ev['criador_nome']}"
                    + (f" • 📍 {ev['cidade']}" if ev.get("cidade") else "")
                )
                if ev.get("link_virtual"):
                    st.caption(f"🔗 {ev['link_virtual']}")
                st.write(f"Seu status atual: **{ev.get('meu_status') or 'Não respondido'}**")

                b1, b2, b3 = st.columns(3)
                if b1.button("✅ Confirmar", key=f"ev_ok_{ev['event_id']}"):
                    event_repo.participar_evento(uid, ev["event_id"], "confirmado")
                    st.rerun()
                if b2.button("⭐ Tenho interesse", key=f"ev_int_{ev['event_id']}"):
                    event_repo.participar_evento(uid, ev["event_id"], "interessado")
                    st.rerun()
                if b3.button("❌ Recusar", key=f"ev_no_{ev['event_id']}"):
                    event_repo.participar_evento(uid, ev["event_id"], "recusado")
                    st.rerun()


# ============================================================================
# TELA 5: AUDITORIA DE SEGURANÇA E DISPOSITIVOS CONFIÁVEIS
# ============================================================================
def render_seguranca(user: dict):
    uid = user["user_id"]
    st.subheader("🔐 Auditoria de Acesso e Dispositivos")

    col1, col2 = st.columns([1.6, 1], gap="large")
    with col1:
        st.markdown("#### Histórico de Logins (`AccessLog`)")
        historico = sec_repo.listar_historico_acesso(uid)
        if not historico:
            st.info("Nenhum registro de acesso encontrado.")
        for item in historico:
            with st.container(border=True):
                st.markdown(
                    f"**{formatar_data(item['timestamp'])}** • Status: `{item['status']}`"
                )
                st.caption(
                    f"💻 Dispositivo: {item.get('dispositivo', '-')} ({item.get('so', '-')}) | "
                    f"📍 Local: {item.get('cidade', '-')}, {item.get('estado', '-')} - {item.get('pais', '-')}"
                )

    with col2:
        st.markdown("#### Revogar Dispositivo Confiável")
        st.caption(
            "Remove o vínculo `USES_DEVICE` sem apagar o histórico de auditoria. "
            "Exige confirmação da senha do perfil."
        )
        with st.form("form_revogar_dev"):
            dev_id = st.text_input(
                "ID do Dispositivo",
                value=st.session_state.get("dispositivo_atual") or "d1",
            )
            senha_conf = st.text_input("Confirme sua senha", type="password")
            if st.form_submit_button("Remover Dispositivo", type="primary"):
                try:
                    removido = sec_repo.remover_dispositivo(
                        user_id=uid,
                        device_id=dev_id.strip(),
                        senha=senha_conf,
                        username=user["username"],
                    )
                    st.success(f"Dispositivo '{removido}' desvinculado com sucesso!")
                except Exception as exc:
                    st.error(str(exc))


# ============================================================================
# ROTEAMENTO PRINCIPAL
# ============================================================================
usuario_logado = st.session_state["usuario"]

if not usuario_logado:
    render_auth()
else:
    with st.sidebar:
        st.markdown(f"### 👤 {usuario_logado['nome']}")
        st.caption(f"@{usuario_logado['username']} • Perfil {usuario_logado['privacidade']}")
        st.divider()
        menu = st.radio(
            "Navegação",
            ["Feed & Recomendações", "Rede & Privacidade", "Eventos", "Segurança & Auditoria"],
        )
        st.divider()
        if st.button("Sair", use_container_width=True):
            st.session_state["usuario"] = None
            st.session_state["alerta_login"] = None
            st.rerun()

    # Exibe alerta caso o último login tenha ocorrido de dispositivo ou local inédito
    alerta = st.session_state.get("alerta_login")
    if alerta and alerta.get("alerta_seguranca"):
        motivos = []
        if alerta.get("dispositivo_novo"):
            motivos.append("dispositivo inédito")
        if alerta.get("local_novo"):
            motivos.append("localização inédita")
        st.warning(
            f"⚠️ Alerta de Segurança: detectamos acesso a partir de {', '.join(motivos)}. "
            "Verifique a aba **Segurança & Auditoria**."
        )

    if menu == "Feed & Recomendações":
        render_feed(usuario_logado)
    elif menu == "Rede & Privacidade":
        render_conexoes(usuario_logado)
    elif menu == "Eventos":
        render_eventos(usuario_logado)
    elif menu == "Segurança & Auditoria":
        render_seguranca(usuario_logado)