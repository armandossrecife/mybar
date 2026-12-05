# MyBar — Backend (API REST)

API do MyBar em **Python 3.12 + FastAPI**, com **SQLAlchemy 2** (ORM), **Pydantic 2** (contratos),
**Alembic** (migrações), **PyJWT** (tokens), **pwdlib/Argon2id** (hash de senha e PIN) e **SlowAPI**
(limite de tentativas). O banco é trocável pela variável `MYBAR_DATABASE_URL`: SQLite no protótipo,
PostgreSQL no Docker, MySQL/MariaDB também suportados (ADR-04).

## Arquitetura em camadas

```
app/
├── api/v1/routers/   Apresentação: rotas, autenticação/autorização por dependências, códigos HTTP
├── schemas/          Contratos Pydantic (entrada/saída), conversões e mascaramento de CPF
├── services/         Casos de uso e regras RN01–RN16, transação, auditoria
├── domain/           Regras puras (sem banco nem HTTP): taxa de serviço, transições, CPF, senha/PIN
├── repositories/     Consultas SQLAlchemy, paginação e agregações (nunca fazem commit)
├── models/           Entidades ORM, índices e restrições
└── core/             Configuração, banco, JWT, erros RFC 9457, logs JSON, limite de tentativas
```

Regras de dependência verificadas por `tests/test_arquitetura.py`:

- rotas não importam `models` nem `repositories`;
- `domain` não importa SQLAlchemy, FastAPI nem serviços;
- serviços não conhecem FastAPI/Starlette;
- toda rota, exceto login, refresh e health, declara os perfis autorizados.

| Módulo (serviço)    | Casos de uso       | Requisitos       |
|---------------------|--------------------|------------------|
| `AuthService`       | UC11, SF01, SF02   | RF-22, RF-23     |
| `ContaService`      | UC01               | RF-01 a RF-05, RF-09 |
| `LancamentoService` | UC02               | RF-06 a RF-08    |
| `FechamentoService` | UC03               | RF-10 a RF-14    |
| `ProducaoService`   | UC04, UC05         | RF-15, RF-16     |
| `CadastroService`   | UC06, UC07, UC09   | RF-17, RF-18, RF-20 |
| `UsuarioService`    | UC08               | RF-19            |
| `ExpedienteService` | UC09               | RF-21            |
| `RelatorioService`  | UC10               | RF-25            |
| `AuditoriaService`  | todos              | RF-24            |

## Executar localmente

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env
alembic upgrade head          # cria/atualiza o esquema
python -m scripts.seed        # Administrador + dados de demonstração (MYBAR_SEED_DEMO=true)
uvicorn app.main:app --reload # http://127.0.0.1:8000/api/docs
```

Em contêiner, `scripts/iniciar.sh` faz os três passos e sobe o Gunicorn com workers Uvicorn.

### Variáveis de ambiente (prefixo `MYBAR_`)

| Variável            | Padrão                    | Descrição                                                         |
|---------------------|---------------------------|-------------------------------------------------------------------|
| `DATABASE_URL`      | `sqlite:///./mybar.db`    | URL SQLAlchemy. Ex.: `postgresql+psycopg://u:s@host:5432/mybar`    |
| `JWT_SECRET`        | valor inseguro de dev     | Chave HS256. Obrigatória (32+ caracteres) com `AMBIENTE=producao`  |
| `AMBIENTE`          | `desenvolvimento`         | `desenvolvimento`, `teste` ou `producao`                          |
| `STORAGE_DIR`       | `./storage`               | Diretório local de arquivos (exportações, uploads)                |
| `ACCESS_TTL_MIN`    | `15`                      | Validade do access token                                          |
| `REFRESH_TTL_H`     | `12`                      | Validade do refresh token (cookie HttpOnly)                       |
| `OP_TOKEN_TTL_S`    | `120`                     | Validade dos tokens de operação (PIN) e elevação (Administrador)  |
| `COOKIE_SECURE`     | `false`                   | `true` quando servido por HTTPS                                   |
| `RATE_LIMIT_AUTH`   | `10/minute`               | Limite em login, PIN e elevação, por IP                           |
| `TIMEZONE`          | `America/Fortaleza`       | Fuso do estabelecimento (períodos dos relatórios)                 |
| `SEED_DEMO`         | `false`                   | Cria usuários, tipos, itens e ingressos de demonstração           |
| `ADMIN_EMAIL` / `ADMIN_SENHA` / `ADMIN_PIN` | ver `.env.example` | Administrador criado quando não existe nenhum      |

## Segurança

| Mecanismo                | Como funciona                                                                                       |
|--------------------------|-----------------------------------------------------------------------------------------------------|
| Access token             | JWT HS256 de 15 min, enviado em `Authorization: Bearer`; o frontend guarda só em memória.           |
| Refresh token            | Opaco, 12 h, cookie `HttpOnly; SameSite=Strict; Path=/api/v1/auth`, só o hash SHA-256 no banco. É trocado a cada uso. Reapresentar um token já trocado revoga a sessão inteira (a família); há uma tolerância de 20 s para várias abas renovando juntas. |
| Token de operação (SF01) | `POST /auth/pin` com código + PIN → JWT de 2 min ligado a uma ação, uso único (`jti`), enviado em `X-Operation-Token`. Identifica **quem executou**. |
| Token de elevação (SF02) | `POST /auth/elevar` com credenciais de Administrador + motivo → `X-Elevation-Token` para estornos, exclusão de pagamento e ingresso cortesia (RN06). |
| Credenciais (RN15)       | Argon2id; senha com 8+ caracteres, letras e números, fora de lista comum, sem nome/e-mail; PIN de 4–6 dígitos, não sequencial, único; bloqueio de 15 min após 5 erros. |
| Auditoria (RF-24)        | Tabela `auditoria` somente de inclusão; gatilhos no banco bloqueiam UPDATE e DELETE (SQLite, PostgreSQL e MySQL). |
| Erros                    | `application/problem+json` com `codigo` da regra (ex.: `RN01_CPF_COM_CONTA_ABERTA`) e `request_id`.  |

### Exemplo com `curl`

```bash
API=http://localhost:8000/api/v1
TOKEN=$(curl -s -X POST $API/auth/login -H 'Content-Type: application/json' \
  -d '{"identificador":"garcom@mybar.local","senha":"Atende#2026"}' | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
OP=$(curl -s -X POST $API/auth/pin -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"codigo":10,"pin":"2468","acao":"abrir_conta"}' | python -c "import sys,json;print(json.load(sys.stdin)['token'])")
curl -s -X POST $API/contas -H "Authorization: Bearer $TOKEN" -H "X-Operation-Token: $OP" \
  -H 'Content-Type: application/json' \
  -d '{"cpf":"52998224725","nome":"Kelson Aires","celular":"86999990000","numero":108}'
```

(O expediente precisa estar aberto: `POST /expediente/abrir` com token de Administrador.)

## Banco de dados

- Valores em **centavos** (`*_centavos INTEGER`) e percentuais em **pontos-base** (`*_bp`, 1000 = 10,00%): cálculo
  exato em qualquer banco (ADR-05).
- Datas em UTC com fuso (`UTCDateTime`), inclusive no SQLite.
- RN01 e RN02 garantidas também por **índices únicos parciais** (`WHERE status = 'ABERTA'`).
- Concorrência otimista na conta (`version_id_col`): edição simultânea → `409 CONFLITO_VERSAO`.
- O lançamento guarda descrição, preço, percentual e tipo do momento (RN05), então o relatório não muda se o
  cardápio mudar.

```bash
alembic upgrade head                                   # aplica migrações
alembic revision --autogenerate -m "descrição"         # nova migração após alterar app/models
MYBAR_DATABASE_URL=postgresql+psycopg://... alembic upgrade head   # outro banco
```

MySQL/MariaDB: instale `PyMySQL`, use `mysql+pymysql://...` e veja o Documento de Arquitetura, seção 8.4, para
índices parciais.

## Testes

```bash
pytest                                  # 89 testes em SQLite (≈ 20 s)
pytest --cov --cov-report=term          # cobertura (domínio 100%, total ≈ 95%)
MYBAR_TEST_DATABASE_URL=postgresql+psycopg://mybar:mybar@localhost:5432/mybar_teste pytest   # PostgreSQL real
ruff check . && ruff format --check .   # estilo
```

| Arquivo                                          | Conteúdo                                                                 |
|--------------------------------------------------|--------------------------------------------------------------------------|
| `tests/unit/test_regras.py`                      | RN08 (exemplo da ERS: R$ 110,40), transições RN11, pagamento/troco, CPF, senha e PIN |
| `tests/integration/test_auth.py`                 | Login, bloqueio, refresh rotativo e reutilização, logout, PIN, elevação, uso único |
| `tests/integration/test_contas.py`               | Abertura, RN01–RN04, cortesia, versão, cancelamento                      |
| `tests/integration/test_fluxo.py`                | Cozinha → balcão → entrega, estorno, fechamento, dispensa de taxa, relatório, CSV/PDF, RN14 |
| `tests/integration/test_cadastros_permissoes.py` | RBAC por perfil, cadastros, RN12, usuários, auditoria imutável           |
| `tests/test_arquitetura.py`                      | Dependências entre camadas e perfis em todas as rotas                    |

Cada teste recebe um banco novo: uma cópia de um modelo SQLite já migrado e populado ou, no PostgreSQL,
as tabelas são esvaziadas e repopuladas.

## Arquivos

Relatórios em PDF são gravados em `STORAGE_DIR/exports/AAAA/MM/<uuid>.pdf`, com metadados na tabela `arquivo` e
validade de 24 h. O download é feito por `GET /api/v1/arquivos/{id}` (somente Administrador). A pasta `uploads/`
fica reservada para envios futuros (ADR-11).
