# P0 - Pré-triagem de chamados de suporte com LLM

Este projeto é um script em Python que lê o texto de um chamado de suporte técnico e usa uma inteligência artificial para organizar as informações antes de passar o caso para um técnico mais avançado.

Em vez de devolver um texto solto, o programa pede para a IA responder em JSON (um formato de texto organizado por campos) dizendo qual é o aparelho, um resumo do problema, o que já foi testado, o que faltou perguntar e se existe algum risco físico (como bateria inchada) que precise de atendimento humano imediato.

## O que precisa para rodar

- Python 3.10 ou superior
- Bibliotecas do arquivo `requirements.txt` (`requests` para fazer a chamada na internet e `python-dotenv` para ler o arquivo de configuração)
- Uma chave de API gratuita do Google AI Studio

Para rodar direto no meu computador, usei a API do Google AI Studio com o modelo `gemini-3.5-flash-lite` no lugar do servidor interno do Devel. Como é um serviço externo, a chave e qualquer eventual custo ficam na minha responsabilidade.

## Arquivos do projeto

- `src/main.py`: código principal que chama a IA, confere se a resposta veio no formato certo e calcula uma estimativa de custo pelos tokens gastos.
- `tests/test_fluxo.py`: arquivo com 9 testes automáticos para checar se o código funciona em casos normais e em casos de erro.
- `.env.example`: modelo das configurações que o programa precisa, sem nenhuma senha real.
- `.gitignore`: lista de arquivos que o Git não deve enviar para o GitHub (como o `.env` com a chave e a pasta `.venv`).
- `Dockerfile`: arquivo opcional caso queira empacotar o código em um container para rodar no Devel.
- `requirements.txt`: lista das bibliotecas usadas no projeto.
- `RELATORIO.md`: anotações sobre como o projeto foi feito, testes reais e limitações.

## Como instalar do zero

1. Baixe o repositório e entre na pasta:
```bash
git clone https://github.com/alexandreligo/p0-fluxo-llm
cd p0-fluxo-llm
```

2. Crie e ative um ambiente virtual (`.venv`), que serve para isolar as bibliotecas deste projeto do resto do seu computador:
```bash
python3 -m venv .venv
source .venv/bin/activate
```
(No Windows, o segundo comando é `.venv\Scripts\activate`.)

3. Instale as bibliotecas necessárias:
```bash
python3 -m pip install -r requirements.txt
```

## Como configurar

Crie o seu arquivo `.env` copiando o modelo de exemplo:
```bash
cp .env.example .env
```

Abra o arquivo `.env` e coloque a sua chave do Google AI Studio na linha `LLM_API_KEY=`. As outras linhas já vêm preenchidas com o endereço da API, o modelo `gemini-3.5-flash-lite`, o tempo máximo de espera (`LLM_TIMEOUT=120` segundos) e valores de referência para calcular o custo aproximado.

Nunca coloque sua chave real dentro do `.env.example`, pois esse arquivo vai para o GitHub.

## Como usar

Rode o programa passando o texto do chamado entre aspas no terminal:
```bash
python3 src/main.py "Cliente relata que o iPhone está esquentando muito e a tela levantou na lateral, parecendo bateria inchada."
```

Se você rodar apenas `python3 src/main.py` sem escrever nada depois, o script usa um texto de exemplo que já está salvo no código.

Se precisar rodar no Devel LLM Portal usando Docker, gere a imagem para `linux/amd64` e suba o arquivo `.tar` no painel, preenchendo as variáveis por lá (com `LLM_VERIFY_SSL=false` por causa do certificado do servidor deles e `LLM_TIMEOUT=300`):
```bash
docker build --platform linux/amd64 -t seuemailgmailcom:latest .
docker save --platform linux/amd64 --output seuemailgmailcom.tar seuemailgmailcom:latest
```

## Como rodar os testes

Os testes usam simulações (chamadas de `mocks`) no lugar da API real, então rodam rápido, sem internet e sem gastar créditos:
```bash
python3 -m unittest discover -s tests -v
```

## Limitações

- Precisa de internet para chamar a API do Google; se demorar mais que o tempo configurado em `LLM_TIMEOUT`, o script para e avisa o erro.
- Às vezes a IA pode errar o formato JSON na resposta; quando isso acontece, o código recusa a resposta para não mostrar dados quebrados.
- Se a API não informar quantos tokens foram usados, o cálculo de custo faz uma conta aproximada pelo tamanho do texto.
- O script serve apenas para ajudar na triagem inicial; a decisão final do atendimento continua sendo do técnico.

## Vídeo de demonstração

Link do vídeo no YouTube (Não listado): https://youtu.be/UZ4PLBQ-ptw
