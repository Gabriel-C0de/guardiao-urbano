import os
import json
import base64
import logging
import mimetypes

from dotenv import load_dotenv
from google import genai
from google.genai import types
from groq import Groq


from dotenv import load_dotenv

BASE_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..")
)

load_dotenv(os.path.join(BASE_DIR, ".env"))

logger = logging.getLogger(__name__)


def resultado_pendente():
    """
    Retorna uma estrutura padrão quando nenhuma IA
    consegue concluir a análise.
    """

    return {
        "status": "Pendente",
        "categoria": "Aguardando análise",
        "problema": "A análise visual ainda não foi concluída.",
        "gravidade": "Indeterminada",
        "confianca": "Indeterminada",
        "risco": "Análise pendente",
        "solucao": "A ocorrência foi registrada e aguarda análise."
    }


def montar_prompt(descricao):
    """
    Instruções enviadas para as inteligências artificiais.
    """

    return f"""
Você é um assistente especializado em identificar problemas
urbanos e ambientais por meio de fotografias.

Analise cuidadosamente a imagem enviada e considere também
a descrição fornecida pelo cidadão.

DESCRIÇÃO DO CIDADÃO:
{descricao}

Identifique o problema urbano visível e produza uma análise
objetiva.

Responda SOMENTE com um objeto JSON válido, sem markdown,
sem explicações fora do JSON e sem cercas de código.

Utilize exatamente esta estrutura:

{{
    "categoria": "Categoria do problema",
    "problema": "Descrição do problema identificado",
    "gravidade": "Baixa, Média ou Alta",
    "confianca": "Baixa, Média ou Alta",
    "risco": "Descrição do risco para a população",
    "solucao": "Sugestão de solução urbana ou ambiental"
}}

Orientações:
- Não invente informações que não estejam visíveis.
- Se não for possível identificar o problema, informe isso.
- Não afirme que existe perigo quando a imagem não comprovar.
- Considere enchentes, drenagem, arborização, calor urbano,
  acessibilidade, mobilidade e conservação dos espaços públicos.
- Seja objetivo e utilize português brasileiro.
"""


def interpretar_resposta(texto):
    """
    Converte a resposta da IA em um dicionário.
    """

    if not texto:
        raise ValueError("A IA retornou uma resposta vazia.")

    texto = texto.strip()

    # Remove cercas de código, caso a IA as envie.
    if texto.startswith("```"):
        partes = texto.split("```")

        if len(partes) >= 2:
            texto = partes[1].strip()

            if texto.lower().startswith("json"):
                texto = texto[4:].strip()

    inicio = texto.find("{")
    fim = texto.rfind("}")

    if inicio == -1 or fim == -1:
        raise ValueError("A resposta não contém um JSON válido.")

    dados = json.loads(texto[inicio:fim + 1])

    campos = [
        "categoria",
        "problema",
        "gravidade",
        "confianca",
        "risco",
        "solucao"
    ]

    resultado = {}

    for campo in campos:
        valor = dados.get(campo)

        if not isinstance(valor, str) or not valor.strip():
            raise ValueError(
                f"A resposta não contém o campo válido: {campo}"
            )

        resultado[campo] = valor.strip()

    resultado["status"] = "Analisada"

    return resultado


def analisar_com_gemini(caminho_imagem, descricao):
    """
    Primeira tentativa: Google Gemini.
    """

    api_key = os.getenv("GEMINI_API_KEY")
    modelo = os.getenv(
        "GEMINI_MODEL",
        "gemini-3.8-flash"
    )

    if not api_key:
        raise RuntimeError("Chave do Gemini não configurada.")

    cliente = genai.Client(api_key=api_key)

    with open(caminho_imagem, "rb") as arquivo:
        imagem_bytes = arquivo.read()

    mime_type = (
        mimetypes.guess_type(caminho_imagem)[0]
        or "image/jpeg"
    )

    imagem = types.Part.from_bytes(
        data=imagem_bytes,
        mime_type=mime_type
    )

    resposta = cliente.models.generate_content(
        model=modelo,
        contents=[
            montar_prompt(descricao),
            imagem
        ]
    )

    return interpretar_resposta(resposta.text)


def analisar_com_groq(caminho_imagem, descricao):
    """
    Segunda tentativa: Groq com modelo de visão Qwen.
    """

    api_key = os.getenv("GROQ_API_KEY")
    modelo = os.getenv(
        "GROQ_MODEL",
        "qwen/qwen3.8-27b"
    )

    if not api_key:
        raise RuntimeError("Chave da Groq não configurada.")

    cliente = Groq(api_key=api_key)

    with open(caminho_imagem, "rb") as arquivo:
        imagem_bytes = arquivo.read()

    imagem_base64 = base64.b64encode(
        imagem_bytes
    ).decode("utf-8")

    mime_type = (
        mimetypes.guess_type(caminho_imagem)[0]
        or "image/jpeg"
    )

    imagem_data_url = (
        f"data:{mime_type};base64,{imagem_base64}"
    )

    resposta = cliente.chat.completions.create(
        model=modelo,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": montar_prompt(descricao)
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": imagem_data_url
                        }
                    }
                ]
            }
        ],
        temperature=0.2,
        max_completion_tokens=1024
    )

    texto = resposta.choices[0].message.content

    return interpretar_resposta(texto)


def analisar_imagem(caminho_imagem, descricao):
    """
    Controla a análise com duas inteligências artificiais.

    1. Tenta Gemini.
    2. Se falhar, tenta Groq.
    3. Se ambas falharem, mantém a ocorrência pendente.
    """

    if not os.path.isfile(caminho_imagem):
        logger.error("Imagem não encontrada para análise.")
        return resultado_pendente()

    # PRIMEIRA TENTATIVA: GEMINI
    try:
        resultado = analisar_com_gemini(
            caminho_imagem,
            descricao
        )

        logger.info("Análise concluída com Gemini.")

        return resultado

    except Exception as erro_gemini:
        logger.warning(
            "Gemini indisponível. Tentando Groq. Erro: %s",
            erro_gemini
        )

    # SEGUNDA TENTATIVA: GROQ
    try:
        resultado = analisar_com_groq(
            caminho_imagem,
            descricao
        )

        logger.info("Análise concluída com Groq.")

        return resultado

    except Exception as erro_groq:
        logger.error(
            "Gemini e Groq não conseguiram analisar a imagem. "
            "Erro Groq: %s",
            erro_groq
        )

        return resultado_pendente()
