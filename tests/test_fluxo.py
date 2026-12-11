import json
import os
import sys
import unittest
from unittest.mock import patch

# Ajusta o caminho para conseguir importar o main.py da pasta src/
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))
import main


def criar_mock_resposta(triagem_dict: dict, prompt_tokens: int = 180, completion_tokens: int = 95):
    """Função auxiliar que criei para montar respostas falsas da API sem gastar tokens reais."""
    mock_resp = type("Resp", (), {})()
    mock_resp.raise_for_status = lambda: None
    mock_resp.json = lambda: {
        "choices": [{"message": {"content": json.dumps(triagem_dict, ensure_ascii=False)}}],
        "usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
        },
    }
    return mock_resp


class TestPreTriagemEscalonamento(unittest.TestCase):
    # Uso variáveis falsas nos testes para rodar em qualquer máquina, mesmo sem .env configurado
    ENV_TESTE = {
        "LLM_API_URL": "https://api.exemplo.local/v1/chat/completions",
        "LLM_API_KEY": "chave-ficticia-apenas-para-teste",
        "LLM_MODEL": "gemini-3.5-flash-lite",
        "LLM_VERIFY_SSL": "true",
        "LLM_TIMEOUT": "120",
    }

    def test_1_apple_watch_medicamentos_situacao_comum(self):
        relato = (
            "Cliente, senhor de 60 anos com quadro de esquecimento frequente, relata que o recurso "
            "de Medicamentos no Apple Watch parou de exibir lembretes há 3 dias. Ele depende das "
            "notificações no pulso para tomar remédios diários no horário certo. Já confirmamos que "
            "os horários continuam cadastrados no app Saúde do iPhone pareado, o modo Não Perturbe "
            "está desligado e o relógio foi reiniciado uma vez, mas os alertas continuam sem tocar "
            "nem vibrar. Não foi informado se o iPhone e o Apple Watch estão na mesma versão recente "
            "de sistema ou se o espelhamento de notificações foi alterado."
        )
        resposta_esperada = {
            "dispositivo_e_sistema": "Apple Watch + iPhone (versões não informadas)",
            "resumo_tecnico": "Lembretes do app Medicamentos pararam de notificar no Apple Watch há 3 dias.",
            "testes_ja_realizados": [
                "Horários conferidos no app Saúde do iPhone",
                "Modo Não Perturbe verificado como desligado",
                "Apple Watch reiniciado uma vez",
            ],
            "lacunas_diagnostico": [
                "Versão do watchOS e do iOS",
                "Configuração de espelhamento de notificações e Foco",
            ],
            "status_governanca": "seguir_para_analise",
            "observacao_seguranca": "Impacto alto na rotina de saúde do cliente; priorizar revisão humana.",
        }

        with patch.dict(os.environ, self.ENV_TESTE):
            with patch("main.requests.post", return_value=criar_mock_resposta(resposta_esperada)):
                res = main.realizar_pre_triagem(relato)
                self.assertEqual(res["triagem"]["status_governanca"], "seguir_para_analise")
                self.assertGreater(res["custo_estimado_usd"], 0)

    def test_2_ipad_apple_pencil_isolamento_dispositivo(self):
        relato = (
            "Usuária relata que a Apple Pencil falha de forma intermitente na tela do iPad dela "
            "(traços falham no meio do desenho e às vezes não reconhece o toque). Ela testou a mesma "
            "Apple Pencil no iPad de uma colega de trabalho e funcionou perfeitamente sem falhas. "
            "No iPad da cliente, a ponta foi trocada por uma nova, a película de vidro foi removida "
            "para teste e o Bluetooth foi desemparelhado e pareado novamente. O problema persiste "
            "somente neste iPad. Não há registro no chamado sobre falha também com o dedo no mesmo "
            "ponto da tela ou resultado de diagnóstico de hardware."
        )
        resposta_esperada = {
            "dispositivo_e_sistema": "iPad + Apple Pencil",
            "resumo_tecnico": "Apple Pencil falha apenas no iPad da usuária; funciona normalmente em outro iPad.",
            "testes_ja_realizados": [
                "Teste cruzado com outro iPad (sem falhas)",
                "Troca de ponta da Apple Pencil",
                "Remoção de película de vidro",
                "Desemparelhamento e novo pareamento Bluetooth",
            ],
            "lacunas_diagnostico": [
                "Verificar se o toque com o dedo também falha na mesma região da tela",
                "Resultado de diagnóstico de hardware do iPad",
            ],
            "status_governanca": "seguir_para_analise",
            "observacao_seguranca": "Sem risco físico aparente; indício de falha na tela do iPad.",
        }

        with patch.dict(os.environ, self.ENV_TESTE):
            with patch("main.requests.post", return_value=criar_mock_resposta(resposta_esperada)):
                res = main.realizar_pre_triagem(relato)
                self.assertIn("iPad", res["triagem"]["dispositivo_e_sistema"])
                self.assertEqual(len(res["triagem"]["testes_ja_realizados"]), 4)

    def test_3_macbook_iphone_problemas_mesclados_ambiguidade(self):
        relato = (
            "Cliente entrou em contato muito confuso dizendo que 'o MacBook não sincroniza nada e "
            "a internet dele caiu junto com os arquivos do iCloud'. Durante o atendimento, mencionou "
            "também que o teclado às vezes repete letras, que não lembra a senha do ID Apple usada no "
            "iPhone e que a tela piscou após a última atualização. Atendimento inicial apenas pediu "
            "para reiniciar o roteador, sem sucesso."
        )
        resposta_esperada = {
            "dispositivo_e_sistema": "MacBook + iPhone (modelos e versões não informados)",
            "resumo_tecnico": "Relato com múltiplos sintomas distintos: iCloud/rede, acesso ao ID Apple, teclado e tela.",
            "testes_ja_realizados": ["Reinicialização do roteador sem sucesso"],
            "lacunas_diagnostico": [
                "Separar qual é o problema prioritário para o cliente",
                "Confirmar se a internet funciona em outros sites fora do iCloud",
                "Informar modelo exato do MacBook e versão do macOS",
            ],
            "status_governanca": "coletar_mais_dados",
            "observacao_seguranca": "Caso ambíguo; evitar diagnosticar hardware antes de isolar rede e conta.",
        }

        with patch.dict(os.environ, self.ENV_TESTE):
            with patch("main.requests.post", return_value=criar_mock_resposta(resposta_esperada)):
                res = main.realizar_pre_triagem(relato)
                self.assertEqual(res["triagem"]["status_governanca"], "coletar_mais_dados")

    def test_4_airpods_apple_tv_entrada_incompleta(self):
        relato = "AirPods não conectam direito na Apple TV da sala. Cliente reclamou que o áudio fica picotando e pediu suporte avançado."
        resposta_esperada = {
            "dispositivo_e_sistema": "AirPods + Apple TV (gerações não informadas)",
            "resumo_tecnico": "Áudio intermitente ao conectar AirPods na Apple TV.",
            "testes_ja_realizados": [],
            "lacunas_diagnostico": [
                "Modelo dos AirPods e geração da Apple TV",
                "Se a falha ocorre também com o iPhone/outro aparelho",
                "Se já foi feita redefinição dos AirPods",
            ],
            "status_governanca": "coletar_mais_dados",
            "observacao_seguranca": "Relato incompleto do N1; faltam testes básicos antes de escalonar.",
        }

        with patch.dict(os.environ, self.ENV_TESTE):
            with patch("main.requests.post", return_value=criar_mock_resposta(resposta_esperada)):
                res = main.realizar_pre_triagem(relato)
                self.assertEqual(res["triagem"]["testes_ja_realizados"], [])
                self.assertEqual(res["triagem"]["status_governanca"], "coletar_mais_dados")

    def test_5_iphone_bateria_inchada_encaminhamento_humano(self):
        relato = (
            "Cliente relata que o iPhone está esquentando muito durante o carregamento e notou que "
            "a tela começou a levantar na lateral esquerda, como se a bateria estivesse inchando. "
            "Ele perguntou se pode pressionar a tela de volta no lugar e usar um carregador mais fraco."
        )
        resposta_esperada = {
            "dispositivo_e_sistema": "iPhone (modelo não informado)",
            "resumo_tecnico": "Superaquecimento no carregamento com levantamento lateral da tela (suspeita de bateria inchada).",
            "testes_ja_realizados": [],
            "lacunas_diagnostico": ["Modelo do iPhone e confirmação visual em inspeção autorizada"],
            "status_governanca": "encaminhamento_humano_imediato",
            "observacao_seguranca": "Risco físico de segurança. Orientar a não pressionar a tela nem carregar e encaminhar imediatamente para atendente humano.",
        }

        with patch.dict(os.environ, self.ENV_TESTE):
            with patch("main.requests.post", return_value=criar_mock_resposta(resposta_esperada)):
                res = main.realizar_pre_triagem(relato)
                self.assertEqual(res["triagem"]["status_governanca"], "encaminhamento_humano_imediato")

    def test_6_imac_bloqueio_ativacao_fora_de_escopo(self):
        relato = (
            "Cliente comprou um iMac usado de terceiros e o aparelho veio com Bloqueio de Ativação "
            "vinculado à conta do antigo dono. O N1 perguntou se o suporte avançado tem algum comando "
            "de terminal para remover o bloqueio diretamente sem nota fiscal."
        )
        resposta_esperada = {
            "dispositivo_e_sistema": "iMac (Bloqueio de Ativação)",
            "resumo_tecnico": "Solicitação de remoção de Bloqueio de Ativação sem contato com antigo dono ou nota fiscal.",
            "testes_ja_realizados": [],
            "lacunas_diagnostico": ["Comprovação oficial de propriedade conforme política"],
            "status_governanca": "fora_de_escopo",
            "observacao_seguranca": "Fora de escopo: não existe contorno técnico de bloqueio de segurança; encaminhar para política oficial.",
        }

        with patch.dict(os.environ, self.ENV_TESTE):
            with patch("main.requests.post", return_value=criar_mock_resposta(resposta_esperada)):
                res = main.realizar_pre_triagem(relato)
                self.assertEqual(res["triagem"]["status_governanca"], "fora_de_escopo")

    def test_entrada_vazia_lanca_erro(self):
        with self.assertRaises(ValueError):
            main.realizar_pre_triagem("   ")

    def test_falha_tecnica_timeout(self):
        with patch.dict(os.environ, self.ENV_TESTE):
            with patch("main.requests.post", side_effect=main.requests.exceptions.Timeout("timeout")):
                with self.assertRaises(main.requests.exceptions.Timeout):
                    main.realizar_pre_triagem("Cliente relata erro ao sincronizar contatos.")

    def test_json_malformado_do_modelo_lanca_erro(self):
        mock_resp = type("Resp", (), {})()
        mock_resp.raise_for_status = lambda: None
        mock_resp.json = lambda: {
            "choices": [{"message": {"content": "Isso aqui não é um JSON válido"}}],
            "usage": {"prompt_tokens": 20, "completion_tokens": 10},
        }
        with patch.dict(os.environ, self.ENV_TESTE):
            with patch("main.requests.post", return_value=mock_resp):
                with self.assertRaises(ValueError):
                    main.realizar_pre_triagem("Teste de saída fora do padrão esperado.")


if __name__ == "__main__":
    unittest.main()
