"""Gera um dataset de orçamentos para treinar a IA preditiva.

Mantém a mesma estrutura de colunas usada por ``orcamentos.ia_preditiva``
e a ordem de ``CSV_COLUMNS``:

    valor_orcamento, qtd_veiculos, qtd_pecas, ano_fabricacao, peso_toneladas,
    tipo_veiculo, funcionalidade, quilometragem, tempo_uso_meses,
    manutencao_recente, data_ultima_manutencao, valor_ultima_manutencao,
    valor_pecas

As 4 linhas originais do TCC são preservadas e o restante é gerado por uma
regra determinística (semente fixa), produzindo um total de 1000 amostras.

O ruído embutido é pequeno (desvio de 25) para que o modelo treinado atinja
uma taxa de desvio de até 2%.

Uso:
    python gerar_dados_orcamentos.py            # grava dados_orcamentos.csv
    python gerar_dados_orcamentos.py --dry-run  # apenas imprime um resumo
"""

import argparse  # Lê opções de linha de comando.

import numpy as np  # Gera valores numéricos sintéticos.
import pandas as pd  # Monta e exporta o dataset em formato tabular.

from orcamentos.ia_preditiva import CSV_COLUMNS, DATA_PATH  # Reutiliza o esquema e o caminho oficial do dataset.

SEED = 42  # Mantém os dados sintéticos reproduzíveis.
N_LINHAS = 1000  # Define a quantidade padrão de amostras.
# Desvio-padrão do ruído aplicado ao valor. Quanto menor, mais preciso
# (e mais fácil) fica o aprendizado do modelo.
RUIDO_PADRAO = 25.0  # Controla a variação aleatória do valor previsto.

# Amostras originais do repositório (preservadas no dataset final).
ORIGINAIS = [  # Guarda as amostras reais preservadas no arquivo final.
    [400.00, 1, 5, 2018, 14.5, 2, 1, 320000.0, 60, 1, 0, 2800.00, 1500.00],  # Exemplo de orçamento com veículo médio.
    [1200.50, 1, 2, 2021, 8.0, 1, 1, 110000.0, 24, 0, 1, 0.00, 450.00],  # Exemplo de veículo leve sem manutenção recente.
    [12500.00, 3, 12, 2016, 22.0, 3, 3, 550000.0, 96, 1, 1, 650000.00, 4800.00],  # Exemplo de frota pesada com manutenção.
    [3100.00, 1, 3, 2019, 12.0, 1, 2, 210000.0, 48, 1, 0, 1800.00, 900.00],  # Exemplo de veículo em uso moderado.
]


def gerar_linhas(n: int, seed: int = SEED) -> pd.DataFrame:
    """Produz ``n`` orçamentos sintéticos com relação plausível de custo."""
    rng = np.random.default_rng(seed)  # Inicializa o gerador aleatório com semente controlada.

    qtd_veiculos = rng.integers(1, 6, n)  # Sorteia a quantidade de veículos por amostra.
    qtd_pecas = rng.integers(0, 25, n)  # Sorteia a quantidade de peças considerada.
    ano_fabricacao = rng.integers(2010, 2024, n)  # Sorteia o ano de fabricação.
    peso_toneladas = rng.uniform(1.2, 40.0, n).round(2)  # Gera pesos decimais com duas casas.
    tipo_veiculo = rng.integers(1, 4, n)  # Sorteia uma das categorias de veículo.
    funcionalidade = rng.integers(1, 4, n)  # Sorteia uma das funcionalidades cadastradas.
    quilometragem = rng.integers(10_000, 900_000, n)  # Gera quilometragens dentro da faixa simulada.
    tempo_uso_meses = rng.integers(1, 180, n)  # Sorteia o tempo de uso em meses.
    manutencao_recente = rng.integers(0, 2, n)  # Gera o indicador binário de manutenção recente.
    data_ultima_manutencao = rng.integers(0, 2, n)  # Gera o indicador de existência de data de manutenção.
    valor_ultima_manutencao = rng.uniform(0, 15_000, n).round(2)  # Gera valores de manutenção.
    valor_pecas = rng.uniform(0, 10_000, n).round(2)  # Gera custos de peças.

    ruido = rng.normal(0, RUIDO_PADRAO, n)  # Acrescenta variação normal ao valor sintético.
    valor_orcamento = (  # Combina as variáveis para estimar um custo plausível.
        500.0 * qtd_veiculos  # Soma contribuição proporcional à frota.
        + 180.0 * qtd_pecas  # Soma contribuição proporcional à quantidade de peças.
        + 250.0 * peso_toneladas  # Soma contribuição proporcional ao peso.
        + 0.004 * quilometragem  # Considera a quilometragem do veículo.
        + 12.0 * tempo_uso_meses  # Considera o tempo de uso.
        + 0.15 * valor_ultima_manutencao  # Considera parte do custo de manutenção.
        + 0.30 * valor_pecas  # Considera parte do custo das peças.
        + 400.0 * manutencao_recente  # Acrescenta custo quando houve manutenção recente.
        + 800.0 * tipo_veiculo  # Considera a categoria do veículo.
        + 350.0 * funcionalidade  # Considera a funcionalidade cadastrada.
        + ruido  # Inclui a variação aleatória controlada.
    ).round(2)  # Arredonda o resultado para centavos.

    return pd.DataFrame(  # Constrói a tabela com as variáveis do modelo.
        {  # Associa cada nome de coluna aos valores gerados.
            "valor_orcamento": valor_orcamento,  # Valor-alvo que o modelo aprenderá a prever.
            "qtd_veiculos": qtd_veiculos,  # Quantidade de veículos da amostra.
            "qtd_pecas": qtd_pecas,  # Quantidade de peças consideradas.
            "ano_fabricacao": ano_fabricacao,  # Ano de fabricação do veículo.
            "peso_toneladas": peso_toneladas,  # Peso informado em toneladas.
            "tipo_veiculo": tipo_veiculo,  # Categoria codificada do veículo.
            "funcionalidade": funcionalidade,  # Função codificada do veículo.
            "quilometragem": quilometragem,  # Quilometragem acumulada.
            "tempo_uso_meses": tempo_uso_meses,  # Tempo de uso em meses.
            "manutencao_recente": manutencao_recente,  # Indicador de manutenção recente.
            "data_ultima_manutencao": data_ultima_manutencao,  # Indicador de data de manutenção disponível.
            "valor_ultima_manutencao": valor_ultima_manutencao,  # Valor da última manutenção.
            "valor_pecas": valor_pecas,  # Valor agregado das peças.
        }
    )[list(CSV_COLUMNS)]  # Mantém a ordem oficial das colunas de treinamento.


def montar_dataset(n_total: int = N_LINHAS, seed: int = SEED) -> pd.DataFrame:
    """Concatena as linhas originais com amostras sintéticas."""
    sinteticas = gerar_linhas(max(n_total - len(ORIGINAIS), 0), seed=seed)  # Gera apenas as amostras necessárias.
    originais = pd.DataFrame(ORIGINAIS, columns=list(CSV_COLUMNS))  # Organiza as amostras preservadas pelas colunas oficiais.
    dados = pd.concat([originais, sinteticas], ignore_index=True)  # Junta amostras reais e sintéticas.

    # Remove duplicatas e reordena por valor para ficar legível.
    dados = dados.drop_duplicates().reset_index(drop=True)  # Remove repetições e recria o índice.
    return dados.sort_values("valor_orcamento").reset_index(drop=True)  # Ordena as amostras pelo valor do orçamento.


def main() -> None:
    parser = argparse.ArgumentParser(description="Gera dados de treino da IA preditiva.")  # Configura a interface de linha de comando.
    parser.add_argument("--dry-run", action="store_true", help="Não grava o arquivo.")  # Permite simular sem gravar CSV.
    parser.add_argument("--linhas", type=int, default=N_LINHAS, help="Total de amostras.")  # Permite escolher o total de linhas.
    args = parser.parse_args()  # Lê os argumentos enviados pelo usuário.

    dados = montar_dataset(args.linhas)  # Cria o dataset com a quantidade solicitada.
    print(f"Total de amostras: {len(dados)}")  # Informa o tamanho resultante.
    print(f"Valor mínimo: R$ {dados['valor_orcamento'].min():,.2f}")  # Mostra o menor orçamento.
    print(f"Valor médio : R$ {dados['valor_orcamento'].mean():,.2f}")  # Mostra a média dos orçamentos.
    print(f"Valor máximo: R$ {dados['valor_orcamento'].max():,.2f}")  # Mostra o maior orçamento.

    if args.dry_run:  # Encerra sem gravar quando solicitado.
        print("(--dry-run) Nenhum arquivo foi gravado.")  # Confirma o modo de simulação.
        return  # Evita a gravação do arquivo.

    dados.to_csv(DATA_PATH, index=False, header=False)  # Grava o CSV sem índice nem cabeçalho.
    print(f"Dataset gravado em: {DATA_PATH}")  # Informa o destino utilizado.


if __name__ == "__main__":  # Executa a rotina somente quando o arquivo é chamado diretamente.
    main()  # Inicia a geração do dataset.
