# MyBar — Frontend

Aplicação de várias páginas em **HTML, CSS e JavaScript** (módulos ES nativos) com **Bootstrap 5.3** e
**Bootstrap Icons**, **sem etapa de build** e **sem CDN**: as bibliotecas ficam em `vendor/`, porque o
servidor local pode não ter internet (ADR-02). Em produção é servida pelo **Nginx**, que também repassa `/api`
para o backend na mesma origem, sem CORS.

## Telas

| Página                    | Tela (ERS) | Perfis               | Caso de uso |
|---------------------------|------------|----------------------|-------------|
| `index.html`              | Login      | todos                | UC11        |
| `pages/contas.html`       | T01, T02   | Garçom, Admin        | UC01        |
| `pages/conta.html?id=`    | T03        | Garçom, Admin        | UC02        |
| `pages/fechamento.html?id=` | T04      | Garçom, Admin        | UC03        |
| `pages/cozinha.html`      | T05        | Cozinha, Admin       | UC04        |
| `pages/balcao.html`       | T06        | Balcão, Admin        | UC05        |
| `pages/cardapio.html`     | T07        | Admin                | UC06        |
| `pages/tipos.html`        | T08        | Admin                | UC07        |
| `pages/usuarios.html`     | T09        | Admin                | UC08        |
| `pages/configuracao.html` | T10        | Admin                | UC09        |
| `pages/relatorio.html`    | —          | Admin                | UC10        |
| `pages/auditoria.html`    | —          | Admin                | RF-24       |

Cada página tem um script próprio em `assets/js/pages/`. O que é comum fica no núcleo:

| Módulo (`assets/js/core/`) | Responsabilidade                                                                       |
|----------------------------|----------------------------------------------------------------------------------------|
| `api.js`                   | `fetch` com Bearer, renovação única e compartilhada no 401, erros `problem+json` → `ErroApi` |
| `auth.js`                  | Login, logout, guarda de página por perfil, logout após 30 min sem uso (exceto painéis) |
| `layout.js`                | Barra de navegação por perfil, situação do expediente, seletor de tema, menu do usuário |
| `autorizacao.js`           | Modais de **PIN** (SF01 → `X-Operation-Token`) e de **Administrador** (SF02 → `X-Elevation-Token`) |
| `tema.js` + `theme-init.js`| Tema claro, escuro ou automático com `data-bs-theme`, aplicado antes do CSS (sem piscar) |
| `dom.js`                   | `el()` para criar elementos com segurança, modais, toasts, confirmação, download        |
| `format.js`                | Moeda (centavos ↔ R$), CPF, celular, datas no fuso do estabelecimento, rótulos          |
| `poll.js`                  | Atualização a cada 3 s nas filas, com pausa quando a aba está oculta (ADR-08)           |

## Convenções

- **Sessão:** o access token fica só em memória. O refresh fica em cookie HttpOnly que o JavaScript não lê.
  Cada página recarregada renova a sessão via `/auth/refresh`.
- **Sem HTML vindo de dados:** todo texto entra por `textContent` (`el()`), nunca `innerHTML` (risco R4). O Nginx
  aplica CSP `script-src 'self'`; não há scripts nem estilos inline.
- **Dinheiro em centavos:** a API trabalha com inteiros. A conversão para "R$ 1.234,56" acontece só na tela
  (`moeda`, `centavosDeTexto`).
- **Acessibilidade:** rótulos em todos os campos, foco visível, `aria-live` nas atualizações automáticas, contraste
  conferido nos dois temas.
- **Cores do MyBar:** variáveis em `assets/css/app.css` para os dois temas (`--mybar-acento`, `.btn-mybar`).

## Executar

```bash
npm run dev     # http://localhost:5173 → proxy de /api para http://127.0.0.1:8000 (sem dependências)
PORT=8080 BACKEND_URL=http://127.0.0.1:8001 npm run dev    # outra porta ou outro backend
```

`scripts/dev-server.mjs` é um servidor Node sem dependências que reproduz o Nginx: arquivos estáticos mais proxy
de `/api`.

### Docker

```bash
docker build -t mybar-frontend .     # Nginx 1.27 + arquivos estáticos + nginx.conf
```

O `nginx.conf` espera o backend com o nome `backend:8000`, que é o nome do serviço no `docker-compose.yml`.

## Testes

```bash
npm test                         # 14 testes unitários (node --test), sem instalar nada
npm install                      # uma vez: instala o @playwright/test
npx playwright install chromium  # uma vez: baixa o navegador
npm run test:e2e                 # 16 testes ponta a ponta
```

- **Unitários** (`tests/unit/`): `format.test.js` (moeda, CPF, celular, datas, pontos-base) e `api.test.js`
  (Bearer, 401 → renovação → repetição, renovação única para chamadas simultâneas, `ErroApi`), com `fetch` simulado.
- **Ponta a ponta** (`tests/e2e/`): login e perfis, sessão via cookie HttpOnly, tema, **atendimento completo**
  (garçom → cozinha → balcão → fechamento com troco), estorno com Administrador, PIN errado, cadastro no cardápio,
  relatório e CSV, auditoria, configuração, e telas a 360 px (projeto *smartphone*).

Por padrão o Playwright sobe um **backend de teste** (`../backend/scripts/servidor_e2e.py`, SQLite temporário e
dados de demonstração) na porta 8001 e o servidor de desenvolvimento na 5174. Por isso as dependências Python do
backend precisam estar instaladas.

| Variável                    | Uso                                                                  |
|-----------------------------|----------------------------------------------------------------------|
| `E2E_BASE_URL`              | Testar uma stack já rodando, ex.: `http://localhost:8080` (Docker)   |
| `PLAYWRIGHT_CHROMIUM_PATH`  | Usar um Chrome/Chromium já instalado em vez do baixado               |
| `E2E_PYTHON`                | Executável Python do backend de teste (padrão `python3`/`python`)    |
