"""Simulações da IA preditiva de orçamento integrada ao Django.

Executa:
  1. Cenários variados passando pelo formulário (OrcamentoIAForm);
  2. O mapeamento para as variáveis do modelo (_campo_predicao) e a previsão;
  3. Testes de borda do módulo orcamentos.ia_preditiva (erros esperados).

Uso:
    python simular_orcamentos.py
"""

import os  # Define variáveis de ambiente antes da inicialização do Django.
from pathlib import Path  # Constrói o caminho do modelo temporário inexistente.

import django  # Inicializa a configuração Django para carregar forms e views.

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "omnifrota.settings")  # Seleciona as configurações do projeto.
django.setup()  # Carrega aplicativos e configurações antes das importações Django.

from orcamentos import ia_preditiva  # noqa: E402
from core.forms import OrcamentoIAForm  # noqa: E402
from core.views import _campo_predicao, _prever_orcamento  # noqa: E402


CENARIOS = [  # Define entradas realistas para comparar resultados do modelo.
    {
        "rotulo": "Van leve, sem manutenção recente",  # Nome exibido para o primeiro caso.
        "dados": {  # Valores enviados ao formulário de orçamento.
            "veiculo": "Van", "modelo": "Sprinter", "ano_veiculo": 2021,
            "tempo_uso": 24, "quilometragem": 110000, "peso_toneladas": "8.0",
            "qtd_veiculos": 1, "qtd_pecas": 2, "valor_pecas": "450.00",
            "tipo_veiculo": "1", "funcionalidade": "1",
            "manutencao_recente": "0", "data_ultima_manutencao": "",
            "valor_ultima_manutencao": "0.00",
        },  # Fecha os dados do cenário de van.
    },
    {
        "rotulo": "Caminhão pesado, manutenção recente",  # Identifica o cenário de caminhão.
        "dados": {  # Preenche os dados de um veículo pesado.
            "veiculo": "Caminhão", "modelo": "Actros", "ano_veiculo": 2016,  # Identifica o veículo e ano do cenário.
            "tempo_uso": 96, "quilometragem": 550000, "peso_toneladas": "22.0",  # Descreve uso, distância e peso.
            "qtd_veiculos": 3, "qtd_pecas": 12, "valor_pecas": "4800.00",  # Define o tamanho da frota e custo de peças.
            "tipo_veiculo": "3", "funcionalidade": "3",  # Seleciona categoria pesada e função de carga.
            "manutencao_recente": "1", "data_ultima_manutencao": "2024-05-01",  # Indica manutenção recente e sua data.
            "valor_ultima_manutencao": "650000.00",  # Define o custo da manutenção informada.
        },  # Fecha os dados do cenário de caminhão.
    },
    {
        "rotulo": "Carro médio, uso moderado",  # Identifica o cenário de uso moderado.
        "dados": {  # Preenche os dados do carro.
            "veiculo": "Carro", "modelo": "Corolla", "ano_veiculo": 2019,  # Identifica o modelo e o ano.
            "tempo_uso": 48, "quilometragem": 210000, "peso_toneladas": "12.0",  # Descreve uso, distância e peso.
            "qtd_veiculos": 1, "qtd_pecas": 3, "valor_pecas": "900.00",  # Define quantidades e valor de peças.
            "tipo_veiculo": "1", "funcionalidade": "2",  # Seleciona a categoria e a funcionalidade.
            "manutencao_recente": "1", "data_ultima_manutencao": "2023-11-10",  # Informa manutenção recente e data.
            "valor_ultima_manutencao": "1800.00",  # Define o custo da manutenção.
        },  # Fecha os dados do cenário de carro.
    },
    {
        "rotulo": "Frota grande, frete pesado",  # Identifica o cenário de maior porte.
        "dados": {  # Preenche os dados da frota.
            "veiculo": "Carreta", "modelo": "R450", "ano_veiculo": 2014,  # Identifica o modelo e o ano da carreta.
            "tempo_uso": 120, "quilometragem": 800000, "peso_toneladas": "40.0",  # Descreve uso intenso, distância e peso.
            "qtd_veiculos": 5, "qtd_pecas": 20, "valor_pecas": "9000.00",  # Define frota e custo agregado de peças.
            "tipo_veiculo": "3", "funcionalidade": "3",  # Seleciona categoria pesada e função de carga.
            "manutencao_recente": "1", "data_ultima_manutencao": "2025-01-05",  # Informa manutenção recente e data.
            "valor_ultima_manutencao": "12000.00",  # Define o custo da manutenção.
        },  # Fecha os dados do cenário de frota.
    },
]


def separador(titulo: str) -> None:
    print("\n" + "=" * 70)  # Abre a seção com uma linha separadora.
    print(titulo)  # Exibe o título recebido.
    print("=" * 70)  # Fecha visualmente o cabeçalho.


def rodar_cenarios() -> None:
    separador("1) CENÁRIOS DE ORÇAMENTO")  # Identifica a seção de previsões.
    for cenario in CENARIOS:  # Percorre cada conjunto de dados definido.
        print(f"\n>> {cenario['rotulo']}")  # Exibe o nome do cenário atual.
        form = OrcamentoIAForm(data=cenario["dados"])  # Valida os dados com o formulário de produção.
        if not form.is_valid():  # Interrompe o caso se houver erro de validação.
            print(f"   [FALHA] formulário inválido: {form.errors.as_json()}")  # Exibe os erros encontrados.
            continue  # Avança para o próximo cenário.

        caso = _campo_predicao(form.cleaned_data)  # Converte os dados ao formato esperado pelo modelo.
        print(f"   entrada do modelo: {caso}")  # Mostra os valores enviados à previsão.

        previsao, total, desvio = _prever_orcamento(caso)  # Calcula a série mensal, o total e o desvio.
        print(f"   previsão mensal : {[f'R$ {v:,.2f}' for v in previsao]}")  # Exibe os valores mensais formatados.
        print(f"   valor total     : R$ {total:,.2f}")  # Exibe o total previsto.
        print(f"   taxa de desvio  : {desvio}")  # Exibe o desvio estimado.


def rodar_bordas() -> None:
    separador("2) TESTES DE BORDA DO MÓDULO ia_preditiva")  # Identifica a seção de validações negativas.

    print("\n>> prever() sem todos os campos obrigatórios")  # Anuncia o teste de campos ausentes.
    try:  # Tenta prever com entrada incompleta.
        ia_preditiva.prever({"qtd_veiculos": 1})  # Envia somente um campo obrigatório.
    except ValueError as erro:  # Captura a validação esperada do módulo.
        print(f"   ValueError esperado: {erro}")  # Exibe a mensagem de validação.

    print("\n>> prever() com modelo inexistente")  # Anuncia o teste de arquivo ausente.
    try:  # Tenta carregar um modelo que não existe.
        ia_preditiva.prever(  # Executa previsão com todas as entradas zeradas.
            {coluna: 0 for coluna in ia_preditiva.INPUT_FEATURES},  # Monta todos os campos obrigatórios.
            caminho_modelo=Path("modelo_inexistente.joblib"),  # Informa um caminho deliberadamente inexistente.
        )
    except FileNotFoundError as erro:  # Captura a ausência esperada do artefato.
        print(f"   FileNotFoundError esperado: {erro}")  # Exibe a mensagem do erro.

    print("\n>> carregar_dados() com CSV de cabeçalho aceito")  # Anuncia a verificação de leitura do CSV.
    dados = ia_preditiva.carregar_dados()  # Carrega os dados usando a rotina de produção.
    print(f"   linhas carregadas: {len(dados)}")  # Informa quantas amostras foram lidas.
    print(f"   colunas: {list(dados.columns)}")  # Exibe os nomes das colunas carregadas.


def rodar_reprodutibilidade() -> None:
    separador("3) REPRODUTIBILIDADE DO MODELO")  # Identifica a seção de repetibilidade.
    caso = {  # Define uma única entrada para previsões repetidas.
        "qtd_veiculos": 3, "qtd_pecas": 12, "ano_fabricacao": 2016,
        "peso_toneladas": 22.0, "tipo_veiculo": 3, "funcionalidade": 3,
        "quilometragem": 550000, "tempo_uso_meses": 96,
        "manutencao_recente": 1, "data_ultima_manutencao": 1,
        "valor_ultima_manutencao": 650000.0, "valor_pecas": 4800.0,
    }
    p1 = ia_preditiva.prever(caso)  # Calcula a primeira previsão.
    p2 = ia_preditiva.prever(caso)  # Repete a previsão com a mesma entrada.
    print(f"   previsão 1: R$ {p1:,.2f}")  # Exibe o primeiro resultado.
    print(f"   previsão 2: R$ {p2:,.2f}")  # Exibe o segundo resultado.
    print(f"   determinística: {p1 == p2}")  # Informa se os resultados foram iguais.


if __name__ == "__main__":  # Executa as simulações somente quando o script é iniciado diretamente.
    if not ia_preditiva.MODEL_PATH.exists():  # Confere se o modelo de produção está disponível.
        print("Modelo ausente; treinando...")  # Avisa que será necessário treinar o modelo.
        ia_preditiva.treinar()  # Gera o artefato padrão antes dos testes.
    rodar_cenarios()  # Executa cenários válidos do formulário.
    rodar_bordas()  # Verifica entradas inválidas e leitura do dataset.
    rodar_reprodutibilidade()  # Compara previsões repetidas.
    separador("FIM DAS SIMULAÇÕES")  # Marca o final da saída.
