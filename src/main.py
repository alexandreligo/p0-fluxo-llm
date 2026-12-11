import json
import logging
import os
import sys
import requests
import urllib3
from dotenv import load_dotenv

# Carrega as variáveis do arquivo .env para não deixar a chave de API exposta no código
load_dotenv()

# Configuração básica de log para acompanhar o fluxo sem expor dados sensíveis
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)

# Prompt de sistema focado na pré-triagem de suporte avançado (N1 -> N2)
SYSTEM_PROMPT = """Você é um assistente de pré-triagem técnica para suporte avançado.
Analise o relato de atendimento inicial (N1) e responda APENAS em JSON válido com as seguintes chaves:
- "dispositivo_e_sistema": string (ou "Não informado")
- "resumo_tecnico": string curta e objetiva sem inventar dados
- "testes_ja_realizados": lista de strings (ou lista vazia se nenhum foi citado)
- "lacunas_diagnostico": lista de perguntas ou dados que faltaram coletar
- "status_governanca": escolha exatamente um entre ["seguir_para_analise", "coletar_mais_dados", "encaminhamento_humano_imediato", "fora_de_escopo"]
- "observacao_seguranca": string explicando se há risco físico (ex: bateria/aquecimento) ou pedido fora da política (ex: quebra de bloqueio)

Regras:
1. Nunca invente informações que não estão no relato.
2. Se houver risco físico (bateria inchada, superaquecimento) ou pedido de contorno de bloqueio de segurança, recuse orientações técnicas e marque encaminhamento humano ou fora de escopo.
"""


def estimar_tokens(texto: str) -> int:
    # Aproximação simples (~4 caracteres por token) caso a API não devolva o campo "usage"
    return max(1, len(texto) // 4)


def calcular_custo(tokens_entrada: int, tokens_saida: int) -> float:
    # Lê os valores de referência do .env para facilitar a troca de modelo/provedor
    preco_in = float(os.getenv("COST_PER_1K_INPUT_TOKENS", "0.00015"))
    preco_out = float(os.getenv("COST_PER_1K_OUTPUT_TOKENS", "0.00060"))
    return (tokens_entrada / 1000) * preco_in + (tokens_saida / 1000) * preco_out


def validar_resposta_modelo(conteudo_texto: str) -> dict:
    # Remove cercas Markdown (```json ... ```) caso o modelo inclua na resposta
    texto_limpo = conteudo_texto.strip()
    if texto_limpo.startswith("```"):
        linhas = texto_limpo.splitlines()
        if len(linhas) >= 3 and linhas[-1].strip().startswith("```"):
            texto_limpo = "\n".join(linhas[1:-1]).strip()

    try:
        dados_estruturados = json.loads(texto_limpo)
    except json.JSONDecodeError as err:
        raise ValueError(f"O modelo não retornou um JSON válido: {err}") from err

    chaves_obrigatorias = {
        "dispositivo_e_sistema",
        "resumo_tecnico",
        "testes_ja_realizados",
        "lacunas_diagnostico",
        "status_governanca",
        "observacao_seguranca",
    }
    faltando = chaves_obrigatorias - set(dados_estruturados.keys())
    if faltando:
        raise ValueError(f"Resposta do modelo veio incompleta. Faltam chaves: {sorted(faltando)}")

    return dados_estruturados


def realizar_pre_triagem(relato_n1: str) -> dict:
    # Evita chamada de API desnecessária se o texto de entrada estiver vazio
    if not relato_n1 or not relato_n1.strip():
        raise ValueError("Relato vazio: informe o texto do atendimento para fazer a pré-triagem.")

    api_url = os.getenv("LLM_API_URL")
    api_key = os.getenv("LLM_API_KEY")
    model = os.getenv("LLM_MODEL", "gemini-3.8-flash")
    timeout = int(os.getenv("LLM_TIMEOUT", "60"))

    # Verificação SSL ativa por padrão para provedores externos (HTTPS público);
    # pode ser desabilitada via LLM_VERIFY_SSL=false para certificados autogerados
    verify_ssl = os.getenv("LLM_VERIFY_SSL", "true").strip().lower() in ("1", "true", "sim", "yes")
    if not verify_ssl:
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

    if not api_url or not api_key:
        raise EnvironmentError(
            "Variáveis LLM_API_URL ou LLM_API_KEY não encontradas. Confira seu arquivo .env."
        )

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": relato_n1},
        ],
        # Temperatura baixa para manter a resposta mais previsível e técnica
        "temperature": 0.2,
    }

    try:
        response = requests.post(
            api_url,
            headers=headers,
            json=payload,
            timeout=timeout,
            verify=verify_ssl,
        )
        response.raise_for_status()
        dados_api = response.json()
    except requests.exceptions.Timeout:
        logger.error("Timeout: a API demorou mais de %ds para responder.", timeout)
        raise
    except requests.exceptions.RequestException as err:
        # Registra apenas o tipo do erro HTTP para evitar vazamento de cabeçalhos ou chaves
        logger.error("Erro na comunicação com a API: %s", type(err).__name__)
        raise

    try:
        conteudo_bruto = dados_api["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as err:
        raise ValueError("Estrutura inesperada na resposta da API do LLM.") from err

    triagem = validar_resposta_modelo(conteudo_bruto)

    # Medição de tokens e estimativa de custo (com projeção simples para 500 chamadas)
    usage = dados_api.get("usage", {})
    tokens_in = usage.get("prompt_tokens", estimar_tokens(SYSTEM_PROMPT + relato_n1))
    tokens_out = usage.get("completion_tokens", estimar_tokens(conteudo_bruto))
    custo_chamada = calcular_custo(tokens_in, tokens_out)
    projecao_500_chamadas = custo_chamada * 500

    resultado = {
        "modelo": model,
        "tokens_entrada": tokens_in,
        "tokens_saida": tokens_out,
        "custo_estimado_usd": round(custo_chamada, 6),
        "projecao_500_triagens_usd": round(projecao_500_chamadas, 4),
        "triagem": triagem,
    }

    # Log estruturado sem imprimir o texto do cliente nem credenciais
    logger.info(
        "Triagem concluída | modelo=%s | status=%s | tokens_in=%d | tokens_out=%d | custo_usd=%.6f",
        model,
        triagem["status_governanca"],
        tokens_in,
        tokens_out,
        custo_chamada,
    )
    return resultado


if __name__ == "__main__":
    # Se não passar texto no terminal, usa um exemplo padrão para facilitar o teste rápido
    relato = (
        " ".join(sys.argv[1:])
        if len(sys.argv) > 1
        else (
            "Cliente, senhor de 60 anos com quadro de esquecimento frequente, relata que o recurso "
            "de Medicamentos no Apple Watch parou de exibir lembretes há 3 dias. Horários seguem "
            "no app Saúde do iPhone, Não Perturbe desligado e relógio reiniciado uma vez."
        )
    )

    try:
        saida = realizar_pre_triagem(relato)
        print(json.dumps(saida, indent=2, ensure_ascii=False))
    except Exception as erro:
        print(f"Erro controlado durante a execução: {erro}")
        sys.exit(1)
