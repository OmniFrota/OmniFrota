"""Geração de PDF com os dados de um orçamento da IA preditiva."""

from io import BytesIO  # Cria um fluxo de bytes em memória para o documento.

from reportlab.lib import colors  # Fornece cores usadas na formatação do PDF.
from reportlab.lib.pagesizes import A4  # Define o tamanho da página do documento.
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet  # Cria estilos a partir dos padrões do ReportLab.
from reportlab.lib.units import cm  # Converte medidas em centímetros para pontos.
from reportlab.platypus import (
    Paragraph,  # Adiciona texto formatado ao documento.
    SimpleDocTemplate,  # Monta o PDF a partir dos elementos.
    Spacer,  # Insere espaçamento vertical.
    Table,  # Organiza dados em tabela.
    TableStyle,  # Define a aparência das tabelas.
)

LARANJA = colors.HexColor('#ffa832')  # Cor de destaque usada no documento.
CINZA = colors.HexColor('#f2f2f2')  # Cor de fundo usada nas tabelas.


def _formatar_moeda(valor) -> str:
    try:
        return f"R$ {float(valor):,.2f}".replace(',', 'X').replace('.', ',').replace('X', '.')  # Formata o valor com separadores brasileiros.
    except (TypeError, ValueError):
        return str(valor)  # Mantém uma representação textual para valores não numéricos.


def _formatar_percentual(valor) -> str:
    try:
        return f"{float(valor) * 100:.2f}%".replace('.', ',')  # Converte a taxa para percentual com vírgula decimal.
    except (TypeError, ValueError):
        return str(valor)  # Mantém uma representação textual para valores não numéricos.


def gerar_pdf_orcamento(orcamento, meses) -> bytes:
    """Monta um PDF em memória com os dados do orçamento e a projeção mensal."""
    buffer = BytesIO()  # Armazena o conteúdo do PDF sem criar arquivo temporário.
    documento = SimpleDocTemplate(  # Configura a página e os metadados do documento.
        buffer,  # Define o fluxo de saída do PDF.
        pagesize=A4,  # Usa o formato A4.
        title=f"Orçamento #{orcamento.id_orcamento}",  # Define o título nos metadados.
        leftMargin=2 * cm,  # Reserva margem esquerda de dois centímetros.
        rightMargin=2 * cm,  # Reserva margem direita de dois centímetros.
        topMargin=2 * cm,  # Reserva margem superior de dois centímetros.
        bottomMargin=2 * cm,  # Reserva margem inferior de dois centímetros.
    )

    estilos = getSampleStyleSheet()  # Carrega os estilos padrão do ReportLab.
    titulo = ParagraphStyle(  # Define o estilo do título principal.
        'TituloOmni', parent=estilos['Title'], textColor=LARANJA, fontSize=20  # Aplica o nome, a cor e o tamanho do texto.
    )
    subtitulo = ParagraphStyle(  # Define o estilo dos subtítulos.
        'SubtituloOmni', parent=estilos['Heading2'], textColor=colors.black  # Reutiliza o padrão Heading2 em preto.
    )

    veiculo = orcamento.id_veiculo  # Obtém o veículo associado ao orçamento.
    descricao_veiculo = (  # Prepara a descrição apresentada no resumo.
        f"{veiculo.tipo} {veiculo.modelo}" if veiculo else 'Veículo não informado'  # Usa uma mensagem alternativa sem veículo.
    )

    elementos = [  # Reúne os componentes do documento na ordem de exibição.
        Paragraph('OmniFrota - Predição Orçamentária', titulo),  # Adiciona o título principal.
        Spacer(1, 0.5 * cm),  # Separa o título do identificador.
        Paragraph(f'Orçamento #{orcamento.id_orcamento}', subtitulo),  # Exibe o identificador do orçamento.
        Spacer(1, 0.3 * cm),  # Separa o cabeçalho do resumo.
    ]

    resumo = [  # Prepara os campos principais para a tabela do orçamento.
        ['Veículo', descricao_veiculo],  # Identifica o veículo da previsão.
        ['Data do orçamento', orcamento.data_orcamento.strftime('%d/%m/%Y')],  # Formata a data de criação.
        ['Data prevista', orcamento.data_predicao.strftime('%d/%m/%Y')],  # Formata a data da previsão.
        ['Valor total previsto', _formatar_moeda(orcamento.valor)],  # Formata o valor total em reais.
        ['Taxa de desvio', _formatar_percentual(orcamento.taxa_desvio)],  # Exibe a taxa como percentual.
        ['Status', orcamento.get_status_display()],  # Usa o rótulo legível do status.
    ]
    tabela_resumo = Table(resumo, colWidths=[6 * cm, 9 * cm])  # Define tabela e larguras das colunas.
    tabela_resumo.setStyle(TableStyle([  # Aplica a formatação visual da tabela de resumo.
        ('BACKGROUND', (0, 0), (0, -1), CINZA),  # Destaca a primeira coluna com fundo cinza.
        ('TEXTCOLOR', (0, 0), (0, -1), colors.black),  # Usa texto preto na primeira coluna.
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),  # Aplica negrito aos rótulos.
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),  # Desenha grades em todas as células.
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),  # Centraliza o conteúdo verticalmente.
        ('LEFTPADDING', (0, 0), (-1, -1), 8),  # Define o recuo interno à esquerda.
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),  # Define o recuo interno à direita.
        ('TOPPADDING', (0, 0), (-1, -1), 6),  # Define o recuo interno superior.
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),  # Define o recuo interno inferior.
    ]))
    elementos.append(tabela_resumo)  # Inclui a tabela de resumo no PDF.

    previsao = list(orcamento.previsao_mensal or [])  # Normaliza a previsão para uma lista.
    if previsao:  # Cria a tabela mensal somente quando há dados previstos.
        elementos.append(Spacer(1, 0.8 * cm))  # Separa o resumo da projeção.
        elementos.append(Paragraph('Projeção mensal de gastos', subtitulo))  # Adiciona o título da projeção.
        elementos.append(Spacer(1, 0.3 * cm))  # Reserva espaço antes da tabela mensal.

        cabecalho = ['Mês', 'Valor previsto']  # Define os nomes das colunas da projeção.
        linhas = [cabecalho]  # Inicia as linhas com o cabeçalho.
        for indice, valor in enumerate(previsao):  # Percorre cada valor mensal previsto.
            rotulo = meses[indice] if indice < len(meses) else f'Mês {indice + 1}'  # Usa o rótulo fornecido ou cria um substituto.
            linhas.append([rotulo, _formatar_moeda(valor)])  # Adiciona o mês e o valor formatado.

        tabela_previsao = Table(linhas, colWidths=[6 * cm, 9 * cm])  # Cria a tabela da projeção mensal.
        tabela_previsao.setStyle(TableStyle([  # Formata cabeçalho, linhas e alinhamentos.
            ('BACKGROUND', (0, 0), (-1, 0), LARANJA),  # Destaca a linha do cabeçalho.
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),  # Usa texto preto no cabeçalho.
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),  # Aplica negrito aos nomes das colunas.
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),  # Desenha grades em todas as células.
            ('ALIGN', (1, 1), (1, -1), 'RIGHT'),  # Alinha os valores monetários à direita.
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, CINZA]),  # Alterna cores de fundo nas linhas de dados.
            ('LEFTPADDING', (0, 0), (-1, -1), 8),  # Define o recuo interno à esquerda.
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),  # Define o recuo interno à direita.
            ('TOPPADDING', (0, 0), (-1, -1), 6),  # Define o recuo interno superior.
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),  # Define o recuo interno inferior.
        ]))
        elementos.append(tabela_previsao)  # Inclui a tabela mensal no documento.

    elementos.append(Spacer(1, 1 * cm))  # Separa o conteúdo do rodapé.
    elementos.append(Paragraph(  # Adiciona a observação final do documento.
        'Documento gerado automaticamente pelo sistema OmniFrota.',  # Texto do rodapé.
        estilos['Italic'],  # Aplica o estilo itálico padrão.
    ))

    documento.build(elementos)  # Renderiza os elementos no fluxo PDF.
    return buffer.getvalue()  # Retorna os bytes gerados para a resposta HTTP.
