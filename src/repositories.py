import hashlib
import hmac
import re
import secrets
import uuid
from typing import Any
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.database import Neo4jConnection, load_queries


class BaseRepository:
    """Classe base com utilitários compartilhados entre os repositórios."""

    def __init__(self, db: Neo4jConnection, queries: dict[str, str] | None = None):
        self.db = db
        self.queries = queries if queries is not None else load_queries()

    def _q(self, name: str) -> str:
        if name not in self.queries:
            raise KeyError(f"Query '{name}' não encontrada em cypher/queries.cypher.")
        return self.queries[name]

    @staticmethod
    def _new_id(prefix: str) -> str:
        return f"{prefix}_{uuid.uuid4().hex[:8]}"

    @staticmethod
    def _extract_hashtags(texto: str) -> list[str]:
        if not texto:
            return []
        return sorted({tag.lower() for tag in re.findall(r"#(\w+)", texto)})

    @staticmethod
    def hash_senha(senha: str, salt: str | None = None) -> str:
        """Gera hash PBKDF2-HMAC-SHA256 no formato 'salt$hash'."""
        if not senha or len(senha) < 4:
            raise ValueError("A senha deve ter pelo menos 4 caracteres.")
        salt_hex = salt or secrets.token_hex(16)
        dk = hashlib.pbkdf2_hmac(
            "sha256",
            senha.encode("utf-8"),
            bytes.fromhex(salt_hex),
            100_000,
        )
        return f"{salt_hex}${dk.hex()}"

    @classmethod
    def verificar_senha(cls, senha_digitada: str, senha_armazenada: str) -> bool:
        """Verifica senha contra hash PBKDF2 (com fallback para SHA-256 simples do seed)."""
        if not senha_armazenada:
            return False
        if "$" in senha_armazenada:
            salt_hex, _ = senha_armazenada.split("$", 1)
            calculado = cls.hash_senha(senha_digitada, salt=salt_hex)
            return hmac.compare_digest(calculado, senha_armazenada)
        sha_simples = hashlib.sha256(senha_digitada.encode("utf-8")).hexdigest()
        return hmac.compare_digest(sha_simples, senha_armazenada)

    @classmethod
    def _serialize_value(cls, value: Any) -> Any:
        """Converte tipos nativos do Neo4j (DateTime, Date, Node) para tipos Python/JSON."""
        if hasattr(value, "to_native"):
            return value.to_native()
        if isinstance(value, list):
            return [cls._serialize_value(v) for v in value]
        if isinstance(value, dict):
            return {k: cls._serialize_value(v) for k, v in value.items()}
        return value

    @classmethod
    def _serialize_records(cls, records: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [cls._serialize_value(rec) for rec in records]


# REPOSITÓRIO DE USUÁRIOS E AUTENTICAÇÃO

class UserRepository(BaseRepository):
    def listar_usuarios(self) -> list[dict[str, Any]]:
        res = self.db.execute_read(self._q("listar_usuarios"))
        return self._serialize_records(res)

    def criar_perfil(
        self,
        username: str,
        nome: str,
        senha: str,
        bio: str = "",
        privacidade: str = "publico",
        user_id: str | None = None,
    ) -> str:
        priv = privacidade.strip().lower()
        if priv not in {"publico", "privado"}:
            raise ValueError("Privacidade deve ser 'publico' ou 'privado'.")
        if not username.strip() or not nome.strip():
            raise ValueError("Username e nome são obrigatórios.")

        uid = user_id or self._new_id("u")
        params = {
            "user_id": uid,
            "username": username.strip().lower(),
            "nome": nome.strip(),
            "bio": bio.strip(),
            "privacidade": priv,
            "senha_hash": self.hash_senha(senha),
        }
        self.db.execute_write(self._q("criar_perfil"), params)
        return uid

    def autenticar(self, username: str, senha: str) -> dict[str, Any] | None:
        res = self.db.execute_read(
            self._q("obter_usuario_auth"),
            {"username": username.strip().lower()},
        )
        if not res:
            return None
        user = res[0]
        if not self.verificar_senha(senha, user.get("senha_hash", "")):
            return None
        user.pop("senha_hash", None)
        return self._serialize_value(user)

    def buscar_usuarios(self, user_id: str, termo: str) -> list[dict[str, Any]]:
        if not termo or not termo.strip():
            return []
        res = self.db.execute_read(
            self._q("buscar_usuarios"),
            {"user_id": user_id, "termo": termo.strip()},
        )
        return self._serialize_records(res)

    def obter_perfil_detalhado(self, user_id: str, alvo_id: str) -> dict[str, Any] | None:
        res = self.db.execute_read(
            self._q("obter_perfil_detalhado"),
            {"user_id": user_id, "alvo_id": alvo_id},
        )
        if not res:
            return None
        perfil = self._serialize_value(res[0])
        perfil["seguidores"] = [
            s for s in perfil.get("seguidores", []) if s and s.get("user_id")
        ]
        return perfil


# REPOSITÓRIO DE GRAFO SOCIAL (SEGUIR, AMIZADE, BLOQUEIO, SILENCIAMENTO)

class SocialRepository(BaseRepository):
    def seguir_usuario(self, seguidor_id: str, seguido_id: str) -> str:
        if seguidor_id == seguido_id:
            raise ValueError("Um usuário não pode seguir a si mesmo.")
        res = self.db.execute_write(
            self._q("seguir_usuario"),
            {"seguidor_id": seguidor_id, "seguido_id": seguido_id},
        )
        if not res:
            raise ValueError("Não foi possível seguir (usuário inexistente ou bloqueado).")
        return res[0]["status"]

    def aceitar_seguidor(self, seguidor_id: str, seguido_id: str) -> str:
        res = self.db.execute_write(
            self._q("aceitar_seguidor"),
            {"seguidor_id": seguidor_id, "seguido_id": seguido_id},
        )
        if not res:
            raise ValueError("Solicitação pendente não encontrada ou bloqueada.")
        return res[0]["status"]

    def listar_solicitacoes_pendentes(self, user_id: str) -> list[dict[str, Any]]:
        res = self.db.execute_read(
            self._q("listar_solicitacoes_pendentes"),
            {"user_id": user_id},
        )
        return self._serialize_records(res)

    def parar_seguir(self, seguidor_id: str, seguido_id: str) -> None:
        self.db.execute_write(
            self._q("parar_seguir"),
            {"seguidor_id": seguidor_id, "seguido_id": seguido_id},
        )

    def remover_seguidor(self, seguidor_id: str, seguido_id: str) -> None:
        self.db.execute_write(
            self._q("remover_seguidor"),
            {"seguidor_id": seguidor_id, "seguido_id": seguido_id},
        )

    def listar_seguidos_de(self, user_id: str, perfil_id: str) -> list[dict[str, Any]]:
        res = self.db.execute_read(
            self._q("listar_seguidos_de"),
            {"user_id": user_id, "perfil_id": perfil_id},
        )
        return self._serialize_records(res)

    def bloquear(self, bloqueador_id: str, bloqueado_id: str, motivo: str = "") -> None:
        if bloqueador_id == bloqueado_id:
            raise ValueError("Um usuário não pode bloquear a si mesmo.")
        self.db.execute_write(
            self._q("bloquear"),
            {
                "bloqueador_id": bloqueador_id,
                "bloqueado_id": bloqueado_id,
                "motivo": motivo.strip(),
            },
        )

    def desbloquear(self, bloqueador_id: str, bloqueado_id: str) -> None:
        self.db.execute_write(
            self._q("desbloquear"),
            {"bloqueador_id": bloqueador_id, "bloqueado_id": bloqueado_id},
        )

    def mutar(self, mutador_id: str, mutado_id: str, duracao: str = "indeterminado") -> None:
        if mutador_id == mutado_id:
            raise ValueError("Um usuário não pode silenciar a si mesmo.")
        self.db.execute_write(
            self._q("mutar"),
            {
                "mutador_id": mutador_id,
                "mutado_id": mutado_id,
                "duracao": duracao,
            },
        )

    def desmutar(self, mutador_id: str, mutado_id: str) -> None:
        self.db.execute_write(
            self._q("desmutar"),
            {"mutador_id": mutador_id, "mutado_id": mutado_id},
        )

    def listar_bloqueados_e_mutados(self, user_id: str) -> dict[str, list[dict[str, Any]]]:
        res = self.db.execute_read(
            self._q("listar_bloqueados_e_mutados"),
            {"user_id": user_id},
        )
        if not res:
            return {"bloqueados": [], "mutados": []}
        row = res[0]
        bloqueados = [b for b in row.get("bloqueados", []) if b.get("user_id")]
        mutados = [m for m in row.get("mutados", []) if m.get("user_id")]
        return {"bloqueados": bloqueados, "mutados": mutados}


# REPOSITÓRIO DE CONTEÚDO, FEED E ENGAJAMENTO

class ContentRepository(BaseRepository):
    def listar_marcaveis(self, user_id: str) -> list[dict[str, Any]]:
        res = self.db.execute_read(
            self._q("listar_marcaveis"),
            {"user_id": user_id},
        )
        return self._serialize_records(res)

    def obter_feed(self, user_id: str) -> list[dict[str, Any]]:
        res = self.db.execute_read(self._q("obter_feed"), {"user_id": user_id})
        posts = self._serialize_records(res)
        for post in posts:
            post["midias"] = [
                m for m in post.get("midias", []) if m.get("media_id") is not None
            ]
        return posts

    def listar_posts_usuario(self, user_id: str, alvo_id: str) -> list[dict[str, Any]]:
        res = self.db.execute_read(
            self._q("listar_posts_usuario"),
            {"user_id": user_id, "alvo_id": alvo_id},
        )
        posts = self._serialize_records(res)
        for post in posts:
            post["midias"] = [
                m for m in post.get("midias", []) if m and m.get("media_id") is not None
            ]
        return posts

    def obter_compartilhamentos(self, user_id: str) -> list[dict[str, Any]]:
        res = self.db.execute_read(
            self._q("obter_compartilhamentos"),
            {"user_id": user_id},
        )
        return self._serialize_records(res)

    def postar(
        self,
        user_id: str,
        texto: str,
        topico: str | None = None,
        marcados_ids: list[str] | None = None,
        midias: list[dict[str, Any]] | None = None,
        patrocinado: bool = False,
        url_destino: str | None = None,
    ) -> str:
        midias_norm = []
        for idx, m in enumerate(midias or [], start=1):
            if m.get("url"):
                midias_norm.append(
                    {
                        "media_id": m.get("media_id") or self._new_id("m"),
                        "tipo": m.get("tipo", "imagem"),
                        "url": m["url"].strip(),
                        "ordem": m.get("ordem", idx),
                    }
                )

        if not (texto and texto.strip()) and not midias_norm:
            raise ValueError("A publicação precisa conter texto ou pelo menos uma mídia.")

        if patrocinado and not (url_destino and url_destino.strip()):
            raise ValueError("Publicações patrocinadas exigem uma URL de destino.")

        post_id = self._new_id("p")
        params = {
            "user_id": user_id,
            "post_id": post_id,
            "texto": (texto or "").strip(),
            "topico": topico.strip() if topico else None,
            "hashtags": self._extract_hashtags(texto or ""),
            "marcados_ids": marcados_ids or [],
            "midias": midias_norm,
            "patrocinado": bool(patrocinado),
            "ad_id": self._new_id("ad") if patrocinado else None,
            "url_destino": url_destino.strip() if url_destino else None,
        }
        res = self.db.execute_write(self._q("postar"), params)
        return res[0]["post_id"]

    def comentar(self, user_id: str, post_id: str, texto: str) -> str:
        if not texto or not texto.strip():
            raise ValueError("O comentário não pode ser vazio.")
        comment_id = self._new_id("c")
        params = {
            "user_id": user_id,
            "post_id": post_id,
            "comment_id": comment_id,
            "texto": texto.strip(),
            "hashtags": self._extract_hashtags(texto),
        }
        res = self.db.execute_write(self._q("comentar"), params)
        if not res:
            raise ValueError("Não foi possível comentar (post inexistente ou bloqueio ativo).")
        return res[0]["comment_id"]

    def compartilhar(self, user_id: str, post_id: str, comentario: str = "") -> str:
        res = self.db.execute_write(
            self._q("compartilhar"),
            {
                "user_id": user_id,
                "post_id": post_id,
                "comentario": comentario.strip(),
            },
        )
        if not res:
            raise ValueError("Post indisponível para compartilhamento.")
        return res[0]["post_id"]

    def like_post(self, user_id: str, post_id: str, reacao: str = "like") -> None:
        self.db.execute_write(
            self._q("like_post"),
            {"user_id": user_id, "post_id": post_id, "reacao": reacao},
        )

    def descurtir_post(self, user_id: str, post_id: str) -> None:
        self.db.execute_write(
            self._q("descurtir_post"),
            {"user_id": user_id, "post_id": post_id},
        )

    def like_comment(self, user_id: str, comment_id: str, reacao: str = "like") -> None:
        self.db.execute_write(
            self._q("like_comment"),
            {"user_id": user_id, "comment_id": comment_id, "reacao": reacao},
        )

    def like_advertisement(
        self,
        user_id: str,
        ad_id: str,
        reacao: str = "like",
    ) -> None:
        self.db.execute_write(
            self._q("like_advertisement"),
            {
                "user_id": user_id,
                "ad_id": ad_id,
                "reacao": reacao,
            },
        )

    def obter_curtidas_post(self, user_id: str, post_id: str) -> list[dict[str, Any]]:
        res = self.db.execute_read(
            self._q("obter_curtidas_post"),
            {"user_id": user_id, "post_id": post_id},
        )
        return self._serialize_records(res)

    def obter_comentarios_post(self, user_id: str, post_id: str) -> list[dict[str, Any]]:
        res = self.db.execute_read(
            self._q("obter_comentarios_post"),
            {"user_id": user_id, "post_id": post_id},
        )
        return self._serialize_records(res)

    def registrar_visualizacao(self, user_id: str, post_id: str) -> None:
        self.db.execute_write(
            self._q("registrar_visualizacao"),
            {"user_id": user_id, "post_id": post_id},
        )


# REPOSITÓRIO DE EVENTOS

class EventRepository(BaseRepository):
    def criar_evento(
        self,
        user_id: str,
        titulo: str,
        data_evento: str,
        link_virtual: str = "",
        location_id: str | None = None,
    ) -> str:
        if not titulo.strip() or not data_evento.strip():
            raise ValueError("Título e data do evento são obrigatórios.")
        event_id = self._new_id("ev")
        res = self.db.execute_write(
            self._q("criar_evento"),
            {
                "user_id": user_id,
                "event_id": event_id,
                "titulo": titulo.strip(),
                "data_evento": data_evento.strip(),
                "link_virtual": link_virtual.strip(),
                "location_id": location_id.strip() if location_id else None,
            },
        )
        return res[0]["event_id"]

    def listar_eventos(self, user_id: str) -> list[dict[str, Any]]:
        res = self.db.execute_read(
            self._q("listar_eventos"),
            {"user_id": user_id},
        )
        return self._serialize_records(res)

    def participar_evento(
        self,
        user_id: str,
        event_id: str,
        status: str = "confirmado",
    ) -> str:
        if status not in {"confirmado", "interessado", "recusado"}:
            raise ValueError("Status deve ser 'confirmado', 'interessado' ou 'recusado'.")
        res = self.db.execute_write(
            self._q("participar_evento"),
            {"user_id": user_id, "event_id": event_id, "status": status},
        )
        return res[0]["status"]


# REPOSITÓRIO DE RECOMENDAÇÕES (COMUNIDADES LOUVAIN)

class RecommendationRepository(BaseRepository):
    def listar_recomendacoes_perfis(self, user_id: str) -> list[dict[str, Any]]:
        res = self.db.execute_read(
            self._q("listar_recomendacoes_perfis"),
            {"user_id": user_id},
        )
        return self._serialize_records(res)

    def listar_recomendacoes_posts(self, user_id: str) -> list[dict[str, Any]]:
        res = self.db.execute_read(
            self._q("listar_recomendacoes_posts"),
            {"user_id": user_id},
        )
        return self._serialize_records(res)

    def listar_anuncios_sugeridos(self, user_id: str) -> list[dict[str, Any]]:
        res = self.db.execute_read(
            self._q("listar_anuncios_sugeridos"),
            {"user_id": user_id},
        )
        anuncios = self._serialize_records(res)
        for ad in anuncios:
            ad["midias"] = [
                m for m in ad.get("midias", []) if m and m.get("media_id") is not None
            ]
        return anuncios


# REPOSITÓRIO DE AUDITORIA E SEGURANÇA

class SecurityRepository(BaseRepository):
    def registrar_login(
        self,
        user_id: str,
        device_id: str,
        tipo_dev: str,
        so: str,
        location_id: str,
        cidade: str,
        estado: str,
        pais: str = "Brasil",
    ) -> dict[str, bool]:
        params = {
            "user_id": user_id,
            "log_id": self._new_id("log"),
            "device_id": device_id,
            "tipo_dev": tipo_dev,
            "so": so,
            "location_id": location_id,
            "cidade": cidade,
            "estado": estado,
            "pais": pais,
        }
        res = self.db.execute_write(self._q("registrar_login"), params)
        if not res:
            raise ValueError("Usuário não encontrado para registrar login.")
        return {
            "alerta_seguranca": bool(res[0]["alerta_seguranca"]),
            "dispositivo_novo": bool(res[0]["dispositivo_novo"]),
            "local_novo": bool(res[0]["local_novo"]),
        }

    def remover_dispositivo(
        self,
        user_id: str,
        device_id: str,
        senha: str,
        username: str,
    ) -> str:
        """Valida a senha do usuário e remove o vínculo USES_DEVICE do dispositivo."""
        auth_rows = self.db.execute_read(
            self._q("obter_usuario_auth"),
            {"username": username.strip().lower()},
        )
        if not auth_rows:
            raise ValueError("Usuário não encontrado.")

        senha_armazenada = auth_rows[0].get("senha_hash", "")
        if not self.verificar_senha(senha, senha_armazenada):
            raise PermissionError("Senha incorreta. Não foi possível remover o dispositivo.")

        res = self.db.execute_write(
            self._q("remover_dispositivo"),
            {
                "user_id": user_id,
                "device_id": device_id,
                "senha_hash": senha_armazenada,
            },
        )
        if not res:
            raise ValueError("Dispositivo não vinculado a este perfil.")
        return res[0]["device_id_removido"]

    def listar_historico_acesso(self, user_id: str) -> list[dict[str, Any]]:
        res = self.db.execute_read(
            self._q("listar_historico_acesso"),
            {"user_id": user_id},
        )
        return self._serialize_records(res)