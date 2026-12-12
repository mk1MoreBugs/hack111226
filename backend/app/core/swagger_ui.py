"""Self-hosted Swagger UI page for the API docs.

FastAPI's default docs page pulls Swagger UI from `cdn.jsdelivr.net`; on demo
networks that host is unreachable, so the page renders blank. Assets are
vendored under `app/static/swagger-ui` (see the README there) and served from
this API instead.
"""

STATIC_URL = "/static"
_ASSETS_URL = f"{STATIC_URL}/swagger-ui"

SWAGGER_UI_HTML = """<!DOCTYPE html>
<html lang="ru">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>{title} — API docs</title>
    <link rel="icon" type="image/svg+xml" href="{static_url}/favicon.svg" />
    <link rel="stylesheet" href="{assets_url}/swagger-ui.css" />
  </head>
  <body>
    <div id="swagger-ui"></div>
    <script src="{assets_url}/swagger-ui-bundle.js"></script>
    <script>
      window.ui = SwaggerUIBundle({{
        url: "{openapi_url}",
        dom_id: "#swagger-ui",
        layout: "BaseLayout",
        deepLinking: true,
        filter: true,
        displayRequestDuration: true,
        persistAuthorization: true,
        tryItOutEnabled: true,
        showExtensions: true,
        showCommonExtensions: true,
        presets: [SwaggerUIBundle.presets.apis],
      }});
    </script>
  </body>
</html>
"""


def render_swagger_ui(*, title: str, openapi_url: str) -> str:
    """Return the docs page pointing at this API's own OpenAPI document."""
    return SWAGGER_UI_HTML.format(
        title=title,
        static_url=STATIC_URL,
        assets_url=_ASSETS_URL,
        openapi_url=openapi_url,
    )
