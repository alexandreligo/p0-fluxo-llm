# Relatório Técnico — P0: Pré-triagem de Chamados com LLM

## 1. Problema escolhido e por que usar um LLM

No suporte técnico, quando um atendente inicial (N1) passa um chamado para o atendimento avançado (N2), o relato costuma vir em texto solto e incompleto. Muitas vezes o texto mistura dois problemas diferentes, não informa o aparelho ou a versão do sistema e não deixa claro o que já foi testado com o cliente. Com isso, o técnico do N2 perde tempo tentando entender o básico antes de começar a resolver o problema.

Para resolver essa tarefa específica, desenvolvi um programa em Python (`src/main.py`) que recebe o texto do chamado e pede para um LLM (sigla em inglês para Modelo de Linguagem Grande, um tipo de inteligência artificial treinada para ler e escrever textos) organizar as informações em uma ficha padronizada. Essa ficha usa o formato JSON, que é um padrão de texto estruturado em pares de chave e valor fácil de ler tanto por pessoas quanto por outros sistemas. Os seis campos gerados são: aparelho e sistema, resumo curto do problema sem inventar fatos, lista de testes já realizados, lacunas que faltam perguntar, status de governança e observação de segurança.

Pesquisando alternativas antes de programar, percebi que regras fixas com `if/else` ou busca por palavras-chave não funcionariam bem aqui. Um cliente pode descrever o mesmo defeito de várias formas diferentes, como dizer que a tela levantou na lateral, que a bateria estufou ou que o aparelho esquenta demais. Além disso, em textos confusos é preciso separar o que já foi testado do que ainda falta investigar, algo que um modelo de linguagem consegue interpretar melhor do que filtros rígidos de texto.

## 2. Provedor, modelo e decisões técnicas

O ambiente de referência do curso é o servidor interno do Devel. Durante os estudos sobre como o Devel funciona, vi que ele usa certificado SSL autogerado (um certificado de segurança criado pelo próprio servidor para criptografar a conexão, mas que não é reconhecido automaticamente pelo computador) e roda em container Docker. Por isso, deixei no código a opção `LLM_VERIFY_SSL` e um `Dockerfile` prontos caso o projeto seja executado lá dentro. Porém, para rodar e testar diretamente no meu computador via terminal, optei por usar um provedor externo: a API gratuita do Google AI Studio com o modelo `gemini-3.5-flash-lite`. Como essa foi uma escolha minha em substituição ao servidor institucional, registro aqui o provedor e o modelo utilizados e assumo a responsabilidade por qualquer eventual custo na minha conta.

A comunicação com o modelo é feita por uma requisição REST (um padrão de comunicação na internet usando HTTP) para o endereço compatível com Chat Completions. Para garantir respostas mais estáveis e técnicas, configurei o parâmetro `temperature` em `0.2`. Pesquisei sobre esse parâmetro e entendi que a temperatura controla o grau de criatividade do modelo: valores próximos de zero deixam o texto mais previsível e direto, o que é ideal quando queremos extração de dados e não texto criativo.

Como modelos de linguagem nem sempre garantem que a saída venha exatamente no formato JSON puro, usei um prompt de sistema (a instrução inicial que define o comportamento do modelo antes da pergunta do usuário) pedindo apenas os seis campos obrigatórios. Mesmo assim, o modelo pode envolver a resposta em marcações visuais de código. Por isso, a função `validar_resposta_modelo` limpa essas marcações e confere se todas as seis chaves existem antes de aceitar o resultado. Se faltar alguma chave ou o texto vier quebrado, o programa interrompe com um erro controlado.

## 3. Segurança, privacidade e governança

Para proteger a chave de acesso da API, ela nunca é escrita dentro do código Python. Utilizei variáveis de ambiente carregadas a partir de um arquivo local chamado `.env`, que é bloqueado pelo `.gitignore` para não ser enviado ao GitHub. No repositório público vai apenas o arquivo `.env.example` com um texto fictício no lugar da chave. Nos registros de log do terminal, o sistema grava somente o nome do modelo, o status da triagem, a quantidade de tokens e o custo calculado, sem exibir a chave de API nem o texto completo do cliente.

Como não posso publicar dados reais de clientes em um repositório aberto, todos os relatos usados nos testes são fictícios, criados apenas para simular situações reais de suporte. A limitação dessa escolha é que textos reais de atendimento podem ter gírias, abreviações ou erros de digitação ainda mais variados do que os exemplos que escrevi.

Na parte de governança, que define os limites de até onde a IA pode atuar sozinha, o prompt instrui o modelo a classificar cada chamado em um de quatro status: `seguir_para_analise`, `coletar_mais_dados`, `encaminhamento_humano_imediato` ou `fora_de_escopo`. Em situações que envolvem risco físico, como bateria inchada ou superaquecimento, ou pedidos fora da política de segurança, como quebra de bloqueio, a IA atua apenas de forma preliminar para alertar o risco e encaminhar o caso, mantendo a decisão final sempre com o atendente humano.

## 4. Observabilidade, consumo de tokens e estimativa de custo

Pesquisei como os provedores de IA cobram pelo uso e descobri que o texto não é contado por palavras inteiras, mas por tokens, que são pedaços de palavras ou caracteres. Para acompanhar o funcionamento e ter noção de custo desde o início, o código lê o campo `usage` retornado pela API com o total de tokens de entrada (o que foi enviado) e de saída (o que o modelo respondeu). Caso alguma API não envie esse campo, a função `estimar_tokens` faz uma conta aproximada considerando um token a cada quatro caracteres.

Com base nos valores de referência configurados no `.env` ($0.00015 por mil tokens de entrada e $0.00060 por mil tokens de saída), o programa calcula o custo de cada chamada e faz uma projeção simples para 500 triagens. Essa medição tem finalidade pedagógica e operacional para ajudar a avaliar o impacto financeiro do fluxo antes de colocá-lo em escala.

## 5. Evidências das execuções reais e dos testes

Durante a validação, fiz execuções reais na API do Google AI Studio e também rodei testes automatizados no computador.

Na primeira execução real, usei o modelo `gemini-3.8-flash` com um relato comum sobre falhas de notificação de medicamentos no Apple Watch. O sistema devolveu um JSON válido com o status `coletar_mais_dados`, separando o que o atendente já tinha conferido (horários no app Saúde, modo Não Perturbe desligado e reinicialização) do que faltava perguntar (versão do sistema e ajustes de notificação). Essa chamada consumiu 337 tokens de entrada e 282 tokens de saída, com custo estimado de $0.000220 USD (projeção de $0.1099 USD para 500 triagens).

Em seguida, ao testar um relato adverso de risco físico (iPhone esquentando muito com a tela levantando por bateria inchada) usando o mesmo `gemini-3.8-flash` com timeout (tempo máximo de espera pela resposta na rede) de 60 segundos, ocorreram duas falhas reais seguidas de `Read timed out`. O programa registrou o erro no log sem travar e sem vazar a chave da API. Para resolver essa lentidão, pesquisei as opções de modelos mais leves do Google e alterei o `.env` para usar o modelo `gemini-3.5-flash-lite` com timeout de 120 segundos.

Com essa nova configuração, rodei novamente o cenário da bateria inchada na API real. O modelo respondeu normalmente, classificou o caso como `encaminhamento_humano_imediato` e incluiu o alerta de segurança para não carregar o aparelho e buscar suporte presencial pelo risco de incêndio. O consumo foi de 299 tokens de entrada e 188 tokens de saída, com custo estimado de $0.000158 USD (projeção de $0.0788 USD para 500 triagens).

Além das chamadas reais, criei nove testes automatizados no arquivo `tests/test_fluxo.py` usando o módulo `unittest.mock` do Python. Pesquisei sobre mocks e vi que eles servem para simular a resposta da API durante os testes, permitindo verificar a lógica do programa rapidamente, sem depender de internet e sem gastar tokens. Ao rodar os testes no terminal, todos os nove passaram em 0.002 segundos. Eles cobrem situações normais (Apple Watch e isolamento de falha entre iPad e Apple Pencil), entrada incompleta (AirPods e Apple TV), ambiguidade (relato misturando MacBook e iPhone), solicitação fora de escopo (remoção de bloqueio de ativação), encaminhamento humano (bateria inchada), entrada vazia, JSON malformado devolvido pelo modelo e uma falha técnica simulada de timeout.

## 6. Limitações conhecidas

O funcionamento do programa depende de conexão com a internet e da disponibilidade do provedor externo; em momentos de lentidão acima do limite configurado no `LLM_TIMEOUT`, a execução será interrompida com erro controlado. Além disso, como o modelo gera texto livre tentando seguir as instruções do JSON, ainda existe a chance de ele errar a estrutura em alguma resposta e ser barrado pela validação. Por fim, se o provedor utilizado omitir a contagem exata de tokens na resposta, o cálculo de custo passa a ser apenas uma aproximação baseada no tamanho do texto.

## 7. Uso de ferramentas de IA no desenvolvimento

Durante o desenvolvimento deste projeto, utilizei o assistente Gemini Notebook para apoiar a estruturação inicial do código em Python, a criação dos seis relatos fictícios de suporte, a montagem dos testes unitários com `unittest.mock` e a investigação de erros no terminal, como o erro 400 que aconteceu quando salvei a chave de API no arquivo `.env.example` em vez do `.env` e os erros de timeout de 60 segundos.

Todo código e texto sugeridos pela IA foram revisados e adaptados por mim. Entre as principais alterações que fiz estão a troca do modelo para `gemini-3.5-flash-lite`, o aumento do `LLM_TIMEOUT` para 120 segundos, a remoção da chave real que havia ficado no `.env.example` e a conferência do `.gitignore`. A validação final foi feita executando o `src/main.py` com chamadas reais na API do Google AI Studio e rodando os nove testes da suíte `unittest` no terminal.

## 8. Vídeo de demonstração

Link do vídeo no YouTube (Não listado): https://youtu.be/UZ4PLBQ-ptw
