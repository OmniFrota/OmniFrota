from django import forms  # Disponibiliza os campos e widgets de formulário do Django.
from django.forms import ModelForm  # Base para formulários vinculados a modelos.
from django.contrib.auth.models import User  # Modelo de usuário usado na seleção de contas.
from .access_control import ROLE_ADMIN, ROLE_BUDGET, ROLE_STOCK  # Cargos permitidos na aplicação.
from .models import (  # Modelos associados aos formulários desta aplicação.
    pecas, veiculos, fornecedores, fabricantes, pedidos,
    funcionarios, ordem_servico, equipamentos, orcamento_ia,
)


class AtribuirCargoForm(forms.Form):
    usuario = forms.ModelChoiceField(  # Campo para selecionar a conta que terá o cargo alterado.
        label='Funcionário',  # Rótulo apresentado no formulário.
        queryset=User.objects.none(),  # Inicia sem opções até filtrar as contas elegíveis.
    )
    cargo = forms.ChoiceField(  # Campo para escolher o novo cargo.
        label='Cargo',  # Rótulo apresentado no formulário.
        choices=[  # Opções de cargos reconhecidos pelo aplicativo.
            (ROLE_STOCK, 'Funcionário de estoque'),  # Cargo de estoque.
            (ROLE_BUDGET, 'Funcionário de orçamento'),  # Cargo de orçamento.
            (ROLE_ADMIN, 'Administrador'),  # Cargo administrativo.
        ],
    )

    def __init__(self, *args, **kwargs):  # Prepara os campos após inicializar o formulário base.
        super().__init__(*args, **kwargs)  # Mantém a configuração padrão do Django.
        self.fields['usuario'].queryset = User.objects.filter(  # Limita a seleção a contas comuns.
            is_superuser=False  # Exclui superusuários da atribuição por esta tela.
        ).order_by('username')  # Ordena as contas pelo nome de usuário.

# Tipos de veículo e funcionalidades esperados pela IA preditiva.
# Os rótulos viram as categorias que o modelo aprendeu no treino.
TIPOS_VEICULO = [('1', '1 - Leve'), ('2', '2 - Médio'), ('3', '3 - Pesado')]  # Tipos codificados como no conjunto de treino.
FUNCIONALIDADES = [('1', '1 - Transporte'), ('2', '2 - Serviço'), ('3', '3 - Carga')]  # Funcionalidades codificadas como no conjunto de treino.


class pecasForm(ModelForm):
    class Meta:
        model = pecas  # Modelo persistido por este formulário.
        fields = [  # Campos editáveis da peça.
            'imagem', 'nome', 'categoria', 'descricao',
            'fornecedor', 'quantidade', 'peso', 'validade', 'preco',
            'id_veiculo', 'id_fabricante',
        ]
        widgets = {  # Personaliza os controles apresentados ao usuário.
            'imagem': forms.ClearableFileInput(attrs={'accept': 'image/*'}),  # Aceita arquivos de imagem.
            'validade': forms.DateInput(attrs={'type': 'date'}),  # Usa seletor de data do navegador.
            'descricao': forms.Textarea(attrs={'rows': 3}),  # Exibe área de texto com três linhas.
        }
        help_texts = {  # Textos auxiliares dos campos.
            'imagem': 'Imagens iguais são reutilizadas automaticamente.',  # Informa a deduplicação de imagens.
        }
        labels = {  # Rótulos exibidos no formulário.
            'imagem': 'Imagem',
            'fornecedor': 'Fornecedor',
            'quantidade': 'Quantidade',
            'peso': 'Peso',
            'validade': 'Validade',
            'preco': 'Preço',
            'descricao': 'Descrição / Aplicação',
            'id_veiculo': 'Veículo compatível',
            'id_fabricante': 'Fabricante',
        }


class fornecedoresForm(ModelForm):
    class Meta:
        model = fornecedores  # Modelo de fornecedor vinculado ao formulário.
        fields = '__all__'  # Inclui os campos editáveis do modelo.


class veiculosForm(ModelForm):
    class Meta:
        model = veiculos  # Modelo de veículo vinculado ao formulário.
        fields = '__all__'  # Inclui os campos editáveis do modelo.
        widgets = {  # Define controles de data para os campos correspondentes.
            'data_fabricacao': forms.DateInput(attrs={'type': 'date'}),  # Seleciona a data de fabricação.
            'data_manutencao': forms.DateInput(attrs={'type': 'date'}),  # Seleciona a data da manutenção.
        }


class fabricantesForm(ModelForm):
    class Meta:
        model = fabricantes  # Modelo de fabricante vinculado ao formulário.
        fields = '__all__'  # Inclui os campos editáveis do modelo.


class pedidosForm(ModelForm):
    quantidade = forms.IntegerField(  # Quantidade de unidades solicitadas.
        label='Quantidade',  # Rótulo do campo numérico.
        min_value=1,  # Não permite pedidos sem unidades.
        help_text='Informe quantas unidades deseja pedir.',  # Orienta o preenchimento.
    )

    def __init__(self, *args, **kwargs):  # Inicializa o formulário e prepara a lista de peças.
        super().__init__(*args, **kwargs)  # Mantém a inicialização padrão do Django.
        self.fields['id_peca'].queryset = pecas.objects.order_by('nome')  # Ordena as peças disponíveis pelo nome.

    class Meta:
        model = pedidos  # Modelo de pedido vinculado ao formulário.
        fields = ['id_peca', 'quantidade', 'data_entrega']  # Campos solicitados para criar um pedido.
        labels = {  # Rótulos exibidos ao usuário.
            'id_peca': 'Peça',
            'data_entrega': 'Data prevista de entrega',
        }
        widgets = {  # Personaliza o controle de data de entrega.
            'data_entrega': forms.DateInput(attrs={'type': 'date'}),  # Usa o seletor de data do navegador.
        }

    def save(self, commit=True):  # Completa os dados do pedido com informações da peça selecionada.
        pedido = super().save(commit=False)  # Cria a instância sem gravá-la ainda.
        pedido.preco = pedido.id_peca.preco  # Copia o preço atual da peça.
        pedido.valor_total = pedido.preco * pedido.quantidade  # Calcula o valor total solicitado.
        pedido.id_fornecedor = pedido.id_peca.fornecedor  # Associa o fornecedor da peça.
        pedido.id_fabricante = pedido.id_peca.id_fabricante  # Associa o fabricante da peça.
        if commit:  # Persiste imediatamente quando solicitado pelo chamador.
            pedido.save()  # Grava o pedido completo no banco de dados.
        return pedido  # Retorna a instância para permitir ajustes adicionais.


class funcionariosForm(ModelForm):
    class Meta:
        model = funcionarios  # Modelo de funcionário vinculado ao formulário.
        fields = '__all__'  # Inclui os campos editáveis do modelo.


class ordem_servicoForm(ModelForm):
    class Meta:
        model = ordem_servico  # Modelo de chamado vinculado ao formulário.
        fields = '__all__'  # Inclui os campos editáveis do modelo.


class equipamentosForm(ModelForm):
    class Meta:
        model = equipamentos  # Modelo de equipamento vinculado ao formulário.
        fields = '__all__'  # Inclui os campos editáveis do modelo.


class EntradaEstoqueForm(forms.Form):
    peca = forms.ModelChoiceField(  # Seleciona a peça que receberá a entrada.
        label='Peça', queryset=pecas.objects.order_by('nome')  # Lista as peças em ordem alfabética.
    )
    quantidade = forms.IntegerField(label='Quantidade', min_value=1)  # Exige ao menos uma unidade na entrada.
    fornecedor = forms.ModelChoiceField(  # Seleciona o fornecedor responsável pela entrada.
        label='Fornecedor', queryset=fornecedores.objects.order_by('nome')  # Lista os fornecedores pelo nome.
    )


class SaidaEstoqueForm(forms.Form):
    quantidade = forms.IntegerField(label='Quantidade retirada', min_value=1)  # Exige quantidade positiva na saída.


class orcamento_iaForm(ModelForm):
    class Meta:
        model = orcamento_ia  # Modelo de orçamento preditivo vinculado ao formulário.
        fields = '__all__'  # Inclui os campos editáveis do modelo.


class ChamadoForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):  # Restringe a lista aos equipamentos disponíveis.
        super().__init__(*args, **kwargs)  # Mantém a inicialização padrão do formulário.
        chamados_ativos = ordem_servico.objects.filter(  # Localiza equipamentos com chamados em andamento.
            equipamentos_id__isnull=False,  # Ignora chamados sem equipamento associado.
            status__in=['aberta', 'em andamento'],  # Considera apenas chamados ainda ativos.
        ).values('equipamentos_id')  # Obtém os identificadores para excluir da lista.
        self.fields['equipamentos'].queryset = (  # Monta as opções de equipamento elegíveis.
            equipamentos.objects.filter(status='disponivel')  # Considera equipamentos marcados como disponíveis.
            .exclude(id_equipamento__in=chamados_ativos)  # Remove equipamentos já ocupados por chamados ativos.
            .order_by('nome')  # Ordena as opções pelo nome.
        )
        self.fields['equipamentos'].required = True  # Exige a seleção de um equipamento.
        self.fields['local'].required = True  # Exige o destino da peça.

    class Meta:
        model = ordem_servico  # Modelo de chamado vinculado ao formulário.
        fields = ['solicitante', 'email', 'telefone', 'id_peca', 'equipamentos', 'local']  # Campos coletados para abrir o chamado.
        labels = {  # Rótulos legíveis apresentados no formulário.
            'solicitante': 'Solicitante',
            'id_peca': 'Peça',
            'email': 'E-mail',
            'telefone': 'Telefone',
            'equipamentos': 'Equipamento necessário',
            'local': 'Destino da peça',
        }
        widgets = {  # Exemplos de preenchimento para campos textuais.
            'local': forms.TextInput(attrs={'placeholder': 'Ex.: Oficina central'}),  # Sugere um formato para o destino.
            'telefone': forms.TextInput(attrs={'placeholder': '(12) 34567-8910'}),  # Sugere a máscara visual do telefone.
        }

    def clean_local(self):  # Normaliza o local informado antes da validação final.
        return self.cleaned_data['local'].strip()  # Remove espaços extras nas extremidades.


class OrcamentoIAForm(forms.Form):
    """Coleta os campos que o modelo de IA preditiva usa para a previsão.

    Os nomes dos campos espelham as variáveis de entrada de
    ``orcamentos.ia_preditiva`` para que a previsão seja direta.

    A peça é escolhida num menu suspenso a partir do estoque real do sistema e
    a quantidade usada é informada ao lado. A quantidade total e o valor total
    das peças (``qtd_pecas`` / ``valor_pecas``) são derivados dessa escolha, e
    não digitados manualmente.
    """

    veiculo = forms.CharField(label='Veículo', max_length=30)  # Descrição do tipo de veículo informado.
    modelo = forms.CharField(label='Modelo', max_length=30)  # Modelo do veículo usado na previsão.
    ano_veiculo = forms.IntegerField(label='Ano do Veículo', min_value=1980, max_value=2100)  # Ano de fabricação dentro do intervalo aceito.
    tempo_uso = forms.IntegerField(label='Tempo de Uso (meses)', min_value=0)  # Tempo de uso em meses.
    quilometragem = forms.IntegerField(label='Quilometragem', min_value=0, initial=0)  # Quilometragem atual não negativa.
    peso_toneladas = forms.DecimalField(  # Peso do veículo usado como dado numérico da previsão.
        label='Peso (toneladas)', min_value=0, max_digits=8, decimal_places=2, initial=0
    )
    qtd_veiculos = forms.IntegerField(label='Quantidade de Veículos', min_value=1, initial=1)  # Exige ao menos um veículo.
    peca = forms.ModelChoiceField(  # Permite selecionar uma peça do estoque.
        label='Peça',  # Rótulo do campo de seleção.
        queryset=pecas.objects.all().order_by('nome'),  # Lista as peças em ordem alfabética.
        required=False,  # Permite gerar previsão sem peça selecionada.
        empty_label='Selecione uma peça...',  # Texto da opção vazia.
        help_text='Selecione a peça do estoque que será usada no orçamento.',  # Orienta sobre a seleção.
    )
    quantidade_utilizada = forms.IntegerField(  # Informa quantas unidades da peça serão usadas.
        label='Quantidade utilizada',  # Rótulo do campo.
        min_value=1,  # Não permite quantidade zero ou negativa.
        initial=1,  # Sugere uma unidade inicialmente.
        required=False,  # Só é relevante quando uma peça é escolhida.
        help_text='Quantas unidades dessa peça serão usadas.',  # Explica o campo ao usuário.
    )
    tipo_veiculo = forms.ChoiceField(label='Tipo de Veículo', choices=TIPOS_VEICULO)  # Seleciona uma categoria conhecida pelo modelo.
    funcionalidade = forms.ChoiceField(label='Funcionalidade', choices=FUNCIONALIDADES)  # Seleciona a função do veículo.
    manutencao_recente = forms.ChoiceField(  # Informa se houve manutenção recente.
        label='Fez Manutenção Recente',  # Rótulo da pergunta.
        choices=[('1', 'Sim'), ('0', 'Não')],  # Codifica a resposta como indicador binário.
        widget=forms.RadioSelect,  # Exibe as opções como botões de rádio.
        initial='1',  # Seleciona Sim inicialmente.
    )
    data_ultima_manutencao = forms.DateField(  # Data opcional da manutenção mais recente.
        label='Data da Última Manutenção',  # Rótulo do campo de data.
        required=False,  # Permite deixar a data em branco.
        widget=forms.DateInput(attrs={'type': 'date'}),  # Usa seletor de data do navegador.
    )
    valor_ultima_manutencao = forms.DecimalField(  # Valor monetário da manutenção mais recente.
        label='Valor da Última Manutenção (R$)',  # Indica a moeda e o conteúdo esperado.
        min_value=0, max_digits=10, decimal_places=2, initial=0,  # Aceita valores não negativos com duas casas decimais.
    )

    def clean(self):  # Valida a quantidade de peça escolhida contra o saldo disponível.
        dados = super().clean()  # Executa as validações padrão dos campos.
        peca = dados.get('peca')  # Obtém a peça selecionada, se houver.
        quantidade = dados.get('quantidade_utilizada')  # Obtém a quantidade informada.
        if peca and quantidade and quantidade > peca.quantidade:  # Detecta solicitações acima do estoque.
            self.add_error(  # Associa a mensagem de validação ao campo correspondente.
                'quantidade_utilizada',  # Campo que contém a quantidade inválida.
                f'Quantidade indisponível em estoque ({peca.quantidade} un. disponíveis).',  # Informa o saldo atual.
            )
        return dados  # Retorna os dados limpos do formulário.

    @property
    def quantidade_total_pecas(self):  # Calcula a quantidade total de peças selecionadas.
        """Quantidade usada da peça selecionada."""
        peca = self.cleaned_data.get('peca')  # Recupera a peça validada.
        if not peca:  # Trata a ausência de peça selecionada.
            return 0  # Nenhuma unidade será contabilizada.
        return self.cleaned_data.get('quantidade_utilizada') or 0  # Retorna a quantidade validada ou zero.

    @property
    def valor_total_pecas(self):  # Calcula o custo das unidades de peça selecionadas.
        """Valor somado (preço x quantidade usada) da peça selecionada."""
        peca = self.cleaned_data.get('peca')  # Recupera a peça validada.
        if not peca:  # Trata a ausência de peça selecionada.
            return 0  # Nenhum custo de peça será somado.
        return peca.preco * self.quantidade_total_pecas  # Multiplica o preço unitário pela quantidade usada.
