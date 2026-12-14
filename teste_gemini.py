
import os

from dotenv import load_dotenv
from google import genai

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
modelo = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

if not api_key:
    print("ERRO: GEMINI_API_KEY não encontrada.")
    raise SystemExit(1)

try:
    cliente = genai.Client(api_key=api_key)

    print("Testando conexão com o Gemini...")
    print("Modelo:", modelo)

    resposta = cliente.models.generate_content(
        model=modelo,
        contents="Responda somente: CONEXAO FUNCIONANDO"
    )

    print("\nRESPOSTA:")
    print(resposta.text)

except Exception as erro:
    print("\nFALHA NA CONEXÃO:")
    print("Tipo:", type(erro).__name__)
    print("Código:", getattr(erro, "code", "Não identificado"))
    print("Mensagem:", str(erro))
