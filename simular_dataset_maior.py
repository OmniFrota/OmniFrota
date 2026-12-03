"""Demonstra a IA preditiva integrada com um dataset maior.

Este script:
  1. Gera um dataset sintético com a mesma estrutura de colunas;
  2. Treina o modelo com MAE/R² (agora com dados para avaliação);
  3. Roda os mesmos cenários e mostra que as previsões passam a diferenciar.

Não altera o modelo de produção; treina num arquivo temporário.

Uso:
    python simular_dataset_maior.py
"""

import tempfile  # Cria um diretório temporário para os artefatos do teste.
from pathlib import Path  # Manipula caminhos de arquivos de forma multiplataforma.

import numpy as np  # Gera os valores aleatórios do dataset.
import pandas as pd  # Organiza amostras em uma tabela.

from orcamentos import ia_preditiva  # Reutiliza o treinamento e a previsão da aplicação.

RNG = np.random.default_rng(42)  # Mantém os dados simulados reproduzíveis.
N_LINHAS = 300  # Define o tamanho padrão do conjunto sintético.

TIPOS = [1, 2, 3]  # Categorias de veículos aceitas pelo modelo.
FUNCIONALIDADES = [1, 2, 3]  # Categorias de funcionalidades aceitas.


def gerar_dataset(n: int = N_LINHAS) -> pd.DataFrame:
    """Simula orçamentos com relação plausível entre as variáveis e o alvo."""
    qtd_veiculos = RNG.integers(1, 6, n)  # Sorteia a quantidade de veículos de cada amostra.
    qtd_pecas = RNG.integers(0, 25, n)  # Sorteia a quantidade de peças.
    ano_fabricacao = RNG.integers(2010, 2024, n)  # Sorteia anos de fabricação plausíveis.
    peso_toneladas = RNG.uniform(1.2, 40.0, n).round(2)  # Gera pesos com duas casas decimais.
    tipo_veiculo = RNG.choice(TIPOS, n)  # Escolhe uma categoria de veículo por linha.
    funcionalidade = RNG.choice(FUNCIONALIDADES, n)  # Escolhe uma funcionalidade por linha.
    quilometragem = RNG.integers(10_000, 900_000, n)  # Gera a quilometragem simulada.
    tempo_uso_meses = RNG.integers(1, 180, n)  # Gera o tempo de uso em meses.
    manutencao_recente = RNG.integers(0, 2, n)  # Gera o indicador de manutenção recente.
    data_ultima_manutencao = RNG.integers(0, 2, n)  # Indica se há data de manutenção.
    valor_ultima_manutencao = (RNG.uniform(0, 15_000, n)).round(2)  # Simula custos de manutenção.
    valor_pecas = (RNG.uniform(0, 10_000, n)).round(2)  # Simula custos das peças.

    # Regra geradora: peças, peso, quilometragem e manutenção elevam o custo.
    ruido = RNG.normal(0, 300, n)  # Adiciona variação aleatória aos valores calculados.
    valor = (  # Combina as variáveis para produzir o alvo sintético.
        500.0 * qtd_veiculos  # Considera o tamanho da frota.
        + 180.0 * qtd_pecas  # Considera a quantidade de peças.
        + 250.0 * peso_toneladas  # Considera o peso dos veículos.
        + 0.004 * quilometragem  # Considera o uso acumulado.
        + 12.0 * tempo_uso_meses  # Considera o tempo de uso.
        + 0.15 * valor_ultima_manutencao  # Considera gastos de manutenção.
        + 0.30 * valor_pecas  # Considera gastos com peças.
        + 400.0 * manutencao_recente  # Acrescenta custo para manutenção recente.
        + 800.0 * tipo_veiculo  # Considera a categoria do veículo.
        + ruido  # Inclui variação controlada no valor final.
    ).round(2)  # Arredonda o orçamento para centavos.

    return pd.DataFrame(  # Cria a tabela que será usada no treinamento temporário.
        {  # Mapeia as colunas às séries calculadas.
            "valor_orcamento": valor,  # Valor-alvo usado para treinar o modelo.
            "qtd_veiculos": qtd_veiculos,  # Quantidade de veículos da amostra.
            "qtd_pecas": qtd_pecas,  # Quantidade de peças consideradas.
            "ano_fabricacao": ano_fabricacao,  # Ano de fabricação simulado.
            "peso_toneladas": peso_toneladas,  # Peso do veículo em toneladas.
            "tipo_veiculo": tipo_veiculo,  # Categoria codificada do veículo.
            "funcionalidade": funcionalidade,  # Função codificada do veículo.
            "quilometragem": quilometragem,  # Quilometragem simulada.
            "tempo_uso_meses": tempo_uso_meses,  # Tempo de uso em meses.
            "manutencao_recente": manutencao_recente,  # Indicador de manutenção recente.
            "data_ultima_manutencao": data_ultima_manutencao,  # Indicador de data de manutenção.
            "valor_ultima_manutencao": valor_ultima_manutencao,  # Valor da manutenção simulada.
            "valor_pecas": valor_pecas,  # Valor simulado das peças.
        }
    )  # Retorna as amostras com as colunas do modelo.


CENARIOS = [  # Define casos manuais para comparar previsões do modelo.
    ("Van leve, sem manutenção", dict(
        qtd_veiculos=1, qtd_pecas=2, ano_fabricacao=2021, peso_toneladas=8.0,
        tipo_veiculo=1, funcionalidade=1, quilometragem=110000, tempo_uso_meses=24,
        manutencao_recente=0, data_ultima_manutencao=0,
        valor_ultima_manutencao=0.0, valor_pecas=450.0)),
    ("Caminhão pesado, manutenção", dict(
        qtd_veiculos=3, qtd_pecas=12, ano_fabricacao=2016, peso_toneladas=22.0,
        tipo_veiculo=3, funcionalidade=3, quilometragem=550000, tempo_uso_meses=96,
        manutencao_recente=1, data_ultima_manutencao=1,
        valor_ultima_manutencao=650000.0, valor_pecas=4800.0)),
    ("Carro médio", dict(
        qtd_veiculos=1, qtd_pecas=3, ano_fabricacao=2019, peso_toneladas=12.0,
        tipo_veiculo=1, funcionalidade=2, quilometragem=210000, tempo_uso_meses=48,
        manutencao_recente=1, data_ultima_manutencao=1,
        valor_ultima_manutencao=1800.0, valor_pecas=900.0)),
    ("Frota grande, frete pesado", dict(
        qtd_veiculos=5, qtd_pecas=20, ano_fabricacao=2014, peso_toneladas=40.0,
        tipo_veiculo=3, funcionalidade=3, quilometragem=800000, tempo_uso_meses=120,
        manutencao_recente=1, data_ultima_manutencao=1,
        valor_ultima_manutencao=12000.0, valor_pecas=9000.0)),
]


def main() -> None:
    dados = gerar_dataset()  # Gera os dados usados para avaliar o modelo.
    with tempfile.TemporaryDirectory() as tmp:  # Isola os arquivos desta simulação.
        caminho_dados = Path(tmp) / "orcamentos.csv"  # Define o CSV temporário.
        caminho_modelo = Path(tmp) / "modelo_teste.joblib"  # Define o artefato temporário do modelo.
        dados.to_csv(caminho_dados, index=False, header=False)  # Salva os dados no formato esperado pelo treinamento.

        print("=" * 70)  # Desenha o separador do relatório.
        print(f"TREINO COM DATASET SINTÉTICO ({len(dados)} linhas)")  # Exibe o tamanho do conjunto de treino.
        print("=" * 70)  # Fecha o cabeçalho da seção.
        ia_preditiva.treinar(caminho_dados, caminho_modelo)  # Treina sem alterar o modelo de produção.

        print("\n" + "=" * 70)  # Inicia a seção de previsões.
        print("PREVISÕES POR CENÁRIO (dataset maior)")  # Identifica a etapa do relatório.
        print("=" * 70)  # Desenha o separador da seção.
        for rotulo, caso in CENARIOS:  # Executa a previsão para cada caso definido.
            valor = ia_preditiva.prever(caso, caminho_modelo=caminho_modelo)  # Calcula o valor estimado.
            print(f"   {rotulo:<32} -> R$ {valor:>12,.2f}")  # Exibe o rótulo e o valor formatado.

        valores = [ia_preditiva.prever(c, caminho_modelo=caminho_modelo) for _, c in CENARIOS]  # Calcula novamente valores para comparar cenários.
        print(f"\n   cenários distintos: {len(set(round(v, 2) for v in valores))} de {len(valores)}")  # Resume quantas previsões diferem.


if __name__ == "__main__":  # Executa o script somente quando iniciado diretamente.
    main()  # Gera dados, treina o modelo temporário e imprime comparações.
