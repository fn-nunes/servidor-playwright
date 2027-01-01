# Servidor Playwright

API em Python/FastAPI que abre páginas com Chromium (Playwright) e devolve o HTML renderizado, inclusive conteúdo criado por JavaScript.

## Endpoints

- `GET /` - informações básicas.
- `GET /health` - verificação de saúde.
- `POST /baixar` - abre uma URL e devolve HTML, título, URL final e status HTTP.
- `GET /docs` - documentação interativa.

## Exemplo

```bash
curl -X POST 'https://SEU-SERVICO.onrender.com/baixar' \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: SUA_CHAVE' \
  -d '{"url":"https://example.com","wait_until":"domcontentloaded"}'
```

`X-API-Key` só é exigido quando `API_KEY` estiver configurada no Render. Recomenda-se configurar uma chave longa e aleatória antes de expor o serviço. Sem essa variável, a API fica sem autenticação.

`wait_until` aceita `commit`, `domcontentloaded`, `load` ou `networkidle`. O padrão é `domcontentloaded`. O tempo máximo de navegação é 30 segundos e o HTML tem limite de 3 milhões de caracteres.

## Deploy no Render

O arquivo `render.yaml` define um Web Service Docker no plano Free. No Render, crie um Blueprint apontando para este repositório e revise o plano antes de aplicar.

## Segurança

A API aceita apenas HTTP/HTTPS, bloqueia endereços locais/privados e restringe portas às portas padrão. Requisições de recursos da página também passam pela validação. Configure uma `API_KEY` forte para proteger o endpoint público.
