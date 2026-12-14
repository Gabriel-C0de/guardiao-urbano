
import os
import uuid
import hmac

from PIL import Image, UnidentifiedImageError

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    jsonify,
    current_app,
    session
)

from werkzeug.utils import secure_filename

from app.db import get_db
from app.ia import analisar_imagem


main = Blueprint("main", __name__)

EXTENSOES_PERMITIDAS = {
    "jpg",
    "jpeg",
    "png",
    "webp"
}


def administrador_logado():
    return session.get("administrador_logado") is True


def exigir_administrador():
    if not administrador_logado():
        flash("Faça login para acessar essa área.", "aviso")
        return redirect(url_for("main.admin_login"))

    return None


def imagem_valida(arquivo):
    if not arquivo or not arquivo.filename:
        return False

    nome = secure_filename(arquivo.filename)

    if "." not in nome:
        return False

    extensao = nome.rsplit(".", 1)[1].lower()

    if extensao not in EXTENSOES_PERMITIDAS:
        return False

    try:
        arquivo.stream.seek(0)

        imagem = Image.open(arquivo.stream)
        imagem.verify()

        arquivo.stream.seek(0)

        return True

    except (UnidentifiedImageError, OSError, ValueError):
        arquivo.stream.seek(0)
        return False


def salvar_imagem(arquivo):
    if not imagem_valida(arquivo):
        return None

    extensao = secure_filename(
        arquivo.filename
    ).rsplit(".", 1)[1].lower()

    nome_final = f"{uuid.uuid4().hex}.{extensao}"

    caminho = os.path.join(
        current_app.config["UPLOAD_FOLDER"],
        nome_final
    )

    arquivo.stream.seek(0)
    arquivo.save(caminho)

    return nome_final


def consulta_ocorrencias_ativas():
    return """
        LOWER(TRIM(COALESCE(status, 'Pendente')))
        NOT IN (
            'resolvida',
            'resolvido',
            'concluída',
            'concluida',
            'concluído',
            'concluido',
            'encerrada',
            'encerrado',
            'cancelada',
            'cancelado'
        )
    """


def obter_estatisticas():
    db = get_db()

    total = db.execute("""
        SELECT COUNT(*) AS quantidade
        FROM ocorrencias
    """).fetchone()["quantidade"]

    ativas = db.execute(f"""
        SELECT COUNT(*) AS quantidade
        FROM ocorrencias
        WHERE {consulta_ocorrencias_ativas()}
    """).fetchone()["quantidade"]

    alta = db.execute(f"""
        SELECT COUNT(*) AS quantidade
        FROM ocorrencias
        WHERE {consulta_ocorrencias_ativas()}
        AND LOWER(TRIM(COALESCE(gravidade, '')))
        = 'alta'
    """).fetchone()["quantidade"]

    pendentes = db.execute("""
        SELECT COUNT(*) AS quantidade
        FROM ocorrencias
        WHERE LOWER(TRIM(COALESCE(status, '')))
        IN ('pendente', 'aguardando análise', 'aguardando analise')
    """).fetchone()["quantidade"]

    resolvidas = db.execute("""
        SELECT COUNT(*) AS quantidade
        FROM ocorrencias
        WHERE LOWER(TRIM(COALESCE(status, '')))
        IN (
            'resolvida',
            'resolvido',
            'concluída',
            'concluida',
            'concluído',
            'concluido'
        )
    """).fetchone()["quantidade"]

    categorias = db.execute("""
        SELECT
            COALESCE(categoria, 'Não classificada') AS categoria,
            COUNT(*) AS quantidade
        FROM ocorrencias
        GROUP BY categoria
        ORDER BY quantidade DESC
    """).fetchall()

    return {
        "total": total,
        "ativas": ativas,
        "alta": alta,
        "pendentes": pendentes,
        "resolvidas": resolvidas,
        "categorias": categorias
    }


def obter_conteudo_site():
    db = get_db()

    linhas = db.execute("""
        SELECT chave, valor
        FROM configuracoes_site
    """).fetchall()

    conteudo = {
        linha["chave"]: linha["valor"]
        for linha in linhas
    }

    conteudo.setdefault(
        "titulo",
        "Uma cidade melhor começa com quem vive nela."
    )

    conteudo.setdefault(
        "subtitulo",
        "Registre problemas urbanos, acompanhe ocorrências e ajude a construir uma cidade mais sustentável."
    )

    return conteudo


@main.route("/")
def index():
    db = get_db()

    stats = obter_estatisticas()

    recentes = db.execute(f"""
        SELECT *
        FROM ocorrencias
        WHERE {consulta_ocorrencias_ativas()}
        ORDER BY criado_em DESC
        LIMIT 5
    """).fetchall()

    banners = db.execute("""
        SELECT *
        FROM banners
        WHERE ativo = 1
        ORDER BY id DESC
    """).fetchall()

    return render_template(
        "index.html",
        stats=stats,
        recentes=recentes,
        banners=banners,
        conteudo=obter_conteudo_site()
    )


@main.route("/denunciar", methods=["GET", "POST"])
def denunciar():
    if request.method == "GET":
        return render_template("denunciar.html")

    nome = request.form.get("nome", "").strip()
    descricao = request.form.get("descricao", "").strip()
    endereco = request.form.get("endereco", "").strip()

    latitude_texto = request.form.get("latitude", "").strip()
    longitude_texto = request.form.get("longitude", "").strip()

    arquivo = request.files.get("imagem")

    if not nome or not descricao or not endereco:
        flash(
            "Preencha seu nome, a descrição e o endereço.",
            "erro"
        )
        return redirect(url_for("main.denunciar"))

    if not arquivo or not arquivo.filename:
        flash("Envie uma imagem da ocorrência.", "erro")
        return redirect(url_for("main.denunciar"))

    nome_imagem = salvar_imagem(arquivo)

    if not nome_imagem:
        flash(
            "Imagem inválida. Envie JPG, JPEG, PNG ou WEBP.",
            "erro"
        )
        return redirect(url_for("main.denunciar"))

    latitude = None
    longitude = None

    try:
        if latitude_texto and longitude_texto:
            latitude = float(latitude_texto)
            longitude = float(longitude_texto)

            if not (-90 <= latitude <= 90):
                raise ValueError()

            if not (-180 <= longitude <= 180):
                raise ValueError()

    except ValueError:
        flash("As coordenadas informadas são inválidas.", "erro")
        return redirect(url_for("main.denunciar"))

    db = get_db()

    cursor = db.execute("""
        INSERT INTO ocorrencias (
            nome,
            descricao,
            endereco,
            latitude,
            longitude,
            imagem,
            categoria,
            problema,
            gravidade,
            confianca,
            risco,
            solucao,
            status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        nome,
        descricao,
        endereco,
        latitude,
        longitude,
        nome_imagem,
        "Aguardando análise",
        "Aguardando análise",
        "Indeterminada",
        "Indeterminada",
        "Análise pendente",
        "Aguardando análise",
        "Pendente"
    ))

    ocorrencia_id = cursor.lastrowid
    db.commit()

    caminho_imagem = os.path.join(
        current_app.config["UPLOAD_FOLDER"],
        nome_imagem
    )

    # A ocorrência já foi salva. Uma falha na IA não apaga o registro.
    try:
        resultado = analisar_imagem(
            caminho_imagem,
            descricao
        )

        if isinstance(resultado, dict):
            db.execute("""
                UPDATE ocorrencias
                SET
                    categoria = ?,
                    problema = ?,
                    gravidade = ?,
                    confianca = ?,
                    risco = ?,
                    solucao = ?,
                    status = ?,
                    atualizado_em = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (
                resultado.get("categoria", "Não identificada"),
                resultado.get("problema", descricao),
                resultado.get("gravidade", "Indeterminada"),
                resultado.get("confianca", "Indeterminada"),
                resultado.get("risco", "Não identificado"),
                resultado.get("solucao", "Avaliação necessária"),
                "Analisada",
                ocorrencia_id
            ))

            db.commit()

    except Exception:
        current_app.logger.exception(
            "Não foi possível analisar a imagem da ocorrência %s",
            ocorrencia_id
        )

    flash(
        "Sua ocorrência foi registrada. Obrigado por colaborar!",
        "sucesso"
    )

    return redirect(
        url_for(
            "main.detalhe",
            ocorrencia_id=ocorrencia_id
        )
    )


@main.route("/mapa")
def mapa():
    return render_template("mapa.html")


@main.route("/api/ocorrencias")
def api_ocorrencias():
    db = get_db()

    ocorrencias = db.execute(f"""
        SELECT
            id,
            nome,
            descricao,
            endereco,
            latitude,
            longitude,
            imagem,
            categoria,
            problema,
            gravidade,
            confianca,
            risco,
            solucao,
            status,
            criado_em
        FROM ocorrencias
        WHERE {consulta_ocorrencias_ativas()}
        ORDER BY criado_em DESC
    """).fetchall()

    return jsonify([
        dict(item) for item in ocorrencias
    ])


@main.route("/api/estatisticas")
def api_estatisticas():
    db = get_db()

    stats = obter_estatisticas()

    gravidades = db.execute(f"""
        SELECT
            COALESCE(gravidade, 'Indeterminada') AS gravidade,
            COUNT(*) AS quantidade
        FROM ocorrencias
        WHERE {consulta_ocorrencias_ativas()}
        GROUP BY gravidade
    """).fetchall()

    sem_localizacao = db.execute(f"""
        SELECT COUNT(*) AS quantidade
        FROM ocorrencias
        WHERE {consulta_ocorrencias_ativas()}
        AND (
            latitude IS NULL
            OR longitude IS NULL
        )
    """).fetchone()["quantidade"]

    return jsonify({
        **stats,
        "categorias": [
            dict(item) for item in stats["categorias"]
        ],
        "gravidades": [
            dict(item) for item in gravidades
        ],
        "sem_localizacao": sem_localizacao
    })


@main.route("/ocorrencia/<int:ocorrencia_id>")
def detalhe(ocorrencia_id):
    db = get_db()

    ocorrencia = db.execute("""
        SELECT *
        FROM ocorrencias
        WHERE id = ?
    """, (ocorrencia_id,)).fetchone()

    if ocorrencia is None:
        flash("Ocorrência não encontrada.", "erro")
        return redirect(url_for("main.mapa"))

    return render_template(
        "detalhe.html",
        ocorrencia=ocorrencia
    )


# --------------------------------------------------
# ADMINISTRAÇÃO
# --------------------------------------------------

@main.route("/admin", methods=["GET", "POST"])
def admin_login():
    if administrador_logado():
        return redirect(url_for("main.admin"))

    if request.method == "POST":
        usuario = request.form.get("usuario", "")
        senha = request.form.get("senha", "")

        usuario_correto = os.getenv("ADMIN_USER", "")
        senha_correta = os.getenv("ADMIN_PASSWORD", "")

        if not usuario_correto or not senha_correta:
            flash(
                "Configure ADMIN_USER e ADMIN_PASSWORD no .env.",
                "erro"
            )
            return redirect(url_for("main.admin_login"))

        usuario_valido = hmac.compare_digest(
            usuario,
            usuario_correto
        )

        senha_valida = hmac.compare_digest(
            senha,
            senha_correta
        )

        if usuario_valido and senha_valida:
            session.clear()
            session["administrador_logado"] = True
            session.permanent = True

            flash("Acesso administrativo autorizado.", "sucesso")

            return redirect(url_for("main.admin_login"))

        flash("Usuário ou senha incorretos.", "erro")

    return render_template("admin_login.html")


@main.route("/admin/painel", methods=["GET", "POST"])
def admin():
    protecao = exigir_administrador()

    if protecao:
        return protecao

    db = get_db()

    if request.method == "POST":
        acao = request.form.get("acao", "")

        if acao == "salvar_conteudo":
            titulo = request.form.get("titulo", "").strip()
            subtitulo = request.form.get("subtitulo", "").strip()

            db.execute("""
                INSERT INTO configuracoes_site (chave, valor)
                VALUES ('titulo', ?)
                ON CONFLICT(chave)
                DO UPDATE SET valor = excluded.valor
            """, (titulo,))

            db.execute("""
                INSERT INTO configuracoes_site (chave, valor)
                VALUES ('subtitulo', ?)
                ON CONFLICT(chave)
                DO UPDATE SET valor = excluded.valor
            """, (subtitulo,))

            db.commit()

            flash("Conteúdo da página inicial atualizado.", "sucesso")

        elif acao == "adicionar_banner":
            titulo = request.form.get("banner_titulo", "").strip()
            subtitulo = request.form.get("banner_subtitulo", "").strip()
            arquivo = request.files.get("banner_imagem")

            if not titulo:
                flash("Informe o título do banner.", "erro")

            else:
                nome_imagem = None

                if arquivo and arquivo.filename:
                    nome_imagem = salvar_imagem(arquivo)

                    if not nome_imagem:
                        flash("A imagem do banner é inválida.", "erro")
                        return redirect(url_for("main.admin"))

                db.execute("""
                    INSERT INTO banners (
                        titulo,
                        subtitulo,
                        imagem,
                        ativo
                    )
                    VALUES (?, ?, ?, 1)
                """, (titulo, subtitulo, nome_imagem))

                db.commit()

                flash("Banner cadastrado.", "sucesso")

        elif acao == "alternar_banner":
            banner_id = request.form.get("banner_id", type=int)

            db.execute("""
                UPDATE banners
                SET ativo = CASE WHEN ativo = 1 THEN 0 ELSE 1 END
                WHERE id = ?
            """, (banner_id,))

            db.commit()

            flash("Situação do banner atualizada.", "sucesso")

        elif acao == "excluir_banner":
            banner_id = request.form.get("banner_id", type=int)

            banner = db.execute("""
                SELECT imagem
                FROM banners
                WHERE id = ?
            """, (banner_id,)).fetchone()

            db.execute(
                "DELETE FROM banners WHERE id = ?",
                (banner_id,)
            )

            db.commit()

            if banner and banner["imagem"]:
                caminho = os.path.join(
                    current_app.config["UPLOAD_FOLDER"],
                    banner["imagem"]
                )

                if os.path.isfile(caminho):
                    os.remove(caminho)

            flash("Banner removido.", "sucesso")

        elif acao == "resolver_ocorrencia":
            ocorrencia_id = request.form.get(
                "ocorrencia_id",
                type=int
            )

            db.execute("""
                UPDATE ocorrencias
                SET
                    status = 'Resolvida',
                    resolvida_em = CURRENT_TIMESTAMP,
                    atualizado_em = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (ocorrencia_id,))

            db.commit()

            flash("Ocorrência marcada como resolvida.", "sucesso")

        elif acao == "reativar_ocorrencia":
            ocorrencia_id = request.form.get(
                "ocorrencia_id",
                type=int
            )

            db.execute("""
                UPDATE ocorrencias
                SET
                    status = 'Pendente',
                    resolvida_em = NULL,
                    atualizado_em = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (ocorrencia_id,))

            db.commit()

            flash("Ocorrência reativada.", "sucesso")

        elif acao == "corrigir_localizacao":
            ocorrencia_id = request.form.get(
                "ocorrencia_id",
                type=int
            )

            endereco = request.form.get(
                "endereco",
                ""
            ).strip()

            latitude_texto = request.form.get("latitude", "").strip()
            longitude_texto = request.form.get("longitude", "").strip()

            try:
                latitude = float(latitude_texto)
                longitude = float(longitude_texto)

                if not (-90 <= latitude <= 90):
                    raise ValueError()

                if not (-180 <= longitude <= 180):
                    raise ValueError()

                if not endereco:
                    raise ValueError()

                db.execute("""
                    UPDATE ocorrencias
                    SET
                        endereco = ?,
                        latitude = ?,
                        longitude = ?,
                        atualizado_em = CURRENT_TIMESTAMP
                    WHERE id = ?
                """, (
                    endereco,
                    latitude,
                    longitude,
                    ocorrencia_id
                ))

                db.commit()

                flash("Localização atualizada.", "sucesso")

            except (ValueError, TypeError):
                flash("Confira o endereço e as coordenadas.", "erro")

        return redirect(url_for("main.admin"))

    ocorrencias = db.execute("""
        SELECT *
        FROM ocorrencias
        ORDER BY criado_em DESC
    """).fetchall()

    banners = db.execute("""
        SELECT *
        FROM banners
        ORDER BY id DESC
    """).fetchall()

    return render_template(
        "admin.html",
        ocorrencias=ocorrencias,
        banners=banners,
        stats=obter_estatisticas(),
        conteudo=obter_conteudo_site()
    )


@main.route("/admin/sair", methods=["POST"])
def admin_logout():
    protecao = exigir_administrador()

    if protecao:
        return protecao

    session.clear()

    flash("Você saiu do painel administrativo.", "sucesso")

    return redirect(url_for("main.index"))


@main.errorhandler(413)
def arquivo_muito_grande(erro):
    flash(
        "O arquivo enviado ultrapassa o limite de 5 MB.",
        "erro"
    )

    return redirect(url_for("main.denunciar"))
