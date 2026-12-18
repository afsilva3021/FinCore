# FinCore

FinCore é uma aplicação web financeira e contábil completa em português (pt-BR). A interface é feita em React com [Inertia.js](https://inertiajs.com/) e Bootstrap: o **Django** continua dono das rotas, da sessão, do CSRF e das regras, e entrega a cada página um componente React com seus dados (props), sem uma API separada para a interface. O backend é **Python + Django + PostgreSQL** (servido por Gunicorn e WhiteNoise). A API JSON versionada (`/api/v1`) atende integrações; não substitui a interface.

Este README serve como visão de produto e guia reproduzível para desenvolvedores e agentes de código. Leia também [AGENTS.md](AGENTS.md), que define invariantes e o fluxo obrigatório de implementação, e `docs/`, que contém contratos e decisões detalhados.

![Visão geral do FinCore com dados fictícios](docs/screenshots/02-dashboard.png)

## Destaques

- **Contabilidade de verdade:** partidas dobradas com débito = crédito validado na aplicação **e** no banco (`CHECK` constraints), lançamentos efetivados imutáveis e estorno por lançamento compensatório.
- **Dinheiro sem `float`:** `Decimal` + `NUMERIC(15,2)`, arredondamento explícito e parcelas que somam exatamente o total.
- **Idempotência:** movimentações, títulos e baixas aceitam reenvio com a mesma `operation_key` sem duplicar — inclusive em envios simultâneos.
- **Multiempresa e perfis:** isolamento por organização testado em todas as rotas com ID; perfis Proprietário, Financeiro e Somente leitura.
- **Segurança:** Argon2id, limite de tentativas de login, logout que revoga a sessão, CSRF, CSP sem scripts inline e banco acessível só por um usuário sem permissão de DDL.
- **Sugestão de categoria por aprendizado:** um classificador Naive Bayes aprende com os lançamentos da própria organização e sugere a categoria pela descrição, sem serviço externo.
- **Arquitetura verificada:** regras financeiras puras em `domain/` e testes que falham se a apresentação consultar o banco direto.

<details>
<summary><strong>Mais telas</strong></summary>

| | |
|---|---|
| ![Sugestão de categoria ao lançar](docs/screenshots/03-transacao-sugestao-categoria.png) | ![Contas a pagar com parcelas e baixa parcial](docs/screenshots/04-contas-a-pagar.png) |
| Sugestão de categoria aprendida com o histórico | Contas a pagar: parcelas, baixa parcial e vencidos |
| ![Plano de contas e diário](docs/screenshots/05-contabilidade.png) | ![Membros e perfis](docs/screenshots/06-membros-perfis.png) |
| Plano de contas e diário contábil | Membros e perfis de acesso |
| ![Tema escuro](docs/screenshots/07-dashboard-tema-escuro.png) | ![Celular, perfil somente leitura](docs/screenshots/08-celular-somente-leitura.png) |
| Tema escuro | Celular, perfil somente leitura |

As telas usam a organização fictícia criada por `fincore-seed-demo`.
</details>

### Como a interface funciona (Inertia + React)

1. Primeira visita: o Django responde HTML com `templates/app.html`, que carrega o bundle do Vite e traz o objeto da página (`component`, `props`, `url`, `version`) num `<script type="application/json">`.
2. Cliques em links e envios de formulário: o cliente Inertia faz a requisição com `X-Inertia: true` e o Django devolve só o JSON da próxima página; o React troca o componente sem recarregar.
3. Escritas continuam `POST` com sessão e CSRF. Sucesso → `303` para a listagem; erro de regra → mesma página com `props.errors.form` e status 400, mantendo o formulário preenchido.
4. Assets novos publicados (versão do manifesto diferente) → `409` com `X-Inertia-Location`, e o navegador recarrega a página inteira.

O protocolo foi implementado em `src/fincore/presentation/inertia.py`; a decisão está em [docs/decisions.md](docs/decisions.md).

## Estado atual

- Aplicação local padrão: `http://127.0.0.1:8080`.
- PostgreSQL de desenvolvimento: `127.0.0.1:5433`, banco `fincore`.
- PostgreSQL de teste: `127.0.0.1:5434`, banco `fincore_test`.
- Verificação: `GET /health` responde `{"status":"ok","database":"connected"}` quando o banco está acessível.
- Migrations gerenciadas pelo Django (`python manage.py migrate`). Depois de atualizar o repositório, rode `migrate` antes de subir a aplicação (veja [Migrations](#migrations-e-preservação-dos-dados)).
- Não há dados de demonstração na visão geral. Os dados exibidos vêm da organização autenticada.
- Pix, boletos, cartões, webhooks e Open Finance são somente simuladores locais. Não enviam pagamentos nem acessam provedores.
- A integração CNAB não possui parser ativo. Existe apenas um contrato para conectar adapters de banco, padrão e versão de layout explicitamente escolhidos.
- O modelo de títulos é separado das transações. O cadastro de título não altera o extrato ou saldos; sua baixa cria uma movimentação vinculada.

## Atualizações recentes

Registro resumido do que mudou; o detalhe validado fica em [docs/progress.md](docs/progress.md). Toda implementação ou melhoria deve acrescentar uma linha aqui.

| Data | Mudança |
|---|---|
| 2026-12-18 | **Migração completa para Django:** backend migrado de Robyn + Tortoise ORM + Jinja2 para **Django 6 + psycopg 3 + Gunicorn + WhiteNoise**, mantendo 100% do front-end em React 19 + Inertia.js, os 16 modelos com todas as 17 `CHECK` constraints em migrations nativas do Django (`manage.py migrate`), a camada pura `domain/`, o contrato exato de `/api/v1` e todos os testes (175 testes Python em PostgreSQL + 25 testes de front-end, inclusive sob usuário restrito sem DDL). |
| 2026-12-07 | **Pronto para VPS:** `compose.prod.yaml` com Caddy (HTTPS automático do Let's Encrypt, HTTP→HTTPS, compressão, cache longo dos assets) e logs rotacionados; `APP_ENV=production` recusa subir sem HTTPS, proxy confiável ou com senhas de exemplo; `TRUSTED_PROXIES` aceita CIDR; cadastro público desligável (`ALLOW_REGISTRATION`, fechado em produção) com o comando `fincore-create-owner`; `scripts/init-production-env.py`, `scripts/backup.sh` (dump verificado + retenção) e `scripts/deploy.sh`. Guia em [docs/deploy.md](docs/deploy.md). Testes de integração da migração para React executados: 165 passaram. |
| 2026-12-06 | Interface migrada de templates Jinja + JavaScript avulso para **React 19 + Inertia.js** sobre o Robyn (adaptador próprio em `presentation/inertia.py`, páginas em `frontend/src/pages/`, build com Vite em `static/build`). Rotas, sessão, CSRF (agora também pelo cabeçalho `X-CSRF-Token`), perfis e regras não mudaram; dinheiro continua `Decimal` no servidor e texto decimal nas props. Bootstrap e Font Awesome passam a vir do bundle, sem CDN, e a CSP perdeu as origens `cdn.jsdelivr.net` e `cdnjs`. Node.js passa a ser pré-requisito de build. Melhoria: a paginação de títulos preserva busca e período. |
| 2026-11-06 | Sugestão de categoria por aprendizado com o histórico (Naive Bayes, sem serviço externo), comando `fincore-seed-demo`, screenshots no README e ações de escrita escondidas para o perfil somente leitura. Correção: o painel "Saldos por conta" da visão geral sempre dizia "Nenhuma conta cadastrada" (a rota não enviava os saldos ao template); o perfil exibia "Administrador" fixo. |
| 2026-11-06 | API JSON de títulos (`/api/v1/titles`: listar, detalhar, cadastrar com parcelas, baixar, cancelar) com idempotência por `operation_key` e especificação OpenAPI em `docs/openapi.yaml`. Correção: reenvio de baixa com chave de outra organização agora é conflito `409` em vez de devolver a baixa alheia. Migration `0018`. |
| 2026-11-06 | Arquitetura: `web.py` (2.600 linhas) dividido em `presentation/routes/` por área; decorators `login_required`/`api_login_required` no lugar de 43 blocos repetidos; todas as consultas das rotas movidas para `application/queries.py` (inclusive o N+1 restante da conciliação); testes de arquitetura. |
| 2026-11-06 | Camada `domain/` com as regras financeiras puras (parcelas, baixas, estados de título, partidas dobradas), testadas sem banco; arredondamento contábil padronizado em meio para cima. |
| 2026-11-06 | Integridade e desempenho: 17 `CHECK` constraints no banco (migration `0017`), saldos contábeis e financeiros agregados no banco (fim dos N+1), paginação de 50 itens nas listas (antes havia um corte silencioso em 100/200) e teste de isolamento entre organizações em todas as rotas com ID. |
| 2026-11-06 | Perfis de acesso (Proprietário, Financeiro, Somente leitura) com página `/members`; bloqueio central de escrita para quem é somente leitura. CI passa a construir a imagem Docker, subir o Compose e rodar os testes com o usuário restrito do banco. |
| 2026-11-06 | Segurança de login: bloqueio de 15 min após 5 falhas por e-mail ou 20 por IP, tempo de resposta igual para e-mail inexistente, logout que revoga a sessão em todos os dispositivos e headers de segurança (CSP sem `unsafe-inline`, `X-Frame-Options`, `nosniff`, HSTS com HTTPS). Migration `0016`. |
| 2026-11-06 | Aplicação em container próprio, separado do banco: Dockerfile sem root, banco só em rede interna, usuário de banco restrito (sem DDL) para o app, migrations automáticas e bloqueio de `AUTH_SECRET` padrão fora do ambiente local. |
| 2026-11-06 | Ícones de mostrar/ocultar senha também no cadastro; senhas dos testes de integração ajustadas à política de senha. |
| 2026-11-05 | Contatos (clientes/fornecedores) com CPF/CNPJ, endereço via CEP, inativação; dados bancários nas contas financeiras (migrations `0014` e `0015`). |
| 2026-11-05 | Cadastro com confirmação de senha e política de força validada no servidor. |
| 2026-11-05 | Valores pt-BR: `1.500` passa a ser lido como R$ 1.500,00 (antes, R$ 1,50). |
| 2026-11-05 | Token CSRF dura o mesmo que a sessão; formulários não falham mais em silêncio após 1 hora. |
| 2026-11-05 | Totais de receitas e despesas abatem estornos e são somados no banco. |
| 2026-11-05 | Baixa e cancelamento de título mostram o motivo real da recusa. |

## Stack e arquitetura atuais

| Camada | Tecnologia / localização |
|---|---|
| Runtime e dependências | Python 3.14, `uv`, `pyproject.toml`, `uv.lock` |
| HTTP e páginas | Django 6 + Gunicorn + WhiteNoise; rotas em `src/fincore/presentation/routes/`, URLs em `config/urls.py`, middlewares em `presentation/middleware.py`, adaptador Inertia em `presentation/inertia.py` e template raiz `templates/app.html` |
| Interface | React 19 + `@inertiajs/react`, Bootstrap 5 e Font Awesome via npm, código em `frontend/src/`, build com Vite para `static/build/` |
| Aplicação | Casos de uso em `src/fincore/application/` |
| Persistência | PostgreSQL 16, Django ORM (`psycopg` 3) e migrations nativas em `src/fincore/infrastructure/migrations/` |
| Execução | Docker Compose com containers separados para aplicação, migrations e banco; `uv run fincore` ou `uv run python manage.py runserver` para desenvolvimento |
| Qualidade | pytest, `django.test.Client`, Ruff; `node --test` para o front-end (funções e renderização de todas as páginas) |

É um **monólito modular em camadas**, com casos de uso no estilo *Transaction Script* e persistência *Active Record* via Django ORM. As dependências seguem uma direção só:

```text
presentation/routes  →  application (casos de uso + queries)  →  domain (regras puras)
                                     ↓
                              infrastructure (models Django, migrations, ViaCEP)
```

- **`domain/`** guarda as regras financeiras puras (dinheiro, parcelas, baixas, estados de título, partidas dobradas) e não importa Django nem outras camadas, então é testado em milissegundos sem banco.
- **`application/`** busca os dados, aplica as regras do domínio dentro de transações e grava; `application/queries.py` concentra as leituras usadas pelas telas.
- **`presentation/`** só traduz HTTP: lê formulários/JSON, chama a aplicação e responde com uma página Inertia (componente React + props serializadas em `presentation/props.py`). Rotas não consultam o ORM diretamente.
- `tests/unit/test_architecture.py` verifica essas duas regras no código-fonte e falha se alguém as quebrar.

Por que não Clean Architecture completa: com um ORM Active Record, separar entidades de domínio dos models exigiria duplicar cada entidade e um mapeador entre elas. A escolha foi isolar o que mais ganha com isso — as regras financeiras — e manter o resto simples. O arquivo de inicialização é `src/fincore/app.py` (WSGI em `src/fincore/config/wsgi.py` e CLI Django em `manage.py`). A aplicação web usa sessão assinada e cookies; formulários de alteração validam CSRF. Senhas são protegidas com Argon2id. Consultas financeiras são limitadas à organização da sessão.

## Funcionalidades presentes

### Identidade e organização

- Cadastro de usuário e organização, login e logout.
- Hash Argon2id, sessão assinada (12 h), cookies HttpOnly/SameSite e CSRF com a mesma duração da sessão, renovado no login/cadastro.
- Login com bloqueio temporário: 5 falhas para o mesmo e-mail ou 20 para o mesmo IP em 15 minutos bloqueiam novas tentativas por 15 minutos (resposta `429`). O bloqueio vale também para e-mails inexistentes e a senha é sempre verificada contra um hash, então a resposta não revela quais contas existem. Atrás de proxy, configure `TRUSTED_PROXIES` para o IP real do cliente ser usado.
- Logout revoga a sessão: o token carrega uma versão (`session_version`) que é incrementada no logout, invalidando cookies copiados em qualquer dispositivo.
- Headers de segurança em todas as respostas da aplicação: CSP sem scripts inline, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy` e, com `SECURE_COOKIES=true`, HSTS. Arquivos de `/static` são servidos direto pelo Robyn sem esses headers; em produção, o proxy reverso deve aplicá-los a tudo.
- Cadastro exige confirmação de senha e senha de 12 a 128 caracteres com pelo menos 3 tipos (minúscula, maiúscula, número, símbolo), sem conter o nome ou o início do e-mail. A regra fica no servidor (`application/identity.py`); a página apenas a espelha para retorno imediato.
- Isolamento de contas, categorias, movimentações, títulos, conciliações e relatórios por organização.
- Perfis de acesso por organização, gerenciados em `/members` pelo proprietário:

  | Perfil | Pode |
  |---|---|
  | Proprietário | Tudo, inclusive adicionar membros, mudar perfis e desativar acessos |
  | Financeiro | Cadastrar e alterar dados financeiros e contábeis; não gerencia membros |
  | Somente leitura | Consultar telas e relatórios; nenhuma alteração |

  A permissão de escrita é verificada num middleware antes de todas as rotas (`POST`/`PUT`/`PATCH`/`DELETE`), então uma rota nova já nasce protegida; o bloqueio responde `403` em HTML ou JSON. A organização sempre mantém pelo menos um proprietário ativo. Membros desativados não entram, mas o histórico é preservado.
- Cadastro próprio de clientes e fornecedores em `/customers` e `/suppliers`, com CPF/CNPJ, endereço, contato, inativação e reativação.
- Consulta de endereço por CEP via ViaCEP, acionada pelo formulário de contato; os campos também podem ser preenchidos manualmente.

### Contas, categorias e transações

- Cadastro de contas financeiras bancárias, caixa e carteira, com banco, código bancário, agência com dígito e número da conta; saldos derivados dos movimentos realizados.
- Categorias de receita e despesa hierárquicas: grupos sintéticos e categorias analíticas; movimentos usam apenas categorias analíticas.
- Receitas, despesas, transferências, movimentos em aberto, liquidação, extrato interno, idempotência e estornos compensatórios.
- Uma transferência cria movimentos pareados de origem/destino, sem gerar receita ou despesa.
- Valores monetários usam `Decimal` no backend e `NUMERIC(15,2)` no banco; nunca usar `float` para dinheiro.
- O banco também aplica as regras principais com `CHECK` constraints (migration `0017`): valores positivos, débito **ou** crédito em cada linha contábil, ajustes de baixa não negativos e tipos/situações válidos. Se um banco antigo tiver linhas fora da regra, a migration não falha: cria a constraint para gravações novas e avisa (`NOTICE`) para corrigir os dados e rodar `VALIDATE CONSTRAINT`.
- Transações, títulos, contatos, diário contábil e conciliação são paginados em 50 itens (`?page=N`), preservando os filtros.
- Formulários aceitam valores em pt-BR (`1.500`, `1.234,56`, `R$ 1.500,00`): ponto entre grupos de 3 dígitos é milhar e vírgula é decimal; formatos ambíguos (`1,000.50`) são recusados. A API JSON usa a notação decimal canônica (`"250.00"`). Regras em `domain/money.py`.

**Transações e títulos não são o mesmo cadastro.** Uma transação representa um movimento financeiro que aparece no extrato; um título representa uma obrigação a pagar ou um recebível. Não transformar títulos em tipos, filtros ou aliases de transações.

### Contas a pagar e a receber (títulos)

- Títulos independentes, contatos vinculados, busca, filtros por situação e vencimento e estado vazio.
- Os contatos cadastrados podem ser reutilizados na criação de títulos; contatos novos ainda podem ser informados diretamente no formulário.
- Cadastro por drawer responsivo com descrição, contato, documento (número, tipo e série), categoria, centro de custo/projeto, valor, datas de emissão/vencimento, forma e condição, conta, parcelas, observações e referência de anexo.
- Campos específicos a pagar: beneficiário, código de barras/linha digitável, dados bancários ou chave Pix e referência opcional de aprovador.
- Campos específicos a receber: pedido/contrato/venda, meio e data de envio da cobrança, previsão de recebimento e link/identificador.
- Parcelas são títulos próprios, ligadas por grupo, e preservam o total com valores decimais exatos.
- Baixas parciais/finais guardam valor aplicado, data, desconto, juros, multa, tarifas, valor líquido, conta, forma e referência do comprovante. O saldo é derivado dos valores aplicados.
- Baixa e transação do extrato são gravadas atomicamente; títulos sem baixa não alteram saldo. Cancelamento é permitido somente para título aberto sem baixa. Títulos com baixa não são excluídos fisicamente. Quando uma baixa ou cancelamento é recusado, a página do tipo do título (a pagar/receber) mostra o motivo.
- Anexos, cobrança, comprovante, aprovação e dados bancários são referências informadas pelo usuário. Não há upload de arquivos, processo de aprovação nem conexão de pagamento implementados.

### Contabilidade

- Plano de contas hierárquico sintético/analítico, contas por natureza (ativo, passivo, patrimônio líquido, receita e despesa), diário, débitos/créditos, partidas dobradas, livro razão e estornos.
- Lançamentos efetivados precisam ter no mínimo duas linhas e total de débitos igual ao total de créditos. Grupos sintéticos não recebem partidas.
- Movimentações liquidadas e transferências geram lançamentos contábeis vinculados atomicamente.
- Estorno gera lançamento compensatório, preservando o original. Há comando idempotente de backfill para movimentos liquidados históricos.
- Regras completas: [docs/accounting.md](docs/accounting.md).

### Conciliação e relatórios

- Importação de OFX 1.x SGML para uma conta selecionada, deduplicação por FITID, revisão manual, conciliar/desconciliar e auditoria.
- Match exige conta, data e valor correspondentes; divergências são rejeitadas.
- Relatórios por período, exportação CSV e PDF.
- Totais de receitas e despesas (visão geral e relatórios) consideram só movimentos liquidados e abatem estornos da natureza do movimento original; o estorno entra no período da sua própria data. Transferências não entram nesses totais.
- Limites OFX: não processa OFX 2.x XML, múltiplas contas no mesmo arquivo, conversão de moeda ou upload multipart.

### API e demonstrações

- API JSON `/api/v1`: saúde, sessão/CSRF, contas, categorias e transações (listar, consultar, criar, liquidar e estornar), com paginação e isolamento por organização.
- Títulos são operados pelas páginas HTML `/payables` e `/receivables`; ainda não há API JSON de títulos.
- `/integrations` permite executar simuladores locais de Pix, boleto, cartão, webhook e Open Finance.
- Contratos e rotas: [docs/api.md](docs/api.md). Limites de integrações: [docs/external-integrations.md](docs/external-integrations.md).

## Modelo de dados e regras entre módulos

Os modelos Tortoise estão em `src/fincore/infrastructure/models.py`; migrations em `src/fincore/infrastructure/migrations/` são a fonte versionada do schema.

| Modelo | Responsabilidade e vínculos principais |
|---|---|
| `Organization`, `User`, `Membership` | Identidade, organização e associação que limita o tenant de cada sessão |
| `FinancialAccount` | Conta financeira BRL, tipo, banco e metadados; saldo é calculado dos movimentos liquidados e saldo inicial |
| `Category` | Receita/despesa, tipo sintético/analítico, categoria superior e vínculo contábil |
| `FinancialTransaction` | Movimento do extrato, valor decimal, competência/vencimento, status, conta/categoria, ator da liquidação, idempotência, transferência/estorno |
| `Counterparty` | Contato de título (fornecedor, cliente ou outro) pertencente à organização |
| `FinancialTitle` | Título a pagar/receber, contato, conta/categoria, documento, valores/datas, parcela, estado e referências específicas |
| `TitleSettlement` | Baixa de título com valor aplicado, ajustes, valor líquido, comprovante e referência única à transação gerada |
| `LedgerAccount` | Plano contábil, natureza e hierarquia sintética/analítica |
| `JournalEntry`, `JournalEntryLine` | Cabeçalho e linhas de débito/crédito; efetivação e estorno rastreáveis |
| `ImportedStatementTransaction` | Linha importada de OFX e identidade externa por conta/FITID |
| `ReconciliationMatch`, `ReconciliationEvent` | Vínculo com transação interna e trilha de conciliar/desconciliar |

As regras contábeis, estados e invariantes estão detalhados em [docs/accounting.md](docs/accounting.md), [docs/requirements.md](docs/requirements.md) e [AGENTS.md](AGENTS.md). Não criar um campo de saldo editável como fonte da verdade; derive valores realizados dos movimentos/diário. Datas de competência, vencimento e liquidação representam conceitos diferentes.

## Instalação reproduzível

### Pré-requisitos

- Git.
- Docker Engine/Desktop com Docker Compose v2.
- Python 3.14 e `uv` (ou instale `uv` pelo método oficial da sua plataforma).
- Node.js 22.12+ (recomendado 24 LTS) e npm, só para compilar a interface fora do Docker. A imagem Docker compila a interface sozinha.
- Porta `8080` livre. A porta `5433` só é usada no modo de desenvolvimento (`compose.dev.yaml`); o banco de teste usa `5434`.

### Opção A — tudo em containers (aplicação separada do banco)

É o modo recomendado e o mesmo desenho que será usado em produção. A aplicação e o banco rodam em **containers separados**:

```text
            host (127.0.0.1:8080)
                    │
          ┌─────────▼─────────┐   rede frontend (saída para internet, ex.: ViaCEP)
          │   app (FinCore)   │
          └─────────┬─────────┘
                    │ rede backend (internal: sem internet, sem porta no host)
   ┌────────────────┼────────────────┐
   │ migrate (roda e termina)        │ db (PostgreSQL, volume pgdata)
   └─────────────────────────────────┘
```

- **O banco não é alcançável de fora:** fica só na rede interna `backend`, sem porta publicada no host.
- **Dois usuários de banco:** o `migrate` usa o dono (`POSTGRES_USER`) para aplicar migrations e depois cria/atualiza o usuário restrito `APP_DB_USER`. O `app` conecta só com esse usuário, que pode ler e gravar dados, mas **não** cria, altera nem apaga tabelas e não acessa o histórico de migrations.
- **Container da aplicação endurecido:** usuário sem root (`uid 10001`), sistema de arquivos somente leitura, `cap_drop: ALL`, `no-new-privileges` e healthcheck em `/health`.
- **Segredos obrigatórios:** o Compose não sobe sem `POSTGRES_PASSWORD`, `APP_DB_PASSWORD` e `AUTH_SECRET`; a aplicação recusa subir exposta na rede com o `AUTH_SECRET` padrão ou com menos de 32 caracteres.

```bash
cp .env.example .env
# edite o .env: troque POSTGRES_PASSWORD, APP_DB_PASSWORD e AUTH_SECRET
python -c "import secrets; print(secrets.token_urlsafe(48))"   # gera um AUTH_SECRET
docker compose up -d --build
docker compose ps            # migrate deve aparecer como "exited (0)"; app e db "healthy"
```

Abra `http://127.0.0.1:8080`. As migrations rodam sozinhas a cada `up`, então depois de um `git pull` basta repetir `docker compose up -d --build`.

Operar só a aplicação, sem tocar no banco:

```bash
docker compose up -d --build app     # reconstrói e reinicia só o app (roda migrate antes)
docker compose logs -f app
docker compose restart app
docker compose stop app
```

`docker compose down` para **todos** os serviços (o volume é mantido). Para mexer só na aplicação, sempre informe `app` no comando.

### Opção B — aplicação fora do Docker (desenvolvimento)

Útil para depurar com recarga rápida. O arquivo `compose.dev.yaml` publica o banco em `127.0.0.1:5433` só para isso:

```bash
uv sync
npm --prefix frontend ci
npm --prefix frontend run build
cp .env.example .env
docker compose -f compose.yaml -f compose.dev.yaml up -d db
uv run tortoise -c fincore.config.database.TORTOISE_ORM migrate
uv run fincore
```

Para trabalhar na interface, deixe `npm --prefix frontend run dev` rodando em outro terminal: ele recompila `static/build` a cada alteração em `frontend/src/` (com source maps) e basta recarregar o navegador. Não há servidor de HMR do Vite porque a CSP não permite scripts de outra origem. Sem build, as páginas mostram o aviso "Interface não compilada".

Nesse modo a aplicação conecta como o usuário dono e escuta só em `127.0.0.1`, por isso aceita o `AUTH_SECRET` padrão. Não use `compose.dev.yaml` em produção.

### Uso e cuidados com os dados

Crie o usuário e a organização pela tela de cadastro. As senhas do `.env.example` são públicas e servem só para uso local; não envie `.env` ao Git.

O PostgreSQL usa o volume persistente `pgdata`. **Não execute `docker compose down -v`, `docker volume rm`, `TRUNCATE`, limpeza de migrations ou comandos de reset em bancos com dados.** Alterações de schema devem usar migrations aditivas e reversíveis sempre que possível.

Para verificar o serviço:

```bash
curl http://127.0.0.1:8080/health
```

### Dados de demonstração (opcional)

Para explorar o sistema ou montar uma demo pública, crie uma organização fictícia com três meses de movimentos, títulos parcelados, uma baixa parcial e um usuário somente leitura:

```bash
FINCORE_ALLOW_DEMO_SEED=1 uv run fincore-seed-demo
# com containers:
docker compose run --rm -e FINCORE_ALLOW_DEMO_SEED=1 app fincore-seed-demo
```

Login: `demo@fincore.example` / `Paes-Quentinhos-2026` (proprietária) e `leitura@fincore.example` (somente leitura). O comando exige a variável de confirmação e recusa rodar duas vezes no mesmo banco. **Nunca use em banco com dados reais.**

Para movimentos contábeis históricos anteriores ao vínculo com o razão, o backfill opcional é idempotente:

```bash
uv run fincore-backfill-accounting
# ou, com containers:
docker compose run --rm app fincore-backfill-accounting
```

### Variáveis de ambiente

`.env.example` é a configuração local executável. Variáveis principais:

| Variável | Padrão local | Uso |
|---|---|---|
| `APP_HOST` | `127.0.0.1` | Interface de rede do Robyn (no container: `0.0.0.0`) |
| `APP_PORT` | `8080` | Porta HTTP |
| `POSTGRES_USER` | `fincore` | Usuário dono do banco; no Docker, usado só pelo `migrate` |
| `POSTGRES_PASSWORD` | `change-me-locally` | Senha local apenas |
| `POSTGRES_DB` | `fincore` | Banco de desenvolvimento |
| `POSTGRES_HOST` | `127.0.0.1` | Host PostgreSQL visto pela aplicação |
| `POSTGRES_PORT` | `5433` | Porta publicada para desenvolvimento |
| `APP_DB_USER` | `fincore_app` | Usuário restrito (sem DDL) usado pelo container `app` |
| `APP_DB_PASSWORD` | `change-me-app-locally` | Senha do usuário restrito (16+ caracteres) |
| `APP_BIND` / `APP_PUBLISHED_PORT` | `127.0.0.1` / `8080` | Onde o Compose publica a aplicação no host |
| `DATABASE_URL` | ausente | Se definida, substitui os campos PostgreSQL |
| `AUTH_SECRET` | chave de desenvolvimento | Assinatura de sessão; obrigatório trocar (32+ caracteres) quando a aplicação escuta fora de `127.0.0.1` |
| `SECURE_COOKIES` | `false` | Ativar `true` atrás de HTTPS (também liga o HSTS) |
| `TRUSTED_PROXIES` | vazio | IPs ou faixas CIDR de proxies reversos confiáveis, separados por vírgula; só deles o `X-Forwarded-For` é aceito para o limite de login por IP |
| `APP_ENV` | `development` | `production` faz a aplicação recusar subir sem `SECURE_COOKIES=true`, sem `TRUSTED_PROXIES`, com `AUTH_SECRET` fraco ou senhas do `.env.example` |
| `ALLOW_REGISTRATION` | `true` | Cadastro público de organizações em `/register`; em produção fica `false` e o proprietário é criado com `fincore-create-owner` |
| `DOMAIN` / `ACME_EMAIL` | ausente | Só produção (`compose.prod.yaml`): domínio do certificado HTTPS e e-mail do Let's Encrypt |

O Compose de teste tem credenciais fixas exclusivamente locais em `compose.yaml`, porta 5434 e volume `pgtestdata`. Nunca reutilize esses valores em produção.

### Produção em VPS

O roteiro completo está em **[docs/deploy.md](docs/deploy.md)**. Resumo:

```bash
python3 scripts/init-production-env.py --domain financeiro.suaempresa.com.br --email ti@suaempresa.com.br
docker compose up -d --build --wait          # Caddy + app + migrate + db, com HTTPS automático
docker compose exec app fincore-create-owner # primeiro proprietário (cadastro público fechado)
./scripts/backup.sh                          # agende no cron e copie para fora da VPS
./scripts/deploy.sh                          # atualizações: backup, pull, build, migrate, health
```

- `compose.prod.yaml` coloca o Caddy (portas 80/443) na frente do app, remove a porta 8080 do host, liga `APP_ENV=production`, `SECURE_COOKIES=true`, `TRUSTED_PROXIES` com o IP fixo do Caddy e rotação de logs.
- Com `APP_ENV=production` a aplicação recusa iniciar com configuração insegura (sem HTTPS, sem proxy confiável, `AUTH_SECRET` fraco ou senhas de exemplo).
- Banco gerenciado (RDS, Cloud SQL etc.): remova o serviço `db`, aponte `POSTGRES_HOST` para ele, mantenha os dois usuários (dono para migrations, restrito para o app) e exija TLS.
- Não há alta disponibilidade, envio de e-mail nem recuperação de senha; veja as limitações em `docs/deploy.md`.

### Banco de teste e testes

O banco de teste é separado e persistente. Os testes não apagam dados e podem deixar registros de teste nele:

```bash
docker compose --profile test up -d db-test
DATABASE_URL=postgres://fincore_test:fincore_test_local@127.0.0.1:5434/fincore_test uv run tortoise -c fincore.config.database.TORTOISE_ORM migrate
DATABASE_URL=postgres://fincore_test:fincore_test_local@127.0.0.1:5434/fincore_test uv run pytest
```

Testes sem `DATABASE_URL` ignoram casos que exigem persistência PostgreSQL. Nunca configure os testes para apontar ao banco de desenvolvimento ou produção. Com o banco de teste já migrado, execute `uv run pytest` para a suíte unitária e de integração.

Checagens de qualidade:

```bash
uv run ruff check .
uv run ruff format --check .
npm --prefix frontend test        # funções de dinheiro/máscaras e renderização de todas as páginas
npm --prefix frontend run build
```

## Migrations e preservação dos dados

- A sequência versionada fica em `src/fincore/infrastructure/migrations/`.
- Para gerar uma migration depois de alterar modelos, inspecione o diff e rode `uv run tortoise -c fincore.config.database.TORTOISE_ORM makemigrations`.
- Aplique com `uv run tortoise -c fincore.config.database.TORTOISE_ORM migrate`. Faça isso sempre depois de `git pull`: subir a aplicação com migrations pendentes causa erros como `column ... does not exist`.
- Para conferir se os models e as migrations estão alinhados, `makemigrations` deve responder `No changes detected`.
- Em teste, defina `DATABASE_URL` para o serviço de teste antes dos comandos.
- Antes de uma mudança, leia as migrations existentes, preserve registros e inclua teste de compatibilidade. Não use `generate_schemas()` como migration de produção.

## Estrutura do repositório

```text
src/fincore/
  app.py                         inicialização Robyn, health e lifecycle ORM
  domain/                        regras puras (sem banco/framework): dinheiro, partidas dobradas, títulos
  application/                   casos de uso: buscam dados, aplicam as regras do domain e gravam
  config/                        variáveis de ambiente e conexão ORM
  infrastructure/                 modelos Tortoise e migrations versionadas
  infrastructure/db_roles.py     usuário restrito do banco usado pelo container app
  application/queries.py         consultas de leitura usadas pelas telas e pela API
  presentation/web.py            sessão, CSRF, props compartilhadas, paginação e decorators de login
  presentation/inertia.py        protocolo Inertia (HTML inicial, JSON, versão de assets, partial reload)
  presentation/props.py          serialização de entidades em props (dinheiro como texto decimal)
  presentation/routes/           rotas HTTP, um arquivo por área (finance, accounting, api...)
templates/app.html                template raiz do Inertia (único template Jinja)
frontend/src/pages/               páginas React, uma por componente Inertia (Accounts, Titles...)
frontend/src/components/          layout, drawer, modal de confirmação, paginação, formulários
frontend/src/lib/                 dinheiro, datas, máscaras, CSRF e rótulos em pt-BR
frontend/src/styles/              tema claro/escuro e estilos da interface
frontend/tests/                   testes node:test (funções e renderização das páginas)
static/js/theme.js                aplica o tema salvo antes da pintura
static/build/                     saída do Vite (gerada; fora do Git)
Dockerfile                        imagem da aplicação (sem root, só leitura)
compose.yaml                      app, migrate, db (rede interna) e db-test
compose.dev.yaml                  só dev: publica o banco em 127.0.0.1:5433
compose.prod.yaml                 produção: Caddy com HTTPS, APP_ENV=production, logs rotacionados
deploy/Caddyfile                  proxy HTTPS (certificado automático, cache de assets)
scripts/                          init-production-env.py, backup.sh e deploy.sh da VPS
docs/                             requisitos, contratos, contabilidade e decisões
tests/unit/                       regras de domínio sem banco e testes de arquitetura
tests/integration/                persistência PostgreSQL e fluxos HTTP
```

## Documentos de referência

- `AGENTS.md`: regras de negócio, segurança, arquitetura e instruções para implementação autônoma.
- `docs/requirements.md`: histórias de usuário e critérios de aceite.
- `docs/progress.md`: estado validado, pendências e próximo passo.
- `docs/decisions.md`: decisões técnicas e limitações conhecidas.
- `docs/api.md`: rotas HTML e contrato JSON.
- `docs/accounting.md`: regras de partidas dobradas.
- `docs/external-integrations.md`: como planejar integrações futuras.
