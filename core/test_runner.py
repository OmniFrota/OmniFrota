import json
import inspect
import json  # Serializa o relatório de execução dos testes.
import inspect  # Consulta a descrição e o código-fonte dos métodos de teste.
import os  # Executa operações de arquivos e substituições atômicas.
import tempfile  # Cria arquivos temporários para salvar o relatório com segurança.
from pathlib import Path  # Manipula caminhos de arquivos de forma multiplataforma.
import unittest  # Fornece as classes base do runner de testes.
from django.test.runner import DiscoverRunner
from django.conf import settings  # Obtém as configurações do projeto Django.
from django.test.runner import DiscoverRunner  # Reutiliza a descoberta e execução padrão de testes.
from django.utils import timezone  # Gera o horário local da execução.
class ReportTestResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):  # Inicializa o resultado padrão e a lista de casos detalhados.
        super().__init__(*args, **kwargs)  # Mantém o comportamento de unittest.
        self.cases = []  # Armazena os resultados individuais dos testes.

    @staticmethod
    def _explicacao(test):
        descricao = test.shortDescription()  # Obtém a descrição fornecida pelo próprio teste.
        if descricao:  # Prioriza uma descrição explícita quando disponível.
            return descricao  # Retorna a descrição curta do teste.

        try:  # Tenta obter o comentário inline da declaração do método de teste.
            metodo = getattr(type(test), test._testMethodName)  # Localiza o método executado na classe.
            linha = inspect.getsourcelines(metodo)[0][0]  # Lê a primeira linha do método.
            _, separador, comentario = linha.partition('#')  # Separa o código do comentário inline.
            if separador and comentario.strip():  # Confere se existe comentário com conteúdo.
                return comentario.strip().rstrip('.')  # Usa o comentário como descrição legível.
        except (OSError, TypeError):  # Lida com fontes indisponíveis ou objetos incompatíveis.
            pass  # Continua para a descrição derivada do nome.

        nome = test._testMethodName.removeprefix('test_').replace('_', ' ')  # Converte o nome do método em texto.
        return f'Verifica {nome}.'  # Cria uma descrição padrão para o caso.

    def _registrar_caso(self, test, status, detalhe=None, nome=None):  # Guarda os dados de um caso executado.
        caso = {  # Monta o registro serializável do teste.
            'nome': nome or self.getDescription(test),  # Usa o nome fornecido ou a descrição do runner.
            'explicacao': self._explicacao(test),  # Inclui uma explicação legível do objetivo.
            'status': status,  # Registra o estado final do caso.
        }
        if detalhe:  # Anexa detalhes apenas quando foram informados.
            caso['detalhe'] = detalhe  # Guarda a mensagem de falha, erro ou motivo de ignorar.
        self.cases.append(caso)  # Adiciona o caso ao relatório em memória.

    def addSuccess(self, test):  # Registra o resultado de um teste aprovado.
        super().addSuccess(test)  # Mantém a notificação padrão do unittest.
        self._registrar_caso(test, 'passou')  # Adiciona o caso ao relatório.

    def addFailure(self, test, err):  # Registra uma falha de asserção.
        super().addFailure(test, err)  # Mantém o registro padrão da falha.
        self._registrar_caso(test, 'falhou', self._exc_info_to_string(err, test))  # Salva a mensagem detalhada da falha.

    def addError(self, test, err):  # Registra uma exceção não prevista no teste.
        super().addError(test, err)  # Mantém o registro padrão do erro.
        self._registrar_caso(test, 'erro', self._exc_info_to_string(err, test))  # Salva a mensagem detalhada do erro.

    def addSkip(self, test, reason):  # Registra um teste ignorado.
        super().addSkip(test, reason)  # Mantém a notificação padrão do unittest.
        self._registrar_caso(test, 'ignorado', reason)  # Inclui o motivo do skip.

    def addExpectedFailure(self, test, err):  # Registra uma falha marcada como esperada.
        super().addExpectedFailure(test, err)  # Mantém o tratamento padrão da falha esperada.
        self._registrar_caso(test, 'ignorado', 'Falha esperada pelo teste.')  # Classifica o caso como ignorado no resumo.

    def addUnexpectedSuccess(self, test):  # Registra um teste que passou inesperadamente.
        super().addUnexpectedSuccess(test)  # Mantém o comportamento padrão do unittest.
        self._registrar_caso(  # Classifica a expectativa não atendida como falha.
            test,  # Caso de teste que passou.
            'falhou',  # Status apresentado no relatório.
            'O teste passou apesar de estar marcado como falha esperada.',  # Explica a inconsistência.
        )

    def addSubTest(self, test, subtest, err):  # Registra falhas e erros de subtestes parametrizados.
        super().addSubTest(test, subtest, err)  # Mantém o processamento padrão do unittest.
        if err is None:  # Não cria registros adicionais para subtestes aprovados.
            return  # Encerra o tratamento quando não há erro.
        status = 'falhou' if issubclass(err[0], test.failureException) else 'erro'  # Distingue falha de asserção de exceção.
        self._registrar_caso(  # Armazena o subteste com seus detalhes.
            test,  # Teste que contém o subteste.
            status,  # Classificação derivada do tipo da exceção.
            self._exc_info_to_string(err, test),  # Texto detalhado do erro.
            nome=f'{self.getDescription(test)} ({subtest})',  # Acrescenta a identificação do subteste.
        )


class TestReportRunner(DiscoverRunner):
    def get_resultclass(self):  # Informa ao runner qual classe acumula os resultados detalhados.
        return ReportTestResult  # Usa o resultado personalizado desta aplicação.

    def run_suite(self, suite, **kwargs):  # Executa a suíte e persiste seu relatório ao final.
        resultado = super().run_suite(suite, **kwargs)  # Delega a execução ao runner do Django.
        if hasattr(resultado, 'cases'):  # Confere se o resultado contém os casos personalizados.
            self._salvar_relatorio(resultado)  # Salva o relatório para consulta posterior.
        return resultado  # Preserva o objeto de resultado original.

    @staticmethod
    def _salvar_relatorio(resultado):  # Monta e grava um resumo JSON dos resultados.
        totais = {  # Conta os casos por estado.
            'passou': sum(caso['status'] == 'passou' for caso in resultado.cases),  # Total de testes aprovados.
            'falhou': sum(caso['status'] == 'falhou' for caso in resultado.cases),  # Total de falhas de teste.
            'erro': sum(caso['status'] == 'erro' for caso in resultado.cases),  # Total de erros de execução.
            'ignorado': sum(caso['status'] == 'ignorado' for caso in resultado.cases),  # Total de testes ignorados.
        }
        documento = {  # Prepara os dados persistidos no relatório.
            'executado_em': timezone.localtime().isoformat(timespec='seconds'),  # Registra a hora local da execução.
            'total': resultado.testsRun,  # Registra quantos testes foram executados.
            'totais': totais,  # Inclui as contagens agrupadas por status.
            'status': 'aprovado' if resultado.wasSuccessful() else 'com_falhas',  # Resume o resultado geral da suíte.
            'casos': resultado.cases,  # Inclui os detalhes individuais dos casos.
        }
        diretorio = Path(settings.BASE_DIR) / '.test-results'  # Define a pasta de relatórios na raiz do projeto.
        diretorio.mkdir(parents=True, exist_ok=True)  # Cria a pasta caso ainda não exista.
        descritor, caminho_temporario = tempfile.mkstemp(dir=diretorio, suffix='.tmp')  # Cria arquivo temporário no mesmo diretório.
        try:  # Garante a substituição do relatório por uma operação atômica.
            with os.fdopen(descritor, 'w', encoding='utf-8') as arquivo:  # Abre o descritor como arquivo de texto UTF-8.
                json.dump(documento, arquivo, ensure_ascii=False, indent=2)  # Grava o relatório formatado preservando acentos.
            os.replace(caminho_temporario, diretorio / 'latest.json')  # Publica o arquivo completo no caminho definitivo.
        finally:  # Limpa o temporário se a gravação ou substituição falhar.
            if os.path.exists(caminho_temporario):  # Confere se o temporário ainda existe.
                os.unlink(caminho_temporario)  # Remove o arquivo temporário remanescente.