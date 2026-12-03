# OmniFrota

<div align="center">

Sistema web de gestão de frotas desenvolvido com **Django**, com controle de peças, estoque, equipamentos, fornecedores, pedidos, chamados e previsão inteligente de orçamentos.

[![Django](https://img.shields.io/badge/Django-5.2.17-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![MySQL](https://img.shields.io/badge/MySQL-4479A1?logo=mysql&logoColor=white)](https://www.mysql.com/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-1.9-F7931E?logo=scikit-learn&logoColor=white)](https://scikit-learn.org/)

</div>

## Sobre o projeto

O **OmniFrota** centraliza a operação de uma frota em uma única aplicação. Usuários podem acompanhar equipamentos e veículos, administrar peças e estoques, registrar pedidos e chamados de manutenção e gerar orçamentos estimados por um modelo de IA.

O projeto foi desenvolvido como parte de um Trabalho de Conclusão de Curso (TCC) e utiliza um modelo de **Ridge Regression** com pré-processamento, codificação de variáveis categóricas e variáveis derivadas.

## Funcionalidades

- Autenticação e controle de usuários
- Perfis por cargo: administrador e usuário
- Cadastro e gerenciamento de peças e imagens
- Controle de estoque com entradas e saídas
- Cadastro de fornecedores e fabricantes
- Gerenciamento de veículos e equipamentos
- Acompanhamento de pedidos
- Abertura e acompanhamento de chamados de manutenção
- Relatórios de movimentações e atendimento
- Previsão de orçamentos com aprendizado de máquina
- Histórico de previsões e exportação em PDF
- Painel de resultados dos testes automatizados
- Proteção de rotas e áreas administrativas por permissões

## IA preditiva

O motor preditivo utiliza dados históricos de orçamentos para estimar custos. As entradas incluem:

- Quantidade de veículos e peças
- Ano de fabricação e peso
- Tipo e funcionalidade do veículo
- Quilometragem e tempo de uso
- Informações de manutenção
- Valor das peças

O treinamento cria atributos derivados, como peças por veículo, quilometragem por mês e custo médio por peça. O modelo calcula o MAE, o R² e a taxa de desvio esperada antes de salvar o artefato em `modelo_orcamento.joblib`.

## Tecnologias

| Tecnologia | Finalidade |
|---|---|
| Django 5.2 | Framework web e ORM |
| MySQL | Banco de dados principal |
| Pandas e NumPy | Manipulação e geração de dados |
| scikit-learn | Pipeline de IA preditiva |
| Joblib | Persistência do modelo treinado |
| ReportLab | Geração de orçamentos em PDF |
| HTML, CSS e JavaScript | Interface web |

## Estrutura do projeto

```text
Omnifrota/
├── core/
│   ├── migrations/
│   ├── static/
│   ├── templates/
│   ├── models.py
│   ├── views.py
│   ├── forms.py
│   ├── pdf.py
│   └── tests.py
├── omnifrota/
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── orcamentos/
│   └── ia_preditiva.py
├── media/
├── dados_orcamentos.csv
├── modelo_orcamento.joblib
├── manage.py
└── requirements.txt
```

## Pré-requisitos

- Python 3.13 ou versão compatível
- MySQL 8 ou superior
- Git
- Virtual environment recomendado

> O projeto foi desenvolvido e validado com Python 3.13. As versões das dependências estão fixadas em `requirements.txt`.

## Instalação local

### 1. Clone o repositório

```bash
git clone https://github.com/Chico7696/Omnifrota.git
cd Omnifrota
```

### 2. Crie e ative o ambiente virtual

No Windows:

```powershell
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1
```

No Linux/macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Instale as dependências

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 4. Configure o banco MySQL

Crie o banco de dados:

```sql
CREATE DATABASE omnifrota_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

As credenciais padrão estão em `omnifrota/settings.py`:

```text
Banco: omnifrota_db
Usuário: tecmysql
Senha: devmysql
Host: localhost
Porta: 3306
```

Para uso real, recomenda-se substituir essas credenciais por variáveis de ambiente e manter o segredo fora do repositório.

### 5. Execute as migrações

```bash
python manage.py migrate
```

### 6. Gere o dataset e treine o modelo

```bash
python gerar_dados_orcamentos.py
python orcamentos\ia_preditiva.py
```

Também é possível comparar algoritmos:

```bash
python comparar_modelos.py
```

### 7. Crie um superusuário

```bash
python manage.py createsuperuser
```

### 8. Inicie o servidor

```bash
python manage.py runserver
```

Acesse: `http://127.0.0.1:8000/`

## Testes

Execute os testes automatizados com o runner personalizado do projeto:

```bash
python manage.py test
```

O runner gera um relatório detalhado em `.test-results/`, que pode ser consultado pela área protegida de resultados do sistema.

## Scripts úteis

| Comando | Descrição |
|---|---|
| `python gerar_dados_orcamentos.py` | Gera o dataset sintético de orçamentos |
| `python gerar_dados_orcamentos.py --dry-run` | Simula a geração sem gravar o CSV |
| `python orcamentos\ia_preditiva.py` | Treina e salva o modelo preditivo |
| `python comparar_modelos.py` | Compara algoritmos de regressão |
| `python manage.py makemigrations` | Cria novas migrações do banco |
| `python manage.py migrate` | Aplica as migrações |
| `python manage.py collectstatic` | Coleta arquivos estáticos para produção |

## Variáveis comuns para implantação

Em ambientes de produção, configure no mínimo:

```text
DJANGO_SECRET_KEY=<chave-secreta-longa>
DJANGO_DEBUG=0
DJANGO_ALLOWED_HOSTS=<domínio-da-aplicação>
DJANGO_CSRF_TRUSTED_ORIGINS=https://<domínio-da-aplicação>

DB_HOST=<host-do-banco>
DB_NAME=<nome-do-banco>
DB_USER=<usuário>
DB_PASSWORD=<senha>
DB_PORT=3306
DB_SSL=1
```

O servidor de produção pode usar Gunicorn com WhiteNoise para aplicação Django e arquivos estáticos.

## Segurança

Antes de publicar o projeto:

- Troque a `SECRET_KEY`
- Desative o modo debug
- Substitua credenciais de banco fixas por variáveis de ambiente
- Configure HTTPS e hosts permitidos
- Revise permissões de usuários e grupos
- Não exponha arquivos de banco, ambientes virtuais ou credenciais

## Status do projeto

Projeto funcional em ambiente local, com módulos de gestão operacional e previsão de orçamentos integrados.

## Licença

Nenhuma licença foi definida neste repositório. Adicione um arquivo `LICENSE` antes de liberar o projeto para reutilização pública.
