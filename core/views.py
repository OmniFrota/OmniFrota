from datetime import date, timedelta  # Fornece datas e intervalos usados nos registros e previsões.
from decimal import Decimal  # Mantém precisão em valores monetários.
import json  # Lê o relatório de testes salvo em JSON.

from django.shortcuts import render, redirect, get_object_or_404  # Renderiza páginas, redireciona e consulta objetos com 404.
from django.http import HttpResponse  # Cria respostas HTTP para arquivos.
from django.core.exceptions import PermissionDenied, ValidationError  # Representa erros de acesso e validação.
from django.db import transaction  # Agrupa alterações do banco em transações.
from django.db.models import Exists, F, OuterRef, Q  # Monta consultas condicionais e expressões ORM.
from django.contrib import messages  # Exibe mensagens temporárias ao usuário.
from django.contrib.auth import authenticate, login, logout  # Valida credenciais e gerencia sessões.
from django.contrib.auth.decorators import login_required, permission_required  # Protege views por autenticação e permissão.
from django.contrib.auth.models import Group, User  # Consulta usuários e grupos do Django.
from django.utils import timezone  # Usa datas e horas com suporte a fuso horário.
from django.views.decorators.http import require_POST  # Restringe endpoints a requisições POST.

from .access_control import (
    ROLE_ADMIN,
    ROLE_BUDGET,
    ROLE_STOCK,
    cargo_obrigatorio,
    garantir_grupos_de_cargos,
    usuario_tem_cargo,
)

from .models import (  # Importa os modelos consultados e alterados pelas views.
    pecas, veiculos, fornecedores, fabricantes, pedidos,
    funcionarios, equipamentos, orcamento_ia, estoque, ordem_servico
)
from .forms import (  # Importa os formulários usados para validar as requisições.
    pecasForm, veiculosForm, fornecedoresForm, fabricantesForm, pedidosForm,
    funcionariosForm, ordem_servicoForm, equipamentosForm, orcamento_iaForm,
    AtribuirCargoForm, ChamadoForm, OrcamentoIAForm, EntradaEstoqueForm,
    SaidaEstoqueForm,
)


def acesso_negado(request, exception=None):  # Renderiza a página padronizada para acesso proibido.
    return render(  # Devolve o template com status HTTP 403.
        request,  # Encaminha a requisição para o contexto.
        'core/acesso_negado.html',  # Seleciona o template de erro.
        {  # Fornece os dados exibidos na tela.
            'error_code': 403,  # Informa o código do erro.
            'error_title': 'Acesso negado',  # Define o título da página.
            'error_message': 'Você não tem permissão para acessar esta página.',  # Explica a restrição.
        },
        status=403,  # Mantém o status de acesso proibido.
    )


@login_required
def home(request):  # Direciona a página inicial conforme os cargos do usuário.
    if usuario_tem_cargo(request.user, ROLE_BUDGET) and not usuario_tem_cargo(request.user, ROLE_STOCK):  # Verifica acesso exclusivo a orçamento.
        return redirect('orcamento_form')  # Encaminha para a área de orçamento.
    if usuario_tem_cargo(request.user, ROLE_STOCK):  # Verifica acesso à área de estoque.
        return redirect('lista_pecas')  # Encaminha para a lista de peças.
    raise PermissionDenied  # Nega acesso quando nenhum cargo operacional é válido.


def login_usuario(request):  # Autentica o usuário e apresenta o formulário de login.
    if request.method == 'POST':  # Processa as credenciais enviadas pelo formulário.
        username = request.POST.get('username')  # Lê o nome de usuário informado.
        password = request.POST.get('password')  # Lê a senha informada.

        usuario = authenticate(request, username=username, password=password)  # Confere as credenciais no backend configurado.
        if usuario is not None:  # Continua quando a autenticação foi bem-sucedida.
            login(request, usuario)  # Inicia a sessão do usuário.
            return redirect('home')  # Encaminha para a página inicial.
        else:  # Trata credenciais inválidas.
            messages.error(request, 'Usuário ou senha inválidos.')  # Adiciona mensagem de erro à sessão.
            return redirect('login')  # Retorna ao formulário de login.
    return render(request, 'core/login.html')  # Exibe o formulário em requisições GET.


def logout_usuario(request):  # Encerra a sessão atual.
    logout(request)  # Remove os dados de autenticação da sessão.
    return redirect('login')  # Encaminha para o formulário de login.


def registrar_usuario(request):  # Cria uma conta e associa o cargo inicial de estoque.
    if request.method == 'POST':  # Processa os dados enviados pelo formulário.
        username = request.POST.get('username')  # Lê o nome de usuário informado.
        password = request.POST.get('password')  # Lê a senha informada.
        email = request.POST.get('email')  # Lê o e-mail informado.

        if User.objects.filter(username=username).exists():  # Impede o cadastro de nome já utilizado.
            messages.error(request, 'Nome de usuário já existe.')  # Informa que a conta já existe.
            return redirect('registrar')  # Retorna ao formulário de registro.

        usuario = User.objects.create_user(username=username, password=password, email=email)  # Cria a conta com senha protegida pelo Django.
        usuario.save()  # Persiste a conta criada.

        funcionarios.objects.get_or_create(nome=username, setor='Sistema')  # Garante o registro correspondente de funcionário.
        garantir_grupos_de_cargos()  # Sincroniza os grupos e suas permissões.
        grupo_estoque = Group.objects.get(name=ROLE_STOCK)  # Obtém o grupo padrão de novos usuários.
        usuario.groups.add(grupo_estoque)  # Associa a conta ao grupo de estoque.

        messages.success(request, 'Usuário registrado como funcionário de estoque.')  # Confirma a criação da conta.
        return redirect('login')  # Encaminha para o login após o registro.

    return render(request, 'core/registrar.html')  # Exibe o formulário em requisições GET.


@cargo_obrigatorio(ROLE_ADMIN)
def gerenciar_cargos(request):  # Permite a administradores atribuir cargos a contas.
    if request.method == 'POST':  # Valida uma alteração de cargo enviada.
        form = AtribuirCargoForm(request.POST)  # Vincula os dados recebidos ao formulário.
        if form.is_valid():  # Continua apenas com dados validados.
            usuario = form.cleaned_data['usuario']  # Obtém a conta selecionada.
            cargo = form.cleaned_data['cargo']  # Obtém o cargo solicitado.
            eh_administrador = usuario.groups.filter(name=ROLE_ADMIN).exists()  # Verifica se a conta já é administradora.
            outro_administrador = (  # Confere se outro administrador pode manter o acesso.
                User.objects.filter(is_superuser=True).exists()  # Superusuários também preservam administração.
                or User.objects.filter(is_active=True, groups__name=ROLE_ADMIN)  # Busca administradores ativos.
                .exclude(pk=usuario.pk)  # Exclui a própria conta da busca.
                .exists()  # Verifica se existe outro administrador.
            )
            if eh_administrador and cargo != ROLE_ADMIN and not outro_administrador:  # Protege o último administrador.
                form.add_error(  # Exibe o erro junto ao campo de cargo.
                    'cargo',  # Campo que receberá a mensagem.
                    'Não é possível remover o cargo do último administrador.',  # Explica a restrição.
                )
            else:  # Persiste a alteração quando ela é permitida.
                garantir_grupos_de_cargos()  # Garante que os grupos estejam configurados.
                grupo = Group.objects.get(name=cargo)  # Obtém o grupo correspondente ao cargo.
                with transaction.atomic():  # Mantém as alterações relacionadas na mesma transação.
                    usuario.groups.set([grupo])  # Substitui os grupos atuais pelo cargo escolhido.
                    usuario.user_permissions.clear()  # Remove permissões individuais antigas.
                    usuario.is_staff = cargo == ROLE_ADMIN  # Atualiza o acesso ao admin do Django.
                    usuario.save(update_fields=['is_staff'])  # Persiste somente o indicador administrativo.
                messages.success(request, f'Cargo de {usuario.username} atualizado.')  # Confirma a alteração.
                return redirect('gerenciar_cargos')  # Recarrega a tela após salvar.
    else:  # Prepara um formulário vazio para requisições GET.
        form = AtribuirCargoForm()  # Cria o formulário sem dados enviados.

    usuarios = User.objects.filter(is_superuser=False).order_by('username')  # Lista contas comuns em ordem alfabética.
    usuarios_com_cargo = [  # Monta pares de usuário e cargo para a tela.
        {
            'usuario': usuario,
            'cargo': (
                usuario.groups.filter(name__in=(ROLE_STOCK, ROLE_BUDGET, ROLE_ADMIN))
                .values_list('name', flat=True)
                .first()
                or 'Sem cargo'
            ),
        }
        for usuario in usuarios
    ]
    return render(request, 'core/gerenciar_cargos.html', {  # Renderiza o formulário e a lista de usuários.
        'form': form,
        'usuarios_com_cargo': usuarios_com_cargo,
    })


@cargo_obrigatorio(ROLE_ADMIN)
def resultados_testes(request):
    from django.conf import settings  # Obtém a pasta-base configurada para localizar o relatório.

    caminho_relatorio = settings.BASE_DIR / '.test-results' / 'latest.json'  # Define o caminho do último relatório.
    try:  # Tenta carregar os resultados salvos pelo runner.
        resultado = json.loads(caminho_relatorio.read_text(encoding='utf-8'))  # Lê e interpreta o JSON do relatório.
    except FileNotFoundError:  # Trata a ausência de uma execução anterior.
        resultado = None  # Indica que não há relatório disponível.
    except json.JSONDecodeError:  # Trata um arquivo de relatório inválido.
        resultado = None  # Evita exibir dados que não puderam ser interpretados.

    if resultado:  # Completa descrições ausentes nos casos do relatório.
        for caso in resultado.get('casos', []):  # Percorre os casos salvos.
            if not caso.get('explicacao'):  # Gera descrição somente quando não existe uma.
                nome_teste = caso.get('nome', '').split(' (', 1)[0]  # Remove o sufixo de subteste.
                nome_teste = nome_teste.removeprefix('test_').replace('_', ' ')  # Converte o nome técnico em texto.
                caso['explicacao'] = f'Verifica {nome_teste}.'  # Define a explicação padrão.

    return render(request, 'core/resultados_testes.html', {'resultado': resultado})  # Renderiza o relatório disponível.


@cargo_obrigatorio(ROLE_STOCK)
@permission_required('core.add_pecas', login_url='/login/', raise_exception=True)
def adicionar_peca(request):
    if request.method == 'POST':  # Processa os dados e arquivos enviados.
        form = pecasForm(request.POST, request.FILES)  # Vincula campos e imagem ao formulário.
        if form.is_valid():  # Salva apenas dados aprovados pela validação.
            form.save()  # Cria a peça no banco de dados.
            messages.success(request, 'Peça adicionada com sucesso!')  # Confirma o cadastro.
            return redirect('lista_pecas')  # Encaminha para a listagem atualizada.
    else:  # Prepara um formulário vazio para a tela de cadastro.
        form = pecasForm()  # Cria o formulário sem dados enviados.
    return render(request, 'core/peca.html', {'form': form, 'modo': 'adicionar'})  # Exibe o formulário de inclusão.


@cargo_obrigatorio(ROLE_STOCK)
@permission_required('core.view_pecas', login_url='/login/', raise_exception=True)
def lista_pecas(request):
    busca = request.GET.get('q', '').strip()  # Normaliza o termo de busca recebido.
    categoria = request.GET.get('categoria', '').strip()  # Lê o filtro de categoria.
    ordenar = request.GET.get('ordenar', 'nome')  # Lê o critério de ordenação solicitado.

    ordenacoes = {  # Traduz opções públicas em campos ORM de ordenação.
        'nome': 'nome',
        'nome_desc': '-nome',
        'preco': 'preco',
        'preco_desc': '-preco',
        'quantidade': 'quantidade',
        'quantidade_desc': '-quantidade',
        'categoria': 'categoria',
        'categoria_desc': '-categoria',
    }

    pecas_queryset = pecas.objects.select_related('fornecedor', 'id_fabricante')  # Carrega relações usadas pela listagem.
    if busca:  # Aplica filtros de texto quando há termo informado.
        pecas_queryset = pecas_queryset.filter(  # Procura o termo nos principais campos de descrição.
            Q(nome__icontains=busca)
            | Q(categoria__icontains=busca)
            | Q(descricao__icontains=busca)
        )
    if categoria:  # Aplica filtro de categoria quando selecionada.
        pecas_queryset = pecas_queryset.filter(categoria=categoria)  # Mantém apenas peças da categoria escolhida.

    pecas_lista = pecas_queryset.order_by(ordenacoes.get(ordenar, 'nome'))  # Ordena pelo campo permitido ou pelo nome padrão.
    categorias = (  # Monta as categorias disponíveis para o filtro.
        pecas.objects.exclude(categoria='')
        .values_list('categoria', flat=True)
        .distinct()
        .order_by('categoria')
    )
    contexto = {  # Reúne os dados exibidos no template da listagem.
        'pecas_lista': pecas_lista,
        'categorias': categorias,
        'busca': busca,
        'categoria_selecionada': categoria,
        'ordenar': ordenar if ordenar in ordenacoes else 'nome',
    }
    return render(request, 'core/lista_pecas.html', contexto)  # Renderiza a listagem e seus filtros.


@cargo_obrigatorio(ROLE_STOCK)
@permission_required('core.change_pecas', login_url='/login/', raise_exception=True)
def editar_peca(request, id):
    peca = get_object_or_404(pecas, id_peca=id)  # Busca a peça ou responde com 404.
    if request.method == 'POST':  # Processa alterações enviadas.
        form = pecasForm(request.POST, request.FILES, instance=peca)  # Vincula os dados à peça existente.
        if form.is_valid():  # Salva apenas alterações válidas.
            form.save()  # Atualiza o registro da peça.
            messages.success(request, 'Peça atualizada com sucesso!')  # Confirma a atualização.
            return redirect('lista_pecas')  # Encaminha para a listagem.
    else:  # Prepara os dados existentes para edição.
        form = pecasForm(instance=peca)  # Cria o formulário preenchido com a peça.
    return render(request, 'core/peca.html', {'form': form, 'modo': 'editar', 'peca': peca})  # Renderiza a tela de edição.


@cargo_obrigatorio(ROLE_STOCK)
@permission_required('core.delete_pecas', login_url='/login/', raise_exception=True)
def excluir_peca(request, id):
    peca = get_object_or_404(pecas, id_peca=id)  # Localiza a peça ou responde com 404.
    peca.delete()  # Remove o registro e aplica a limpeza de imagem do modelo.
    messages.success(request, 'Peça excluída com sucesso!')  # Confirma a exclusão.
    return redirect('lista_pecas')  # Retorna à listagem de peças.


@cargo_obrigatorio(ROLE_STOCK)
@permission_required('core.view_ordem_servico', login_url='/login/', raise_exception=True)
def chamados(request):
    if request.method == 'POST':  # Processa a criação de um chamado.
        form = ChamadoForm(request.POST)  # Vincula os dados enviados.
        if form.is_valid():  # Continua quando todos os campos são válidos.
            try:  # Trata regras de negócio verificadas durante o salvamento.
                form.save()  # Cria o chamado e atualiza o equipamento associado.
            except ValidationError as error:  # Converte erro de domínio em erro de formulário.
                form.add_error(None, error.messages)  # Exibe a mensagem como erro geral.
            else:  # Confirma somente quando o salvamento foi concluído.
                messages.success(request, 'Chamado enviado com sucesso!')  # Informa o resultado ao usuário.
                return redirect('chamados')  # Evita reenvio do formulário após sucesso.
    else:  # Prepara o formulário para novas requisições GET.
        form = ChamadoForm()  # Cria um formulário vazio.
    return render(request, 'core/chamados.html', {'form': form})  # Exibe o formulário e eventuais erros.

@cargo_obrigatorio(ROLE_STOCK)
@permission_required('core.view_equipamentos', login_url='/login/', raise_exception=True)
def equipamentos_view(request):
    chamados_ativos = ordem_servico.objects.filter(  # Consulta chamados ativos para cada equipamento.
        equipamentos_id=OuterRef('pk'),  # Relaciona o chamado ao equipamento avaliado.
        status__in=['aberta', 'em andamento'],  # Considera somente chamados não concluídos.
    )
    equipamentos_lista = (  # Prepara equipamentos com a peça e o indicador de chamado.
        equipamentos.objects.select_related('id_peca')  # Evita consultas repetidas para as peças.
        .annotate(chamado_ativo=Exists(chamados_ativos))  # Marca equipamentos com chamado em andamento.
        .order_by('id_equipamento')  # Mantém uma ordem estável na listagem.
    )
    status_choices = dict(equipamentos._meta.get_field('status').choices)  # Obtém rótulos legíveis dos estados.
    for equipamento in equipamentos_lista:  # Ajusta os estados apresentados em cada linha.
        equipamento.status_edicao = (  # Corrige status disponível desatualizado quando há chamado ativo.
            'em uso'  # Estado efetivo enquanto o chamado estiver ativo.
            if equipamento.status == 'disponivel' and equipamento.chamado_ativo  # Detecta a divergência.
            else equipamento.status  # Mantém o status salvo nos demais casos.
        )
        equipamento.status_exibicao = status_choices[equipamento.status_edicao]  # Converte o valor interno em rótulo.
    return render(request, 'core/equipamentos.html', {'equipamentos_lista': equipamentos_lista})  # Renderiza a listagem.


@cargo_obrigatorio(ROLE_ADMIN)
@permission_required('core.change_equipamentos', login_url='/login/', raise_exception=True)
@require_POST
def alterar_status_equipamento(request, id):
    status = request.POST.get('status')  # Lê o novo estado enviado.
    status_choices = dict(equipamentos._meta.get_field('status').choices)  # Obtém os valores permitidos.
    if status not in status_choices:  # Rejeita estados fora das opções do modelo.
        messages.error(request, 'Selecione um status válido para o equipamento.')  # Informa o valor inválido.
        return redirect('equipamentos')  # Retorna à listagem sem alterar dados.

    with transaction.atomic():  # Serializa a validação e a alteração do estado.
        equipamento = get_object_or_404(  # Busca e bloqueia o equipamento durante a transação.
            equipamentos.objects.select_for_update(), id_equipamento=id  # Restringe a consulta ao identificador recebido.
        )
        chamado_ativo = ordem_servico.objects.filter(  # Verifica se o equipamento tem chamado em andamento.
            equipamentos_id=equipamento.id_equipamento,  # Limita a busca ao equipamento atual.
            status__in=['aberta', 'em andamento'],  # Considera chamados não concluídos.
        ).exists()  # Retorna se há ao menos um chamado ativo.
        if status == 'disponivel' and chamado_ativo:  # Impede liberar equipamento ainda utilizado.
            messages.error(  # Comunica por que a alteração foi recusada.
                request,  # Vincula a mensagem à requisição atual.
                'Não é possível liberar um equipamento vinculado a um chamado ativo.',  # Explica a regra aplicada.
            )
        else:  # Atualiza o equipamento quando a regra permite.
            equipamento.status = status  # Define o novo estado.
            equipamento.save(update_fields=['status'])  # Persiste somente o campo alterado.
            messages.success(request, 'Status do equipamento atualizado com sucesso.')  # Confirma a atualização.
    return redirect('equipamentos')  # Retorna à lista de equipamentos.

@cargo_obrigatorio(ROLE_STOCK)
@permission_required('core.view_fornecedores', login_url='/login/', raise_exception=True)
def fornecedores_view(request):
    fornecedores_lista = fornecedores.objects.all().order_by('nome')  # Consulta fornecedores em ordem alfabética.
    return render(request, 'core/fornecedores.html', {'fornecedores_lista': fornecedores_lista})  # Renderiza a lista.

@cargo_obrigatorio(ROLE_STOCK)
@permission_required('core.view_pedidos', login_url='/login/', raise_exception=True)
def pedidos_view(request):
    if request.method == 'POST':  # Processa um novo pedido enviado.
        form = pedidosForm(request.POST)  # Vincula os dados ao formulário de pedido.
        if form.is_valid():  # Salva apenas pedidos com campos válidos.
            pedido = form.save(commit=False)  # Prepara o pedido sem gravá-lo ainda.
            pedido.id_funcionario = funcionarios.objects.filter(  # Localiza o funcionário associado à conta.
                nome=request.user.username  # Usa o nome de usuário autenticado.
            ).first()  # Permite ausência de um registro correspondente.
            pedido.save()  # Persiste o pedido preenchido.
            messages.success(request, 'Pedido realizado com sucesso!')  # Confirma o registro do pedido.
            return redirect('pedidos')  # Recarrega a tela após o envio.
    else:  # Prepara o formulário para uma nova consulta.
        form = pedidosForm()  # Cria um formulário vazio.

    data_envio = timezone.now() - timedelta(days=3)  # Calcula o limite para envio automático.
    pedidos.objects.filter(  # Localiza pedidos pendentes mais antigos que o limite.
        status='pendente', data_criacao__lte=data_envio  # Restringe por status e data de criação.
    ).update(status='enviado')  # Atualiza esses pedidos para enviados.
    pedidos_lista = (  # Prepara pedidos com as relações usadas no template.
        pedidos.objects.select_related('id_peca', 'id_fornecedor')  # Carrega peça e fornecedor em uma consulta.
        .all()  # Inclui os pedidos existentes.
        .order_by('id_pedido')  # Ordena pelo identificador.
    )
    return render(request, 'core/pedidos.html', {  # Renderiza a lista e o formulário de pedidos.
        'pedidos_lista': pedidos_lista,
        'form': form,
    })


@cargo_obrigatorio(ROLE_STOCK)
@permission_required('core.change_pedidos', login_url='/login/', raise_exception=True)
@require_POST
def marcar_pedido_entregue(request, id_pedido):
    pedido = get_object_or_404(pedidos, id_pedido=id_pedido)  # Localiza o pedido ou responde com 404.
    if pedido.status == 'enviado':  # Permite concluir somente pedidos já enviados.
        pedido.status = 'entregue'  # Atualiza o estado do pedido.
        pedido.save(update_fields=['status'])  # Persiste somente o status.
        messages.success(request, 'Pedido marcado como entregue.')  # Confirma a conclusão.
    else:  # Mantém pedidos em outras etapas sem alteração.
        messages.warning(request, 'Somente pedidos enviados podem ser marcados como entregues.')  # Explica a restrição.
    return redirect('pedidos')  # Retorna à página de pedidos.


@cargo_obrigatorio(ROLE_STOCK)
@permission_required('core.view_pedidos', login_url='/login/', raise_exception=True)
def relatorios(request):
    movimentacoes = list(  # Carrega as vinte movimentações mais recentes.
        estoque.objects.select_related('id_peca').all().order_by('-id_estoque')[:20]  # Inclui a peça e limita a consulta.
    )
    movimentacoes.reverse()  # Exibe as movimentações em ordem cronológica crescente.
    for movimento in movimentacoes:  # Calcula o saldo restante de cada movimentação.
        movimento.quantidade_disponivel = max(  # Impede que o saldo calculado fique negativo.
            movimento.quantidade - movimento.quantidade_saida, 0  # Subtrai unidades já retiradas.
        )
    orcamentos = []  # Inicializa a lista vazia para cargos sem acesso administrativo.
    if usuario_tem_cargo(request.user, ROLE_ADMIN):  # Inclui orçamentos somente para administradores.
        orcamentos = list(  # Carrega os vinte orçamentos mais recentes.
            orcamento_ia.objects.select_related('id_veiculo')  # Carrega o veículo relacionado.
            .all()  # Inclui os orçamentos existentes.
            .order_by('-id_orcamento')[:20]  # Limita aos mais recentes.
        )
        orcamentos.reverse()  # Exibe os orçamentos em ordem crescente.
    chamados_lista = list(  # Carrega os chamados recentes com suas relações.
        ordem_servico.objects.select_related('id_peca', 'equipamentos')  # Evita consultas repetidas no template.
        .all()  # Inclui os chamados existentes.
        .order_by('-id_servico')[:20]  # Limita aos vinte mais recentes.
    )
    chamados_lista.reverse()  # Exibe os chamados em ordem crescente.
    return render(request, 'core/relatorios.html', {  # Renderiza as três listas de relatório.
        'movimentacoes': movimentacoes,
        'orcamentos': orcamentos,
        'chamados_lista': chamados_lista,
        'form_entrada': EntradaEstoqueForm(),
    })


@cargo_obrigatorio(ROLE_STOCK)
@permission_required('core.add_estoque', login_url='/login/', raise_exception=True)
@require_POST
def registrar_entrada_estoque(request):
    form = EntradaEstoqueForm(request.POST)  # Vincula os dados de entrada ao formulário.
    if not form.is_valid():  # Interrompe a operação quando os dados são inválidos.
        mensagens = [erro for erros in form.errors.values() for erro in erros]  # Achata as mensagens de validação.
        messages.error(request, mensagens[0] if mensagens else 'Dados de entrada inválidos.')  # Exibe o primeiro erro disponível.
        return redirect('relatorios')  # Retorna aos relatórios sem alterar o estoque.

    with transaction.atomic():  # Mantém saldo e movimentação sincronizados.
        peca = pecas.objects.select_for_update().get(  # Bloqueia a peça durante a atualização do saldo.
            pk=form.cleaned_data['peca'].pk  # Usa a peça validada no formulário.
        )
        quantidade = form.cleaned_data['quantidade']  # Obtém as unidades recebidas.
        peca.quantidade += quantidade  # Acrescenta as unidades ao saldo atual.
        peca.save(update_fields=['quantidade'])  # Persiste somente a quantidade atualizada.
        estoque.objects.create(  # Cria a movimentação de entrada correspondente.
            quantidade=quantidade,  # Registra as unidades recebidas.
            id_peca=peca,  # Associa a movimentação à peça bloqueada.
            id_fornecedor=form.cleaned_data['fornecedor'],  # Associa o fornecedor informado.
        )
    messages.success(request, 'Entrada registrada e saldo atualizado.')  # Confirma a entrada ao usuário.
    return redirect('relatorios')  # Retorna à página de relatórios.


@cargo_obrigatorio(ROLE_ADMIN)
@permission_required('core.change_ordem_servico', login_url='/login/', raise_exception=True)
@require_POST
def alterar_status_chamado(request, id):
    chamado = get_object_or_404(ordem_servico, id_servico=id)  # Localiza o chamado ou responde com 404.
    status = request.POST.get('status')  # Lê o novo estado solicitado.
    status_choices = dict(ordem_servico._meta.get_field('status').choices)  # Obtém os estados aceitos pelo modelo.
    if status not in status_choices:  # Rejeita valores não reconhecidos.
        messages.error(request, 'Selecione um status válido para o chamado.')  # Informa o valor inválido.
        return redirect('relatorios')  # Retorna sem atualizar o chamado.

    deve_registrar_saida = status == 'concluido' and chamado.status != 'concluido'  # Detecta a primeira conclusão do chamado.
    registrar_saida = False  # Indica se uma unidade foi baixada do estoque.
    try:  # Trata validações de domínio levantadas ao atualizar o chamado.
        with transaction.atomic():  # Agrupa o status do chamado e a baixa de estoque.
            chamado.status = status  # Define o estado solicitado.
            chamado.save()  # Persiste o chamado e sincroniza o equipamento.
            if deve_registrar_saida:  # Baixa uma peça somente na primeira conclusão.
                peca = pecas.objects.select_for_update().get(  # Bloqueia a peça para ajustar o saldo.
                    pk=chamado.id_peca_id  # Usa a peça associada ao chamado.
                )
                movimento = (  # Busca uma movimentação ainda disponível para baixa.
                    estoque.objects.select_for_update()  # Bloqueia a movimentação selecionada.
                    .filter(id_peca_id=chamado.id_peca_id)  # Limita a busca à peça do chamado.
                    .filter(quantidade_saida__lt=F('quantidade'))  # Mantém movimentos com unidades restantes.
                    .order_by('-id_estoque')  # Prioriza a movimentação mais recente.
                    .first()  # Obtém uma movimentação ou None.
                )
                if movimento and peca.quantidade > 0:  # Baixa somente com movimento e saldo disponíveis.
                    movimento.quantidade_saida += 1  # Registra uma unidade como retirada.
                    movimento.data_saida = timezone.localdate()  # Registra a data da saída.
                    movimento.save(update_fields=['quantidade_saida', 'data_saida'])  # Persiste os campos de saída.
                    peca.quantidade -= 1  # Atualiza o saldo geral da peça.
                    peca.save(update_fields=['quantidade'])  # Persiste o novo saldo.
                    registrar_saida = True  # Marca a baixa como concluída.
    except ValidationError as error:  # Trata falhas de validação do modelo.
        messages.error(request, error.messages[0])  # Exibe a primeira mensagem da validação.
    else:  # Confirma o resultado quando a transação não falha.
        messages.success(request, 'Status do chamado atualizado com sucesso.')  # Informa que o status foi salvo.
        if deve_registrar_saida and not registrar_saida:  # Avisa quando a conclusão não pôde baixar estoque.
            messages.warning(  # Exibe um alerta sem desfazer a conclusão.
                request,  # Vincula o alerta à requisição.
                'Chamado concluído, mas não há entrada de estoque sem data de saída para essa peça.',  # Explica a ausência de movimento disponível.
            )
    return redirect('relatorios')  # Retorna à página de relatórios.


@cargo_obrigatorio(ROLE_STOCK)
@permission_required('core.change_estoque', login_url='/login/', raise_exception=True)
@require_POST
def registrar_saida_estoque(request, id):
    form = SaidaEstoqueForm(request.POST)  # Vincula a quantidade enviada ao formulário.
    if not form.is_valid():  # Impede saídas com quantidade inválida.
        messages.error(request, 'Informe uma quantidade de saída válida.')  # Explica o erro de entrada.
        return redirect('relatorios')  # Retorna sem atualizar o estoque.

    quantidade = form.cleaned_data['quantidade']  # Obtém as unidades validadas para retirada.
    with transaction.atomic():  # Mantém a movimentação e o saldo sincronizados.
        movimento = get_object_or_404(estoque.objects.only('id_peca_id'), id_estoque=id)  # Busca a peça vinculada ao movimento.
        peca = pecas.objects.select_for_update().get(pk=movimento.id_peca_id)  # Bloqueia a peça durante a baixa.
        movimento = get_object_or_404(  # Rebusca e bloqueia o movimento selecionado.
            estoque.objects.select_for_update(), id_estoque=id  # Restringe a consulta pelo identificador.
        )
        disponivel_no_movimento = movimento.quantidade - movimento.quantidade_saida  # Calcula as unidades restantes neste movimento.
        if quantidade > disponivel_no_movimento:  # Impede a retirada além do movimento.
            messages.error(request, 'A saída não pode exceder a quantidade deste movimento.')  # Informa o limite do movimento.
        elif quantidade > peca.quantidade:  # Impede a retirada além do saldo geral.
            messages.error(request, 'A saída não pode exceder o saldo atual da peça.')  # Informa o limite do saldo.
        else:  # Aplica a baixa quando ambos os saldos permitem.
            movimento.quantidade_saida += quantidade  # Atualiza as unidades retiradas do movimento.
            movimento.data_saida = timezone.localdate()  # Registra a data da saída.
            movimento.save(update_fields=['quantidade_saida', 'data_saida'])  # Persiste os dados da movimentação.
            peca.quantidade -= quantidade  # Reduz o saldo geral da peça.
            peca.save(update_fields=['quantidade'])  # Persiste o novo saldo.
            messages.success(request, 'Saída registrada e saldo atualizado.')  # Confirma a operação.
    return redirect('relatorios')  # Retorna à página de relatórios.


MESES_PREVISAO = 6  # Número de períodos exibidos na previsão mensal.
ABREVIACOES_MESES = (  # Rótulos curtos dos meses em português.
    'Jan', 'Fev', 'Mar', 'Abr', 'Mai', 'Jun',
    'Jul', 'Ago', 'Set', 'Out', 'Nov', 'Dez',
)


def _rotulos_meses(quantidade, referencia=None):
    """Retorna os rótulos abreviados dos próximos ``quantidade`` meses."""
    referencia = referencia or date.today()  # Usa a data atual quando não há referência explícita.
    return [  # Gera a sequência de rótulos mensais.
        ABREVIACOES_MESES[(referencia.month - 1 + deslocamento) % 12]
        for deslocamento in range(quantidade)  # Avança pelo número de meses solicitado.
    ]


def _campo_predicao(dados):
    """Monta o dicionário de entrada esperado pela IA preditiva."""
    return {  # Converte os dados do formulário para os nomes esperados pela IA.
        'qtd_veiculos': dados['qtd_veiculos'],
        'qtd_pecas': dados['qtd_pecas'],
        'ano_fabricacao': dados['ano_veiculo'],
        'peso_toneladas': float(dados['peso_toneladas'] or 0),
        'tipo_veiculo': int(dados['tipo_veiculo']),
        'funcionalidade': int(dados['funcionalidade']),
        'quilometragem': dados['quilometragem'],
        'tempo_uso_meses': dados['tempo_uso'],
        'manutencao_recente': int(dados['manutencao_recente']),
        # No CSV de treino este campo é um indicador (0/1); mantemos a mesma
        # escala para não introduzir valores fora da distribuição aprendida.
        'data_ultima_manutencao': (
            1 if dados.get('data_ultima_manutencao') else 0
        ),
        'valor_ultima_manutencao': float(dados['valor_ultima_manutencao'] or 0),
        'valor_pecas': float(dados['valor_pecas'] or 0),
    }


def _prever_orcamento(caso):
    """Usa o modelo de IA treinado para estimar o orçamento.

    Se o modelo ainda não existir, ele é treinado a partir do CSV antes da
    previsão, garantindo que a primeira requisição já funcione.
    """
    from orcamentos import ia_preditiva  # Importa o módulo de treinamento e previsão.

    if not ia_preditiva.MODEL_PATH.exists():  # Verifica se o modelo já foi treinado.
        ia_preditiva.treinar()  # Treina o modelo antes da primeira previsão.

    valor_previsto = Decimal(str(ia_preditiva.prever(caso))).quantize(Decimal('0.01'))  # Calcula e arredonda o valor estimado.
    if valor_previsto < 0:  # Evita orçamento com valor negativo.
        # O modelo pode extrapolar para valores negativos em casos extremos;
        # apenas evitamos orçamentos negativos, sem impor um piso artificial.
        valor_previsto = Decimal('0.00')  # Limita previsões negativas a zero.

    # Desvio estimado a partir do erro real medido no treino do modelo.
    taxa_desvio = Decimal(str(ia_preditiva.carregar_taxa_desvio())).quantize(  # Carrega e arredonda a taxa de desvio.
        Decimal('0.0001')
    )

    # Projeção mensal decrescente usada no gráfico do orçamento.
    previsao = []  # Inicializa a lista de valores mensais.
    valor_mes = valor_previsto  # Define o valor inicial da projeção.
    for _ in range(MESES_PREVISAO):  # Calcula os períodos definidos para o gráfico.
        previsao.append(float(valor_mes.quantize(Decimal('0.01'))))  # Armazena o valor arredondado do mês.
        valor_mes = valor_mes * Decimal('0.80')  # Reduz a projeção para o mês seguinte.

    valor_total = sum(Decimal(str(v)) for v in previsao)  # Soma os valores projetados com precisão decimal.
    return previsao, valor_total.quantize(Decimal('0.01')), taxa_desvio  # Retorna projeção, total e desvio.



@cargo_obrigatorio(ROLE_BUDGET)
@permission_required('core.view_orcamento_ia', login_url='/login/', raise_exception=True)
def orcamento_form_view(request):
    if request.method == 'POST':  # Processa uma solicitação de nova previsão.
        form = OrcamentoIAForm(request.POST)  # Vincula os dados enviados ao formulário.
        if form.is_valid():  # Prossegue apenas com os campos validados.
            dados = form.cleaned_data  # Obtém os valores normalizados pelo formulário.
            # A quantidade e o valor das peças vêm do estoque real: derivamos
            # dos itens selecionados em vez de aceitar valores digitados.
            dados['qtd_pecas'] = form.quantidade_total_pecas  # Usa a quantidade calculada a partir da peça escolhida.
            dados['valor_pecas'] = form.valor_total_pecas  # Usa o custo calculado a partir do estoque.
            fabricante_padrao = fabricantes.objects.first()  # Obtém um fabricante para associar ao veículo criado.

            if fabricante_padrao is None:  # Verifica se existe fabricante para a relação obrigatória.
                veiculo = None  # Marca que não foi possível criar o veículo.
            else:  # Cria um veículo com os dados enviados para a previsão.
                veiculo = veiculos.objects.create(  # Persiste os atributos do veículo.
                    modelo=dados['modelo'],  # Salva o modelo informado.
                    peso=dados['peso_toneladas'] or 0,  # Usa zero quando o peso não foi informado.
                    tipo=dados['tipo_veiculo'],  # Salva a categoria selecionada.
                    funcionalidade=dados['funcionalidade'],  # Salva a função escolhida.
                    id_fabricante=fabricante_padrao,  # Associa o fabricante disponível.
                    data_fabricacao=date(dados['ano_veiculo'], 1, 1),  # Representa o ano informado como primeiro dia do ano.
                    tempo_uso=dados['tempo_uso'],  # Salva o tempo de uso em meses.
                    quilometragem=dados['quilometragem'],  # Salva a quilometragem informada.
                    manutencao=(dados['manutencao_recente'] == '1'),  # Converte a opção do formulário para booleano.
                )

            if veiculo is not None:  # Gera o orçamento quando o veículo foi criado.
                caso = _campo_predicao(dados)  # Prepara os campos esperados pelo modelo de IA.
                previsao, valor_total, taxa_desvio = _prever_orcamento(caso)  # Calcula valores e taxa de desvio.
                orcamento = orcamento_ia.objects.create(  # Salva o resultado da previsão.
                    id_veiculo=veiculo,  # Vincula o veículo recém-criado.
                    valor=valor_total,  # Armazena o total previsto.
                    data_predicao=date.today() + timedelta(days=90),  # Define a data prevista para três meses depois.
                    taxa_desvio=taxa_desvio,  # Registra a taxa de desvio calculada.
                    previsao_mensal=previsao,  # Armazena os valores mensais.
                    status='pendente',  # Inicia o orçamento aguardando avaliação.
                )
                messages.success(request, 'Orçamento calculado com sucesso!')  # Confirma a geração do orçamento.
                return redirect('orcamento_grafico', id_orcamento=orcamento.id_orcamento)  # Abre o gráfico do orçamento criado.
            else:  # Trata a ausência de fabricante necessário para criar o veículo.
                messages.error(  # Informa o requisito ausente.
                    request,  # Vincula a mensagem à requisição atual.
                    'Cadastre ao menos um Fabricante antes de gerar um orçamento.'  # Explica como prosseguir.
                )
    else:  # Prepara o formulário para a tela inicial.
        form = OrcamentoIAForm()  # Cria um formulário vazio.
    return render(request, 'core/orcamento_form.html', {'form': form})  # Renderiza o formulário e eventuais erros.


@cargo_obrigatorio(ROLE_BUDGET)
@permission_required('core.view_orcamento_ia', login_url='/login/', raise_exception=True)
def orcamento_grafico_view(request, id_orcamento=None):
    if id_orcamento:  # Carrega o orçamento indicado na URL.
        orcamento = get_object_or_404(orcamento_ia, id_orcamento=id_orcamento)  # Responde com 404 se não existir.
    else:  # Seleciona o orçamento mais recente quando nenhum ID foi informado.
        orcamento = orcamento_ia.objects.order_by('-data_orcamento').first()  # Obtém o primeiro por data decrescente.

    meses = _rotulos_meses(MESES_PREVISAO)  # Prepara os rótulos dos períodos do gráfico.
    previsao = orcamento.previsao_mensal if orcamento else []  # Usa a projeção disponível ou uma lista vazia.
    return render(request, 'core/orcamento_grafico.html', {  # Renderiza o gráfico e os dados associados.
        'orcamento': orcamento,
        'meses': meses,
        'previsao': previsao,
    })


@cargo_obrigatorio(ROLE_BUDGET)
@permission_required('core.view_orcamento_ia', login_url='/login/', raise_exception=True)
def orcamentos_historico_view(request):
    """Exibe todos os orçamentos anteriores em gráfico e permite baixar PDFs."""
    orcamentos = list(  # Carrega os orçamentos em ordem cronológica.
        orcamento_ia.objects.select_related('id_veiculo').order_by('data_orcamento', 'id_orcamento')
    )
    meses = _rotulos_meses(MESES_PREVISAO)  # Prepara os rótulos da projeção mensal.

    # Rótulos curtos por orçamento (data + veículo) para o eixo do gráfico.
    rotulos = []  # Inicializa os rótulos do eixo do gráfico.
    for orcamento in orcamentos:  # Cria um rótulo para cada orçamento.
        veiculo = orcamento.id_veiculo  # Obtém o veículo relacionado.
        nome_veiculo = f"{veiculo.tipo} {veiculo.modelo}" if veiculo else 'N/D'  # Usa N/D sem veículo associado.
        rotulos.append(  # Adiciona identificador, data e veículo ao gráfico.
            f"#{orcamento.id_orcamento} - {orcamento.data_orcamento:%d/%m/%Y} ({nome_veiculo})"
        )

    return render(request, 'core/orcamentos_historico.html', {  # Renderiza o histórico e as séries do gráfico.
        'orcamentos': orcamentos,
        'rotulos': rotulos,
        'valores': [float(orcamento.valor) for orcamento in orcamentos],
        'meses': meses,
    })


@cargo_obrigatorio(ROLE_BUDGET)
@permission_required('core.view_orcamento_ia', login_url='/login/', raise_exception=True)
def orcamento_pdf_view(request, id_orcamento):
    """Gera e devolve o PDF com os dados de um orçamento específico."""
    from .pdf import gerar_pdf_orcamento  # Importa o gerador de PDF sob demanda.

    orcamento = get_object_or_404(orcamento_ia, id_orcamento=id_orcamento)  # Busca o orçamento ou responde com 404.
    meses = _rotulos_meses(MESES_PREVISAO)  # Prepara os nomes dos meses para o documento.
    conteudo = gerar_pdf_orcamento(orcamento, meses)  # Gera o conteúdo binário do PDF.

    resposta = HttpResponse(conteudo, content_type='application/pdf')  # Cria uma resposta com o tipo MIME de PDF.
    resposta['Content-Disposition'] = (  # Configura o navegador para baixar o documento.
        f'attachment; filename="orcamento_{orcamento.id_orcamento}.pdf"'  # Define o nome do arquivo.
    )
    return resposta  # Entrega o PDF ao cliente HTTP.
    """Exibe todos os orçamentos anteriores em gráfico e permite baixar PDFs."""
    orcamentos = list(
        orcamento_ia.objects.select_related('id_veiculo').order_by('data_orcamento', 'id_orcamento')
    )
    meses = _rotulos_meses(MESES_PREVISAO)

    # Rótulos curtos por orçamento (data + veículo) para o eixo do gráfico.
    rotulos = []
    for orcamento in orcamentos:
        veiculo = orcamento.id_veiculo
        nome_veiculo = f"{veiculo.tipo} {veiculo.modelo}" if veiculo else 'N/D'
        rotulos.append(
            f"#{orcamento.id_orcamento} - {orcamento.data_orcamento:%d/%m/%Y} ({nome_veiculo})"
        )

    return render(request, 'core/orcamentos_historico.html', {
        'orcamentos': orcamentos,
        'rotulos': rotulos,
        'valores': [float(orcamento.valor) for orcamento in orcamentos],
        'meses': meses,
    })


@cargo_obrigatorio(ROLE_BUDGET)
@permission_required('core.view_orcamento_ia', login_url='/login/', raise_exception=True)
def orcamento_pdf_view(request, id_orcamento):
    """Gera e devolve o PDF com os dados de um orçamento específico."""
    from .pdf import gerar_pdf_orcamento

    orcamento = get_object_or_404(orcamento_ia, id_orcamento=id_orcamento)
    meses = _rotulos_meses(MESES_PREVISAO)
    conteudo = gerar_pdf_orcamento(orcamento, meses)

    resposta = HttpResponse(conteudo, content_type='application/pdf')
    resposta['Content-Disposition'] = (
        f'attachment; filename="orcamento_{orcamento.id_orcamento}.pdf"'
    )
    return resposta
