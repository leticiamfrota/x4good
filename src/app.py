import streamlit as st
from pathlib import Path
from html import escape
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
    page_icon=":material/hub:",
    layout="wide",
)


# ============================================================================
# IDENTIDADE VISUAL (CSS E COMPONENTES DE APRESENTAÇÃO)
# ============================================================================
ESTILO = """
<style>
:root {
    --x4-accent: #4F46E5;
    --x4-accent-hover: #4338CA;
    --x4-accent-soft: rgba(79, 70, 229, 0.10);
    --x4-accent-text: #4338CA;
    --x4-border: rgba(128, 128, 128, 0.22);
    --x4-surface: rgba(128, 128, 128, 0.035);
    --x4-shadow: 0 1px 2px rgba(15, 23, 42, 0.04), 0 6px 18px rgba(15, 23, 42, 0.05);
    --x4-radius: 14px;
}
@media (prefers-color-scheme: dark) {
    :root {
        --x4-accent-soft: rgba(129, 140, 248, 0.16);
        --x4-accent-text: #A5B4FC;
        --x4-shadow: none;
    }
}

/* Estrutura geral */
[data-testid="stHeader"] { background: transparent; }
.block-container, [data-testid="stMainBlockContainer"] {
    padding-top: 2.5rem;
    padding-bottom: 3rem;
    max-width: 1320px;
}
h1, h2, h3, h4 { letter-spacing: -0.02em; }

[data-testid="stHeaderActionElements"] { display: none; }
[data-testid="stMarkdownContainer"] h4 { font-size: 1.12rem; }

/* Cartões (containers marcados por cartao()) e formulários */
[data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .x4-card),
[data-testid="stForm"] {
    border-radius: var(--x4-radius) !important;
    border-color: var(--x4-border) !important;
    background: var(--x4-surface);
    box-shadow: var(--x4-shadow);
}
[data-testid="stElementContainer"]:has(.x4-card) { display: none; }
[data-testid="stForm"] { padding: 1.4rem 1.4rem 1.1rem; }

[data-testid="stMarkdownContainer"]:has(> .x4-row, > .x4-chips, > .x4-comment, > .x4-hero, > .x4-brand-sm) {
    margin-bottom: 0 !important;
}

/* Botões */
.stButton > button,
.stFormSubmitButton > button,
.stLinkButton > a,
[data-testid="stPopover"] button {
    border-radius: 10px;
    font-weight: 500;
    transition: background-color 0.15s ease, border-color 0.15s ease, color 0.15s ease,
                box-shadow 0.15s ease, transform 0.1s ease;
}
.stButton > button:hover,
.stFormSubmitButton > button:hover,
.stLinkButton > a:hover,
[data-testid="stPopover"] button:hover {
    border-color: var(--x4-accent);
    color: var(--x4-accent-text);
    background-color: var(--x4-accent-soft);
}
.stButton > button:active,
.stFormSubmitButton > button:active,
.stLinkButton > a:active,
[data-testid="stPopover"] button:active { transform: scale(0.97); }
button[data-testid*="Button-primary"],
button[kind="primary"],
button[kind="primaryFormSubmit"] {
    background: var(--x4-accent) !important;
    border-color: var(--x4-accent) !important;
    color: #FFFFFF !important;
}
button[data-testid*="Button-primary"]:hover,
button[kind="primary"]:hover,
button[kind="primaryFormSubmit"]:hover {
    background: var(--x4-accent-hover) !important;
    border-color: var(--x4-accent-hover) !important;
    box-shadow: 0 4px 14px rgba(79, 70, 229, 0.35);
}

/* Hovers */
[data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .x4-card) {
    transition: border-color 0.2s ease, box-shadow 0.2s ease;
}
[data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .x4-card):hover {
    border-color: rgba(99, 102, 241, 0.45) !important;
    box-shadow: 0 8px 24px rgba(15, 23, 42, 0.12);
}
[data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .x4-card):hover .x4-avatar {
    transform: scale(1.06);
}
[data-testid="stTab"], button[data-baseweb="tab"] { transition: color 0.15s ease; }
[data-testid="stTab"]:hover, [data-testid="stTab"]:hover *,
button[data-baseweb="tab"]:hover p { color: var(--x4-accent-text) !important; }
[data-testid="stExpander"] summary { border-radius: 12px; transition: background-color 0.15s ease, color 0.15s ease; }
[data-testid="stExpander"] summary:hover { background-color: var(--x4-accent-soft); color: var(--x4-accent-text); }
[data-testid="stTextInputRootElement"], [data-testid="stTextAreaRootElement"] { transition: border-color 0.15s ease; }
[data-testid="stTextInputRootElement"]:hover,
[data-testid="stTextAreaRootElement"]:hover,
[data-baseweb="input"]:hover,
[data-baseweb="textarea"]:hover { border-color: rgba(99, 102, 241, 0.55); }
[data-testid="stFileUploaderDropzone"] { transition: border-color 0.15s ease, background-color 0.15s ease; }
[data-testid="stFileUploaderDropzone"]:hover {
    border-color: var(--x4-accent);
    background-color: var(--x4-accent-soft);
}

/* Abas, campos, checkbox e barra de progresso */
[data-baseweb="tab-highlight"],
[role="tablist"] .react-aria-SelectionIndicator { background-color: var(--x4-accent) !important; }
button[data-baseweb="tab"][aria-selected="true"] p,
[data-testid="stTab"][aria-selected="true"],
[data-testid="stTab"][aria-selected="true"] * { color: var(--x4-accent-text) !important; }
[data-baseweb="input"]:focus-within,
[data-baseweb="textarea"]:focus-within,
[data-baseweb="select"] > div:focus-within,
[data-testid="stTextInputRootElement"]:focus-within,
[data-testid="stTextAreaRootElement"]:focus-within {
    border-color: var(--x4-accent) !important;
}
[data-testid="stCheckbox"] label:has(input:checked) > span:first-child,
[data-testid="stCheckbox"] label:has(input:checked) > div:first-of-type {
    background-color: var(--x4-accent) !important;
    border-color: var(--x4-accent) !important;
}
[data-testid="stProgressBarTrack"] > div,
[data-testid="stProgress"] [role="progressbar"] > div > div > div {
    background-color: var(--x4-accent) !important;
}
[data-testid="stExpander"] details {
    border-radius: 12px;
    border-color: var(--x4-border);
}

/* Barra lateral */
[data-testid="stSidebar"] [data-testid="stElementContainer"]:has([role="radiogroup"]),
[data-testid="stSidebar"] [data-testid="stRadio"] { width: 100% !important; }
[data-testid="stSidebar"] [role="radiogroup"] { gap: 2px; width: 100%; }
[data-testid="stSidebar"] [role="radiogroup"] > div { width: 100%; }
[data-testid="stSidebar"] [role="radiogroup"] label {
    width: 100%;
    margin: 0;
    padding: 0.55rem 0.75rem;
    border-radius: 10px;
    transition: background 0.15s ease, transform 0.15s ease;
    cursor: pointer;
}
[data-testid="stSidebar"] [role="radiogroup"] label:hover {
    background: rgba(128, 128, 128, 0.10);
    transform: translateX(3px);
}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {
    background: var(--x4-accent-soft);
}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) p {
    color: var(--x4-accent-text);
    font-weight: 600;
}
[data-testid="stSidebar"] [role="radiogroup"] label > div > div:first-child:not([data-testid]),
[data-testid="stSidebar"] [role="radiogroup"] label[data-baseweb="radio"] > div:first-child { display: none; }

/* Componentes próprios */
.x4-hero { text-align: center; padding: 1.5rem 0 1.25rem; }
.x4-logo {
    width: 58px; height: 58px; border-radius: 17px;
    background: linear-gradient(135deg, #6366F1 0%, #8B5CF6 55%, #EC4899 100%);
    color: #FFFFFF; font-weight: 800; font-size: 22px; letter-spacing: -0.03em;
    display: flex; align-items: center; justify-content: center;
    margin: 0 auto 14px; box-shadow: 0 10px 28px rgba(99, 102, 241, 0.35);
}
.x4-logo.sm { width: 34px; height: 34px; border-radius: 10px; font-size: 14px; margin: 0; box-shadow: none; }
.x4-hero-title { font-size: 2.5rem; font-weight: 800; letter-spacing: -0.04em; line-height: 1.1; }
.x4-hero-sub { opacity: 0.7; margin: 0.35rem 0 0.9rem; font-size: 1.05rem; }
.x4-hero .x4-chips { justify-content: center; }
.x4-brand-sm {
    display: flex; align-items: center; gap: 10px;
    font-weight: 800; font-size: 1.2rem; letter-spacing: -0.03em; margin-bottom: 0.75rem;
}
.x4-chips { display: flex; flex-wrap: wrap; gap: 6px; padding: 2px 0; }
.x4-chip {
    display: inline-block; max-width: 100%; padding: 2px 10px; border-radius: 999px;
    font-size: 0.78rem; font-weight: 500; line-height: 1.5;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
    background: var(--x4-accent-soft); color: var(--x4-accent-text);
}
.x4-chip.neutro { background: rgba(128, 128, 128, 0.13); color: inherit; }
.x4-chip.destaque { background: rgba(236, 72, 153, 0.13); color: #DB2777; }
.x4-row { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.x4-user { display: flex; align-items: center; gap: 12px; min-width: 0; }
.x4-user-info { display: flex; flex-direction: column; line-height: 1.25; min-width: 0; }
.x4-user-name { font-weight: 600; }
.x4-user-handle { font-size: 0.85rem; opacity: 0.65; }
.x4-muted { opacity: 0.6; font-size: 0.85rem; white-space: nowrap; }
.x4-avatar {
    border-radius: 50%; color: #FFFFFF; font-weight: 700; letter-spacing: 0.02em;
    display: flex; align-items: center; justify-content: center; flex-shrink: 0;
    transition: transform 0.2s ease;
}
@media (prefers-reduced-motion: reduce) {
    .x4-avatar, [data-testid="stSidebar"] [role="radiogroup"] label,
    .stButton > button, .stFormSubmitButton > button, .stLinkButton > a { transition: none; transform: none !important; }
}
.x4-comment { display: flex; gap: 10px; align-items: flex-start; padding: 0.35rem 0; }
.x4-comment-body { line-height: 1.35; }
</style>
"""
st.markdown(ESTILO, unsafe_allow_html=True)

PALETA_AVATAR = ["#6366F1", "#0D9488", "#E11D48", "#D97706", "#0284C7", "#7C3AED", "#059669"]

PAGINAS = {
    "Feed & Recomendações": ":material/dynamic_feed: Feed & Recomendações",
    "Rede & Privacidade": ":material/group: Rede & Privacidade",
    "Eventos": ":material/event: Eventos",
    "Segurança & Auditoria": ":material/shield: Segurança & Auditoria",
}

STATUS_EVENTO = {
    "confirmado": ":green-background[Confirmado]",
    "interessado": ":blue-background[Interessado]",
    "recusado": ":red-background[Recusado]",
}


def _iniciais(nome: str) -> str:
    partes = [p for p in (nome or "").split() if p]
    if not partes:
        return "?"
    if len(partes) == 1:
        return partes[0][:2].upper()
    return (partes[0][0] + partes[-1][0]).upper()


def avatar_html(nome: str, tamanho: int = 40) -> str:
    cor = PALETA_AVATAR[sum(ord(c) for c in (nome or "")) % len(PALETA_AVATAR)]
    return (
        f'<div class="x4-avatar" style="width:{tamanho}px;height:{tamanho}px;'
        f'background:{cor};font-size:{round(tamanho * 0.38)}px">{escape(_iniciais(nome))}</div>'
    )


def render_usuario(nome: str, username: str, detalhe: str = "", tamanho: int = 40, direita: str = ""):
    detalhe_html = f" · {escape(detalhe)}" if detalhe else ""
    direita_html = f'<span class="x4-muted">{escape(direita)}</span>' if direita else ""
    st.markdown(
        f'<div class="x4-row"><div class="x4-user">{avatar_html(nome, tamanho)}'
        f'<div class="x4-user-info"><span class="x4-user-name">{escape(nome or "")}</span>'
        f'<span class="x4-user-handle">@{escape(username or "")}{detalhe_html}</span></div></div>'
        f"{direita_html}</div>",
        unsafe_allow_html=True,
    )


def render_chips(itens: list[tuple[str, str]]):
    itens = [(texto, variante) for texto, variante in itens if texto]
    if not itens:
        return
    chips = "".join(
        f'<span class="x4-chip {v}" title="{escape(str(t))}">{escape(str(t))}</span>' for t, v in itens
    )
    st.markdown(f'<div class="x4-chips">{chips}</div>', unsafe_allow_html=True)


def cartao():
    container = st.container(border=True)
    container.markdown('<span class="x4-card"></span>', unsafe_allow_html=True)
    return container


def titulo_pagina(icone: str, titulo: str, subtitulo: str = ""):
    st.markdown(f"## :material/{icone}: {titulo}")
    if subtitulo:
        st.caption(subtitulo)


def titulo_secao(icone: str, titulo: str):
    st.markdown(f"#### :material/{icone}: {titulo}")


def rotulo_privacidade(privacidade: str) -> str:
    if privacidade == "privado":
        return ":material/lock: Perfil privado"
    return ":material/public: Perfil público"


def abrir_perfil(alvo_id: str):
    st.session_state["perfil_selecionado"] = alvo_id
    st.rerun()


@st.cache_resource
def init_backend():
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
if "perfil_selecionado" not in st.session_state:
    st.session_state["perfil_selecionado"] = None


def formatar_data(dt) -> str:
    if hasattr(dt, "strftime"):
        return dt.strftime("%d/%m/%Y %H:%M")
    return str(dt or "")


# ============================================================================
# COMPONENTE COMPARTILHADO: CARD DE POST (USADO NO FEED E NO PERFIL)
# ============================================================================
def render_card_post(post: dict, uid: str, prefixo_key: str = "feed"):
    pid = post["post_id"]
    with cartao():
        render_usuario(
            post["autor_nome"],
            post["autor_username"],
            direita=formatar_data(post["criado_em"]),
        )

        st.write(post["texto"])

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
                st.warning(f"Mídia indisponível: {url}", icon=":material/broken_image:")

        render_chips(
            [(post.get("topico"), "")]
            + [(f"@{m}", "destaque") for m in post.get("marcados") or []]
            + [(f"#{tag}", "neutro") for tag in post.get("hashtags") or []]
        )

        curtidas = content_repo.obter_curtidas_post(uid, pid)
        comentarios = content_repo.obter_comentarios_post(uid, pid)
        ja_curtiu = any(c["user_id"] == uid for c in curtidas)

        a1, a2, a3, a4 = st.columns(4, vertical_alignment="center")
        with a1:
            if ja_curtiu:
                if st.button(
                    f":material/favorite: Curtido · {len(curtidas)}",
                    key=f"{prefixo_key}_unlike_{pid}",
                    type="primary",
                    help="Clique para descurtir",
                    use_container_width=True,
                ):
                    content_repo.descurtir_post(uid, pid)
                    st.rerun()
            else:
                if st.button(
                    f":material/favorite: Curtir · {len(curtidas)}",
                    key=f"{prefixo_key}_like_{pid}",
                    use_container_width=True,
                ):
                    content_repo.like_post(uid, pid, reacao="love")
                    st.rerun()
        with a2:
            if st.button(":material/repeat: Repostar", key=f"{prefixo_key}_share_{pid}", use_container_width=True):
                try:
                    content_repo.compartilhar(uid, pid)
                    st.toast("Post compartilhado!", icon=":material/repeat:")
                except Exception as exc:
                    st.error(str(exc), icon=":material/error:")
        with a3:
            if st.button(":material/visibility: Marcar visto", key=f"{prefixo_key}_view_{pid}", use_container_width=True):
                content_repo.registrar_visualizacao(uid, pid)
                st.toast("Visualização registrada no grafo.", icon=":material/visibility:")
        with a4:
            st.caption(f":material/chat_bubble: {len(comentarios)} comentários")

        with st.expander(f":material/forum: Ver / adicionar comentários ({len(comentarios)})"):
            for com in comentarios:
                st.markdown(
                    f'<div class="x4-comment">{avatar_html(com["autor_nome"], 28)}'
                    f'<div class="x4-comment-body"><span class="x4-user-name">{escape(com["autor_nome"] or "")}</span> '
                    f'<span class="x4-user-handle">@{escape(com["autor_username"] or "")}</span>'
                    f'<div>{escape(com["texto"] or "")}</div></div></div>',
                    unsafe_allow_html=True,
                )
            with st.form(f"{prefixo_key}_form_com_{pid}", clear_on_submit=True):
                txt_com = st.text_input("Escreva um comentário...", key=f"{prefixo_key}_in_com_{pid}")
                if st.form_submit_button(":material/send: Comentar"):
                    try:
                        content_repo.comentar(uid, pid, txt_com)
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc), icon=":material/error:")


# ============================================================================
# VISUALIZAÇÃO DEDICADA DE PERFIL (PÚBLICO VS. PRIVADO)
# ============================================================================
def render_perfil_detalhe(uid: str, alvo_id: str):
    if st.button(":material/arrow_back: Voltar", key="voltar_perfil"):
        st.session_state["perfil_selecionado"] = None
        st.rerun()

    perfil = user_repo.obter_perfil_detalhado(uid, alvo_id)
    if not perfil:
        st.error("Perfil não encontrado ou indisponível.", icon=":material/error:")
        return

    eh_proprio = uid == alvo_id
    privacidade = perfil.get("privacidade", "publico")
    status_seg = perfil.get("status_seguindo")
    pode_ver = bool(perfil.get("pode_ver_conteudo"))
    silenciado = bool(perfil.get("silenciado"))

    with cartao():
        render_usuario(
            perfil["nome"],
            perfil["username"],
            detalhe="perfil privado" if privacidade == "privado" else "perfil público",
            tamanho=54,
            direita=f"Membro desde {formatar_data(perfil.get('criado_em'))}",
        )

        bio_texto = (perfil.get("bio") or "").strip()
        if bio_texto:
            st.markdown(f"> {bio_texto}")
        else:
            st.caption("Este usuário ainda não adicionou uma bio.")

        chips_perfil = [
            (
                rotulo_privacidade(privacidade)
                .replace(":material/lock: ", "")
                .replace(":material/public: ", ""),
                "neutro",
            )
        ]
        if perfil.get("me_segue") and not eh_proprio:
            chips_perfil.append(("Segue você", ""))
        if status_seg == "ativo" and perfil.get("me_segue") and not eh_proprio:
            chips_perfil.append(("Amigos mútuos", "destaque"))
        if silenciado:
            chips_perfil.append(("Silenciado", "neutro"))
        render_chips(chips_perfil)

        if not eh_proprio:
            st.write("")
            c1, c2, c3 = st.columns(3)
            with c1:
                if status_seg == "ativo":
                    if st.button(":material/person_remove: Deixar de seguir", key=f"prof_unflw_{alvo_id}", use_container_width=True):
                        social_repo.parar_seguir(uid, alvo_id)
                        st.rerun()
                elif status_seg == "pendente":
                    if st.button(":material/hourglass_top: Solicitação enviada (Cancelar)", key=f"prof_cancel_{alvo_id}", use_container_width=True):
                        social_repo.parar_seguir(uid, alvo_id)
                        st.rerun()
                else:
                    rotulo_seguir = ":material/person_add: Solicitar seguimento" if privacidade == "privado" else ":material/person_add: Seguir"
                    if st.button(rotulo_seguir, key=f"prof_flw_{alvo_id}", type="primary", use_container_width=True):
                        try:
                            res = social_repo.seguir_usuario(uid, alvo_id)
                            st.toast(f"Status: {res}", icon=":material/check_circle:")
                            st.rerun()
                        except Exception as exc:
                            st.error(str(exc), icon=":material/error:")

            with c2:
                if silenciado:
                    if st.button(":material/volume_up: Desmutar", key=f"prof_unmut_{alvo_id}", use_container_width=True):
                        social_repo.desmutar(uid, alvo_id)
                        st.toast(f"@{perfil['username']} reativado.", icon=":material/volume_up:")
                        st.rerun()
                else:
                    with st.popover(":material/volume_off: Silenciar", use_container_width=True):
                        duracao = st.selectbox(
                            "Duração",
                            ["indeterminado", "24 horas", "7 dias", "30 dias"],
                            key=f"prof_dur_mut_{alvo_id}",
                        )
                        if st.button("Confirmar silenciamento", key=f"prof_mut_{alvo_id}", type="primary"):
                            social_repo.mutar(uid, alvo_id, duracao=duracao)
                            st.toast(f"@{perfil['username']} silenciado ({duracao}).", icon=":material/volume_off:")
                            st.rerun()

            with c3:
                if st.button(":material/block: Bloquear", key=f"prof_blk_{alvo_id}", use_container_width=True):
                    social_repo.bloquear(uid, alvo_id, motivo="Bloqueio via perfil")
                    st.session_state["perfil_selecionado"] = None
                    st.warning(f"@{perfil['username']} bloqueado.", icon=":material/block:")
                    st.rerun()

    st.write("")

    if not pode_ver:
        with cartao():
            st.markdown("#### :material/lock: Esta conta é privada")
            st.caption("Siga este perfil para visualizar seus seguidores e suas publicações.")
        return

    seguidores = perfil.get("seguidores", [])
    posts_usuario = content_repo.listar_posts_usuario(uid, alvo_id)

    tab_posts, tab_seg = st.tabs([
        f":material/article: Posts ({len(posts_usuario)})",
        f":material/group: Seguidores ({len(seguidores)})",
    ])

    with tab_posts:
        if not posts_usuario:
            st.info("Este usuário ainda não fez publicações.", icon=":material/inbox:")
        for post in posts_usuario:
            render_card_post(post, uid, prefixo_key=f"prof_{alvo_id}")

    with tab_seg:
        if not seguidores:
            st.caption("Nenhum seguidor ativo no momento.")
        for seg in seguidores:
            with cartao():
                col_s1, col_s2 = st.columns([3, 1], vertical_alignment="center")
                with col_s1:
                    render_usuario(
                        seg["nome"],
                        seg["username"],
                        detalhe="perfil privado" if seg.get("privacidade") == "privado" else "perfil público",
                        tamanho=34,
                    )
                with col_s2:
                    if seg["user_id"] != uid:
                        if st.button(":material/visibility: Ver perfil", key=f"seg_prof_{alvo_id}_{seg['user_id']}", use_container_width=True):
                            abrir_perfil(seg["user_id"])


# ============================================================================
# TELA 1: LOGIN E CADASTRO DE PERFIL
# ============================================================================
def render_auth():
    _, centro, _ = st.columns([1, 2, 1])
    with centro:
        st.markdown(
            '<div class="x4-hero"><div class="x4-logo">x4</div>'
            '<div class="x4-hero-title">x4good</div>'
            '<div class="x4-hero-sub">Rede social orientada a grafos</div>'
            '<div class="x4-chips"><span class="x4-chip">Neo4j AuraDB</span>'
            '<span class="x4-chip">Algoritmo Louvain</span></div></div>',
            unsafe_allow_html=True,
        )

        tab_login, tab_cadastro = st.tabs([":material/login: Entrar", ":material/person_add: Criar conta"])

        with tab_login:
            with st.form("form_login"):
                username = st.text_input("Username", placeholder="ex: leticia_m_frota")
                senha = st.text_input("Senha", type="password", placeholder="Senha padrão do seed: 1234")

                st.markdown("**Contexto de acesso**")
                st.caption("Simulação de dispositivo e localização usada pela auditoria de segurança.")
                col1, col2 = st.columns(2)
                with col1:
                    dispositivo = st.selectbox(
                        "Dispositivo",
                        [
                            ("d1", "mobile", "Android"),
                            ("d2", "desktop", "Linux"),
                            ("d_novo_99", "desktop", "Windows 11 (Inédito)"),
                        ],
                        format_func=lambda x: f"{x[0]} • {x[1].capitalize()} ({x[2]})",
                    )
                with col2:
                    localizacao = st.selectbox(
                        "Localização",
                        [
                            ("loc_fortaleza", "Fortaleza", "CE", "Brasil"),
                            ("loc_sobral", "Sobral", "CE", "Brasil (Inédita)"),
                            ("loc_sp", "São Paulo", "SP", "Brasil (Inédita)"),
                        ],
                        format_func=lambda x: f"{x[1]} - {x[2]} ({x[3]})",
                    )

                submitted = st.form_submit_button(
                    ":material/login: Entrar", type="primary", use_container_width=True
                )
                if submitted:
                    user = user_repo.autenticar(username, senha)
                    if not user:
                        st.error("Username ou senha inválidos.", icon=":material/error:")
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
                        st.session_state["perfil_selecionado"] = None
                        st.rerun()

        with tab_cadastro:
            with st.form("form_cadastro"):
                novo_nome = st.text_input("Nome completo")
                novo_user = st.text_input("Username (sem @)")
                nova_bio = st.text_area("Bio", placeholder="Conte um pouco sobre você...")
                nova_priv = st.selectbox(
                    "Privacidade do perfil",
                    ["publico", "privado"],
                    format_func=lambda v: "Público" if v == "publico" else "Privado",
                )
                nova_senha = st.text_input("Senha (mínimo 4 caracteres)", type="password")

                if st.form_submit_button(
                    ":material/person_add: Cadastrar perfil", type="primary", use_container_width=True
                ):
                    try:
                        user_repo.criar_perfil(
                            username=novo_user,
                            nome=novo_nome,
                            senha=nova_senha,
                            bio=nova_bio,
                            privacidade=nova_priv,
                        )
                        st.success(
                            "Perfil criado com sucesso! Faça login na aba ao lado.",
                            icon=":material/check_circle:",
                        )
                    except Exception as exc:
                        st.error(f"Erro ao criar perfil: {exc}", icon=":material/error:")


# ============================================================================
# TELA 2: FEED PRINCIPAL + RECOMENDAÇÕES LOUVAIN
# ============================================================================
def render_feed(user: dict):
    uid = user["user_id"]
    col_feed, col_rec = st.columns([2.2, 1], gap="large")

    # --- COLUNA ESQUERDA: PUBLICAR E TIMELINE ---
    with col_feed:
        titulo_pagina("dynamic_feed", "Feed", "Publicações suas e de quem você segue.")
        usuarios_marcaveis = content_repo.listar_marcaveis(uid)
        with st.form("form_postar", clear_on_submit=True):
            st.markdown("**:material/edit_square: Nova publicação**")
            texto = st.text_area(
                "O que você está pensando?",
                placeholder="Escreva sua mensagem usando #hashtags...",
                height=90,
            )
            c1, c2 = st.columns(2)
            with c1:
                topico = st.text_input("Tópico (opcional)", placeholder="Ex: Ciencia de Dados")
                patrocinado = bool(st.checkbox(":material/campaign: Publicar como conteúdo patrocinado"))
                url_destino = st.text_input(
                    "URL de destino (obrigatória se patrocinado)",
                    placeholder="https://...",
                )
            with c2:
                marcados = st.multiselect(
                    "Marcar pessoas (opcional)",
                    options=usuarios_marcaveis,
                    format_func=lambda u: f"{u['nome']} (@{u['username']})",
                )
                arquivo_local = st.file_uploader(
                    "Enviar imagem ou vídeo do computador",
                    type=["png", "jpg", "jpeg", "webp", "gif", "mp4", "webm", "mov"],
                )
                midia_url = st.text_input("Ou cole uma URL externa (opcional)", placeholder="https://...")

            if st.form_submit_button(":material/send: Publicar", type="primary"):
                try:
                    midias = []
                    if arquivo_local is not None:
                        mime = arquivo_local.type or ""
                        dados_bytes = arquivo_local.getvalue()
                        if mime.startswith("image/"):
                            b64 = base64.b64encode(dados_bytes).decode("utf-8")
                            midias.append({"tipo": "imagem", "url": f"data:{mime};base64,{b64}"})
                        elif mime.startswith("video/"):
                            destino = UPLOAD_DIR / f"{uid}_{arquivo_local.name}"
                            destino.write_bytes(dados_bytes)
                            midias.append({"tipo": "video", "url": str(destino)})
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
                    st.success("Publicação criada!", icon=":material/check_circle:")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc), icon=":material/error:")

        st.write("")
        titulo_secao("view_agenda", "Linha do tempo")

        posts = content_repo.obter_feed(uid)
        if not posts:
            st.info("Nenhuma publicação visível no momento.", icon=":material/inbox:")

        for post in posts:
            render_card_post(post, uid, prefixo_key="feed")

        # Seção de Reposts
        reposts = content_repo.obter_compartilhamentos(uid)
        if reposts:
            st.write("")
            titulo_secao("repeat", "Compartilhamentos recentes")
            for rep in reposts[:5]:
                with cartao():
                    st.caption(
                        f":material/repeat: **@{rep['compartilhado_por']}** repostou de "
                        f"**{rep['autor_nome']}** (`@{rep['autor_username']}`)"
                    )
                    st.write(rep["texto"])

    # --- COLUNA DIREITA: RECOMENDAÇÕES BASEADAS EM COMUNIDADES LOUVAIN ---
    with col_rec:
        titulo_pagina("explore", "Descobertas", "Recomendações pelas comunidades Louvain e pela afinidade entre perfis.")
        if st.button(":material/refresh: Recalcular comunidades", use_container_width=True):
            metricas = recommender.executar_clusterizacao()
            st.toast(
                f"Louvain: {metricas['comunidades']} comunidades | "
                f"Modularidade: {metricas['modularidade']} | "
                f"Afinidades: {metricas.get('pares_similares', 0)}",
                icon=":material/hub:",
            )
            st.rerun()

        # 1. Perfis Recomendados
        titulo_secao("group", "Perfis na sua comunidade")
        perfis_rec = rec_repo.listar_recomendacoes_perfis(uid)
        if not perfis_rec:
            st.caption("Nenhuma sugestão de perfil no momento.")
        for idx, p_rec in enumerate(perfis_rec):
            with cartao():
                render_usuario(p_rec["nome"], p_rec["username"], tamanho=36)
                render_chips([(p_rec.get("comunidade_nome"), "")])
                if p_rec.get("afinidade", 0) > 0:
                    pct = int(round(p_rec["afinidade"] * 100))
                    st.progress(min(max(float(p_rec["afinidade"]), 0.0), 1.0), text=f"{pct}% de afinidade")
                    if p_rec.get("motivo_afinidade"):
                        st.caption(p_rec["motivo_afinidade"])
                if p_rec.get("bio"):
                    st.caption(p_rec["bio"])
                b_rec1, b_rec2 = st.columns(2)
                with b_rec1:
                    if st.button(
                        ":material/person: Ver perfil",
                        key=f"rec_prof_{p_rec['user_id']}_{idx}",
                        use_container_width=True,
                    ):
                        abrir_perfil(p_rec["user_id"])
                with b_rec2:
                    if st.button(
                        ":material/person_add: Seguir",
                        key=f"rec_follow_{p_rec['user_id']}_{idx}",
                        type="primary",
                        use_container_width=True,
                    ):
                        status = social_repo.seguir_usuario(uid, p_rec["user_id"])
                        st.toast(f"Status: {status}", icon=":material/person_add:")
                        st.rerun()

        # 2. Posts Recomendados
        titulo_secao("auto_awesome", "Posts sugeridos")
        posts_rec = rec_repo.listar_recomendacoes_posts(uid)
        if not posts_rec:
            st.caption("Nenhum post inédito sugerido.")
        for idx, pr in enumerate(posts_rec):
            with cartao():
                render_usuario(pr["autor_nome"], pr["autor_username"], tamanho=32)
                st.write(pr["texto"])
                render_chips([(pr.get("comunidade_nome"), "neutro")])
                if st.button(
                    ":material/done_all: Marcar como lido",
                    key=f"rec_read_{pr['post_id']}_{idx}",
                    use_container_width=True,
                ):
                    content_repo.registrar_visualizacao(uid, pr["post_id"])
                    st.rerun()

        # 3. Anúncios Patrocinados
        titulo_secao("campaign", "Patrocinados")
        anuncios = rec_repo.listar_anuncios_sugeridos(uid)
        if not anuncios:
            st.caption("Nenhum anúncio para sua comunidade.")
        for idx, ad in enumerate(anuncios):
            with cartao():
                render_chips([("Patrocinado", "destaque"), (ad.get("comunidade_nome"), "neutro")])
                render_usuario(
                    ad.get("autor_nome", "Anunciante"),
                    ad.get("autor_username", "patrocinado"),
                    tamanho=32,
                )
                st.write(ad.get("texto") or ad.get("descricao", ""))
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
                        st.warning(f"Mídia indisponível: {url}", icon=":material/broken_image:")
                c_ad1, c_ad2 = st.columns(2)
                with c_ad1:
                    if ad.get("url_destino"):
                        st.link_button(
                            ":material/open_in_new: Acessar", ad["url_destino"], use_container_width=True
                        )
                with c_ad2:
                    if st.button(
                        ":material/thumb_up: Curtir",
                        key=f"like_ad_{ad['ad_id']}_{idx}",
                        use_container_width=True,
                    ):
                        content_repo.like_advertisement(uid, ad["ad_id"])
                        st.toast("Anúncio curtido!", icon=":material/thumb_up:")


# ============================================================================
# TELA 3: CONEXÕES, SOLICITAÇÕES, BLOQUEIOS E SILENCIAMENTOS
# ============================================================================
def render_conexoes(user: dict):
    uid = user["user_id"]
    titulo_pagina(
        "group",
        "Rede e privacidade",
        "Busque perfis para visualizar informações, gerencie quem você segue e controle bloqueios.",
    )

    col1, col2 = st.columns([1.25, 1], gap="large")

    with col1:
        titulo_secao("person_search", "Buscar usuários")
        termo = st.text_input("Buscar por nome ou @username", placeholder="Digite para filtrar...")
        if not termo.strip():
            st.caption("Digite um nome ou @username para buscar perfis.")
            resultados = []
        else:
            resultados = user_repo.buscar_usuarios(uid, termo)
            if not resultados:
                st.caption("Nenhum perfil encontrado para essa busca.")

        for alvo in resultados:
            alvo_id = alvo["user_id"]
            with cartao():
                privacidade = alvo.get("privacidade", "publico")
                c_info, c_btn = st.columns([3, 1.3], vertical_alignment="center")
                with c_info:
                    render_usuario(
                        alvo["nome"],
                        alvo["username"],
                        detalhe="perfil privado" if privacidade == "privado" else "perfil público",
                    )
                with c_btn:
                    if st.button(
                        ":material/person: Ver perfil",
                        key=f"abrir_perf_{alvo_id}",
                        use_container_width=True,
                    ):
                        abrir_perfil(alvo_id)

    with col2:
        titulo_secao("notifications", "Solicitações pendentes")
        pendentes = social_repo.listar_solicitacoes_pendentes(uid)
        if not pendentes:
            st.caption("Nenhuma solicitação pendente.")
        for pend in pendentes:
            with cartao():
                render_usuario(pend["nome"], pend["username"], detalhe="quer seguir você")
                b_acc1, b_acc2 = st.columns(2)
                with b_acc1:
                    if st.button(
                        ":material/person: Ver perfil",
                        key=f"pend_prof_{pend['user_id']}",
                        use_container_width=True,
                    ):
                        abrir_perfil(pend["user_id"])
                with b_acc2:
                    if st.button(
                        ":material/check: Aceitar",
                        key=f"acc_{pend['user_id']}",
                        type="primary",
                        use_container_width=True,
                    ):
                        social_repo.aceitar_seguidor(pend["user_id"], uid)
                        st.success("Solicitação aprovada!", icon=":material/check_circle:")
                        st.rerun()

        st.write("")
        titulo_secao("how_to_reg", "Perfis que você segue")
        seguidos = social_repo.listar_seguidos_de(uid, uid)
        if not seguidos:
            st.caption("Você ainda não segue ninguém.")
        else:
            with cartao():
                for seg in seguidos:
                    c_s1, c_s2 = st.columns([2.2, 1], vertical_alignment="center")
                    with c_s1:
                        render_usuario(seg["nome"], seg["username"], tamanho=32)
                    with c_s2:
                        if st.button(
                            ":material/person: Perfil",
                            key=f"seg_abrir_{seg['user_id']}",
                            use_container_width=True,
                        ):
                            abrir_perfil(seg["user_id"])

        st.write("")
        titulo_secao("block", "Bloqueados e silenciados")
        restritos = social_repo.listar_bloqueados_e_mutados(uid)
        if not restritos["bloqueados"] and not restritos["mutados"]:
            st.caption("Nenhum perfil bloqueado ou silenciado.")
        else:
            with cartao():
                for b in restritos["bloqueados"]:
                    cb1, cb2 = st.columns([1.8, 1.4], vertical_alignment="center")
                    with cb1:
                        render_usuario(b["nome"], b["username"], detalhe="bloqueado", tamanho=32)
                    if cb2.button(
                        ":material/lock_open: Desbloquear",
                        key=f"unblk_{b['user_id']}",
                        use_container_width=True,
                    ):
                        social_repo.desbloquear(uid, b["user_id"])
                        st.rerun()

                for m in restritos["mutados"]:
                    cm1, cm2 = st.columns([1.8, 1.4], vertical_alignment="center")
                    with cm1:
                        render_usuario(
                            m["nome"],
                            m["username"],
                            detalhe=f"silenciado · {m.get('duracao') or 'indeterminado'}",
                            tamanho=32,
                        )
                    if cm2.button(
                        ":material/volume_up: Desmutar",
                        key=f"unmut_{m['user_id']}",
                        use_container_width=True,
                    ):
                        social_repo.desmutar(uid, m["user_id"])
                        st.rerun()


# ============================================================================
# TELA 4: EVENTOS
# ============================================================================
def render_eventos(user: dict):
    uid = user["user_id"]
    titulo_pagina("event", "Eventos", "Crie encontros e confirme presença nos eventos da comunidade.")

    c1, c2 = st.columns([1, 1.5], gap="large")
    with c1:
        titulo_secao("add_circle", "Criar novo evento")
        with st.form("form_evento", clear_on_submit=True):
            titulo = st.text_input("Título do evento")
            data_ev = st.text_input("Data e hora", placeholder="Ex: 2026-12-20 19:00")
            link = st.text_input("Link virtual (opcional)", placeholder="https://meet.google.com/...")
            loc_id = st.selectbox("Localização (opcional)", ["", "loc_fortaleza"])
            if st.form_submit_button(":material/add: Criar evento", type="primary", use_container_width=True):
                try:
                    event_repo.criar_evento(uid, titulo, data_ev, link, loc_id or None)
                    st.success("Evento criado!", icon=":material/check_circle:")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc), icon=":material/error:")

    with c2:
        titulo_secao("calendar_month", "Próximos eventos")
        eventos = event_repo.listar_eventos(uid)
        if not eventos:
            st.info("Nenhum evento cadastrado.", icon=":material/event_busy:")
        for ev in eventos:
            with cartao():
                st.markdown(f"##### {ev['titulo']}")
                detalhes = [
                    f":material/calendar_month: {ev['data_evento']}",
                    f":material/person: {ev['criador_nome']}",
                ]
                if ev.get("cidade"):
                    detalhes.append(f":material/location_on: {ev['cidade']}")
                st.caption("  ·  ".join(detalhes))
                if ev.get("link_virtual"):
                    st.caption(f":material/link: {ev['link_virtual']}")

                meu_status = ev.get("meu_status")
                selo = STATUS_EVENTO.get(meu_status) or (
                    f":gray-background[{meu_status}]" if meu_status else ":gray-background[Não respondido]"
                )
                st.markdown(f"Seu status: {selo}")

                b1, b2, b3 = st.columns(3)
                if b1.button(
                    ":material/check_circle: Confirmar",
                    key=f"ev_ok_{ev['event_id']}",
                    type="primary" if meu_status == "confirmado" else "secondary",
                    use_container_width=True,
                ):
                    event_repo.participar_evento(uid, ev["event_id"], "confirmado")
                    st.rerun()
                if b2.button(
                    ":material/star: Tenho interesse",
                    key=f"ev_int_{ev['event_id']}",
                    type="primary" if meu_status == "interessado" else "secondary",
                    use_container_width=True,
                ):
                    event_repo.participar_evento(uid, ev["event_id"], "interessado")
                    st.rerun()
                if b3.button(
                    ":material/cancel: Recusar",
                    key=f"ev_no_{ev['event_id']}",
                    type="primary" if meu_status == "recusado" else "secondary",
                    use_container_width=True,
                ):
                    event_repo.participar_evento(uid, ev["event_id"], "recusado")
                    st.rerun()


# ============================================================================
# TELA 5: AUDITORIA DE SEGURANÇA E DISPOSITIVOS CONFIÁVEIS
# ============================================================================
def render_seguranca(user: dict):
    uid = user["user_id"]
    titulo_pagina(
        "shield",
        "Segurança e auditoria",
        "Histórico de acessos e dispositivos confiáveis vinculados ao seu perfil.",
    )

    col1, col2 = st.columns([1.6, 1], gap="large")
    with col1:
        titulo_secao("history", "Histórico de logins (`AccessLog`)")
        historico = sec_repo.listar_historico_acesso(uid)
        if not historico:
            st.info("Nenhum registro de acesso encontrado.", icon=":material/inbox:")
        for item in historico:
            with cartao():
                status = item.get("status") or "-"
                selo = f":green-background[{status}]" if status == "sucesso" else f":red-background[{status}]"
                st.markdown(f"**{formatar_data(item['timestamp'])}**  {selo}")
                icone_dev = "smartphone" if item.get("dispositivo") == "mobile" else "computer"
                st.caption(
                    f":material/{icone_dev}: {item.get('dispositivo', '-')} ({item.get('so', '-')})  ·  "
                    f":material/location_on: {item.get('cidade', '-')}, {item.get('estado', '-')} - {item.get('pais', '-')}"
                )

    with col2:
        titulo_secao("phonelink_erase", "Revogar dispositivo confiável")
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
            if st.form_submit_button(
                ":material/link_off: Remover dispositivo", type="primary", use_container_width=True
            ):
                try:
                    removido = sec_repo.remover_dispositivo(
                        user_id=uid,
                        device_id=dev_id.strip(),
                        senha=senha_conf,
                        username=user["username"],
                    )
                    st.success(
                        f"Dispositivo '{removido}' desvinculado com sucesso!",
                        icon=":material/check_circle:",
                    )
                except Exception as exc:
                    st.error(str(exc), icon=":material/error:")


# ============================================================================
# ROTEAMENTO PRINCIPAL
# ============================================================================
usuario_logado = st.session_state["usuario"]

if not usuario_logado:
    render_auth()
else:
    perfil_atual = (
        user_repo.obter_perfil_detalhado(usuario_logado["user_id"], usuario_logado["user_id"])
        or usuario_logado
    )

    with st.sidebar:
        st.markdown(
            '<div class="x4-brand-sm"><div class="x4-logo sm">x4</div><span>x4good</span></div>',
            unsafe_allow_html=True,
        )
        with cartao():
            render_usuario(perfil_atual["nome"], perfil_atual["username"], tamanho=44)
            st.caption(rotulo_privacidade(perfil_atual["privacidade"]))
            if perfil_atual.get("bio"):
                st.caption(perfil_atual["bio"])
            if st.button(":material/account_circle: Meu perfil", use_container_width=True):
                abrir_perfil(usuario_logado["user_id"])

        st.caption("Navegação")
        menu = st.radio(
            "Navegação",
            list(PAGINAS),
            format_func=lambda pagina: PAGINAS[pagina],
            label_visibility="collapsed",
        )
        st.divider()
        if st.button(":material/logout: Sair", use_container_width=True):
            st.session_state["usuario"] = None
            st.session_state["alerta_login"] = None
            st.session_state["perfil_selecionado"] = None
            st.rerun()

    alerta = st.session_state.get("alerta_login")
    if alerta and alerta.get("alerta_seguranca"):
        motivos = []
        if alerta.get("dispositivo_novo"):
            motivos.append("dispositivo inédito")
        if alerta.get("local_novo"):
            motivos.append("localização inédita")
        st.warning(
            f"**Alerta de segurança:** detectamos acesso a partir de {', '.join(motivos)}. "
            "Verifique a aba **Segurança & Auditoria**.",
            icon=":material/gpp_maybe:",
        )

    if st.session_state.get("perfil_selecionado"):
        render_perfil_detalhe(usuario_logado["user_id"], st.session_state["perfil_selecionado"])
    elif menu == "Feed & Recomendações":
        render_feed(perfil_atual)
    elif menu == "Rede & Privacidade":
        render_conexoes(perfil_atual)
    elif menu == "Eventos":
        render_eventos(perfil_atual)
    elif menu == "Segurança & Auditoria":
        render_seguranca(perfil_atual)