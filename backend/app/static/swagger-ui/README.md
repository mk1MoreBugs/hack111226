# Swagger UI (vendored)

Upstream: <https://unpkg.com/swagger-ui-dist@5/> (package `swagger-ui-dist`, v5.36.0), license Apache-2.0.

Vendored instead of pinning a CDN URL in `app/core/swagger_ui.py`, because the demo
stand-up runs on networks where `cdn.jsdelivr.net` is unreachable — the default
FastAPI docs page rendered blank there.

Files:

- `swagger-ui-bundle.js` — `SwaggerUIBundle` (+ `swagger-ui-bundle.js.LICENSE.txt`)
- `swagger-ui.css`

Refresh with:

```sh
curl -sLO https://unpkg.com/swagger-ui-dist@5/swagger-ui-bundle.js
curl -sLO https://unpkg.com/swagger-ui-dist@5/swagger-ui-bundle.js.LICENSE.txt
curl -sLO https://unpkg.com/swagger-ui-dist@5/swagger-ui.css
```
