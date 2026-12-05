# MyBar — Sistema Gerenciador de Bares e Restaurantes (protótipo)

Protótipo que implementa a **ERS MyBar 2.0** seguindo o **Documento de Arquitetura 1.0**: um monólito em
camadas com três partes, todas no mesmo servidor local.

| Contêiner  | Tecnologia                                          | Função                                                  |
|------------|-----------------------------------------------------|---------------------------------------------------------|
| `frontend` | Nginx + HTML, CSS, JavaScript e Bootstrap 5.3       | Telas (modo claro/escuro) e proxy de `/api` para a API |
| `backend`  | Python 3.12, FastAPI, SQLAlchemy 2, Pydantic 2, JWT | API REST, regras de negócio, autenticação e auditoria  |
| `db`       | PostgreSQL 16                                       | Banco de dados (o protótipo também roda com SQLite)     |

```
Navegador ──HTTP:8080──▶ frontend (Nginx) ──/api──▶ backend (FastAPI :8000) ──SQL──▶ db (PostgreSQL :5432)
                                                        └── volume "arquivos" (relatórios PDF exportados)
```

Tudo é open source. Detalhes de cada aplicação:

- [`backend/README.md`](backend/README.md): API, camadas, banco, testes do backend.
- [`frontend/README.md`](frontend/README.md): páginas, núcleo JavaScript, tema, testes do frontend.
- [`docs/`](docs/): [Especificação de Requisitos](http://htmlpreview.github.io/?https://github.com/armandossrecife/mybar/blob/main/docs/MyBar-ERS-2.0.html) (ERS 2.0) e [Documento de Arquitetura](http://htmlpreview.github.io/?https://github.com/armandossrecife/mybar/blob/main/docs/MyBar-Arquitetura-1.0.html) 1.0 em HTML.

---

## 1. Executar com Docker (recomendado)

### 1.1 Pré-requisitos

- Docker Engine 24 ou superior com o plugin **Docker Compose v2** (`docker compose version`),
  ou Docker Desktop no Windows/macOS.
- Porta **8080** livre (pode ser trocada no `.env`).
- Acesso à internet **na primeira execução**, para baixar as imagens `python:3.12-slim`, `nginx:1.27-alpine` e
  `postgres:16-alpine` e os pacotes Python.

### 1.2 Passo a passo

```bash
# 1) Entre na pasta do projeto (onde está este README)
cd mybar

# 2) Crie o arquivo de configuração a partir do modelo
cp .env.example .env            # no Windows (PowerShell): Copy-Item .env.example .env

# 3) Edite o .env: troque POSTGRES_PASSWORD e gere uma chave para MYBAR_JWT_SECRET
openssl rand -hex 32            # ou: python -c "import secrets; print(secrets.token_hex(32))"

# 4) Construa as imagens e suba os três contêineres
docker compose up -d --build

# 5) Acompanhe até os três ficarem "healthy" (leva ~30 s na primeira vez)
docker compose ps
docker compose logs -f backend  # Ctrl+C para sair dos logs
```

Na primeira subida, o contêiner `backend` executa sozinho:

1. `alembic upgrade head`: cria as tabelas no PostgreSQL;
2. `python -m scripts.seed`: cria o Administrador e, com `MYBAR_SEED_DEMO=true`, os dados de demonstração;
3. Gunicorn com workers Uvicorn na porta 8000 (acessível só pela rede interna do Compose).

### 1.3 Acessar

| O quê                    | Endereço                               |
|--------------------------|----------------------------------------|
| Sistema                  | http://localhost:8080                  |
| Documentação da API      | http://localhost:8080/api/docs         |
| Saúde da API e do banco  | http://localhost:8080/api/v1/health    |

De um celular ou tablet na mesma rede Wi-Fi, use o IP do servidor, por exemplo `http://192.168.0.10:8080`.

### 1.4 Usuários de demonstração

| Perfil              | E-mail (login)        | Senha         | Código | PIN  |
|---------------------|-----------------------|---------------|--------|------|
| Administrador       | `admin@mybar.local`   | `Gestao#2026` | 1      | 9071 |
| Garçom              | `garcom@mybar.local`  | `Atende#2026` | 10     | 2468 |
| Cozinha             | `cozinha@mybar.local` | `Panela#2026` | 20     | 3579 |
| Atendente de Balcão | `balcao@mybar.local`  | `Drinks#2026` | 30     | 8642 |

O login aceita e-mail ou código. Operações sensíveis pedem **código + PIN** (SF01). Estornos e exclusões de
pagamento pedem **e-mail e senha do Administrador** e um motivo (SF02).

### 1.5 Roteiro para experimentar (≈ 5 minutos)

1. **Administrador** → *Configuração* → **Abrir expediente**. Sem isso o sistema fica em modo Gestão (RN13).
2. **Garçom** (outra janela anônima) → *Contas* → **Nova conta**: CPF válido (ex.: `529.982.247-25`), nome,
   celular, comanda → confirme com o PIN `2468`. O ingresso já entra na conta.
3. Na conta, busque `batata` e `1005` (caipirinha), ajuste quantidades → **Enviar pedido** → PIN.
4. **Cozinha** → a batata aparece na fila → **Iniciar** → **Pronto** (atualiza sozinha a cada 3 s).
5. **Balcão** → **Iniciar** a caipirinha → marque os dois itens → código do garçom `10` → **Registrar entrega** → PIN `8642`.
6. **Garçom** → **Fechar conta** → registre um Pix parcial e o restante em dinheiro, informando o valor recebido
   (o troco é calculado) → **Concluir fechamento**.
7. **Administrador** → *Relatório* (CSV/PDF), *Auditoria* (quem fez o quê) e tente encerrar o expediente com uma
   conta aberta para ver a RN14.

Use o ícone ☀/🌙 na barra superior para alternar entre **tema claro, escuro ou automático**.

### 1.6 Operação do dia a dia

```bash
docker compose ps                         # situação dos contêineres
docker compose logs -f                    # logs de todos (JSON no backend)
docker compose restart backend            # reinicia só a API
docker compose down                       # para tudo (os dados ficam nos volumes)
docker compose up -d --build              # atualiza após mudar o código

# Backup do banco e dos arquivos
docker compose exec db pg_dump -U mybar -Fc mybar > mybar-$(date +%Y%m%d-%H%M).dump
docker run --rm -v mybar_arquivos:/dados -v "$PWD":/backup alpine tar czf /backup/arquivos.tar.gz -C /dados .

# Restaurar um dump
docker compose exec -T db pg_restore -U mybar -d mybar --clean < mybar-AAAAMMDD-HHMM.dump

# Apagar TUDO (banco e arquivos) e começar do zero
docker compose down -v
```

### 1.7 Problemas comuns

| Sintoma                                           | Causa provável e solução                                                                                  |
|---------------------------------------------------|-----------------------------------------------------------------------------------------------------------|
| `required variable MYBAR_JWT_SECRET is missing`   | Falta o arquivo `.env`. Faça o passo 2.                                                                    |
| `port is already allocated`                       | A porta 8080 está ocupada. Mude `MYBAR_PORTA` no `.env`.                                                    |
| Backend reinicia em laço                          | Veja `docker compose logs backend`. Senha do banco com caracteres especiais? Use só letras e números.      |
| Login funciona, mas ao recarregar volta ao login  | Com `MYBAR_COOKIE_SECURE=true` e acesso por HTTP o navegador descarta o cookie. Use `false` sem HTTPS.     |
| `Muitas tentativas` (HTTP 429)                    | Limite de 10 tentativas por minuto em login/PIN (proteção RN15). Aguarde um minuto.                        |
| Mudei senha/PIN do admin no `.env` e nada mudou   | O seed só cria o admin quando não existe nenhum. Altere pela tela *Usuários* ou recrie com `down -v`.     |
| `/api/docs` em branco                             | O Swagger UI baixa scripts do jsDelivr: o navegador precisa de internet.                                  |

---

## 2. Executar sem Docker (desenvolvimento)

Pré-requisitos: **Python 3.12+** e **Node.js 20+**. O banco é um arquivo SQLite: não precisa instalar servidor.

```bash
# Terminal 1 — backend (API em http://127.0.0.1:8000)
cd backend
python -m venv .venv
source .venv/bin/activate                # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                     # SQLite em ./mybar.db, seed de demonstração ligado
alembic upgrade head
python -m scripts.seed
uvicorn app.main:app --reload

# Terminal 2 — frontend (http://localhost:5173, com proxy de /api para o backend)
cd frontend
npm run dev                              # não precisa de npm install para rodar
```

Para usar PostgreSQL no desenvolvimento, troque `MYBAR_DATABASE_URL` no `backend/.env`
(ex.: `postgresql+psycopg://mybar:mybar@localhost:5432/mybar`) e rode `alembic upgrade head` de novo.

---

## 3. Testes automáticos

| Suíte                    | Onde        | Comando                                                       | O que cobre                                                     |
|--------------------------|-------------|---------------------------------------------------------------|-----------------------------------------------------------------|
| Backend (89 testes)      | `backend/`  | `pytest --cov`                                                | Regras RN01–RN16, API, segurança, RBAC, auditoria, arquitetura  |
| Backend no PostgreSQL    | `backend/`  | `MYBAR_TEST_DATABASE_URL=postgresql+psycopg://… pytest`       | A mesma suíte contra um PostgreSQL real                          |
| Frontend unitários (14)  | `frontend/` | `npm test`                                                    | Formatação, CPF, moeda, cliente da API e renovação de token     |
| Ponta a ponta (16)       | `frontend/` | `npm install && npx playwright install chromium && npm run test:e2e` | Fluxo completo no navegador, temas, perfis, celular (360 px) |
| Ponta a ponta no Docker  | `frontend/` | `E2E_BASE_URL=http://localhost:8080 npm run test:e2e`         | Os mesmos testes contra a stack em contêineres                   |

`npm run test:e2e` sobe sozinho um backend de teste (SQLite temporário) e o servidor de desenvolvimento, então
precisa das dependências Python do backend instaladas.

---

## 4. Estrutura do projeto

```
mybar/
├── docker-compose.yml       # db + backend + frontend
├── .env.example             # configuração do Compose
├── docs/                    # ERS 2.0 e Documento de Arquitetura 1.0 (HTML)
├── backend/                 # API FastAPI (ver backend/README.md)
│   ├── app/{api,core,domain,models,repositories,schemas,services}
│   ├── alembic/             # migrações (SQLite, PostgreSQL, MySQL)
│   ├── scripts/             # iniciar.sh, seed.py, servidor_e2e.py
│   ├── tests/               # unit, integration, arquitetura
│   └── Dockerfile
└── frontend/                # HTML/CSS/JS + Bootstrap (ver frontend/README.md)
    ├── index.html, pages/   # telas T01–T10
    ├── assets/{css,js}      # núcleo JS e scripts por página
    ├── vendor/              # Bootstrap e Bootstrap Icons (sem CDN)
    ├── tests/{unit,e2e}
    ├── nginx.conf
    └── Dockerfile
```

## 5. Simplificações deste protótipo

O protótipo segue a arquitetura, com estas diferenças registradas:

- **HTTP na porta 8080.** O TLS com certificado interno (Arquitetura, seção 12.3) fica para a implantação real;
  por isso `MYBAR_COOKIE_SECURE=false` por padrão.
- **Usuários sem convite por e-mail.** O Administrador define senha e PIN iniciais; o envio de convite fica para a
  produção.
- **Backup.** Os comandos estão na seção 1.6; o *timer* horário automático da arquitetura não está configurado.
- **Integrações fora do escopo.** NFC-e e maquininha também ficam de fora da ERS 2.0.
