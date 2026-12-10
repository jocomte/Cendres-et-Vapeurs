"""En-têtes de sécurité ajoutés à toutes les réponses de l'API.

- nosniff : le navigateur ne devine pas le type d'un fichier (une réponse JSON ne devient jamais un script) ;
- frame-ancestors 'none' + X-Frame-Options : aucune page ne peut afficher l'API dans un cadre (clickjacking) ;
- CSP stricte : une réponse de l'API n'a le droit de charger aucun script. Les factures HTML gardent leurs
  styles en ligne et leurs images data: ;
- no-store : jetons, factures et données personnelles ne restent pas dans le cache du navigateur ;
- no-referrer : les adresses de l'API ne fuitent pas vers d'autres sites.

La documentation interactive (/docs, /redoc) charge Swagger depuis un CDN : elle garde sa propre politique.
"""
from starlette.requests import Request

API_CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
DOCS_PATHS = ("/docs", "/redoc")

BASE_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}


async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    for name, value in BASE_HEADERS.items():
        response.headers.setdefault(name, value)
    if not request.url.path.startswith(DOCS_PATHS):
        response.headers.setdefault("Content-Security-Policy", API_CSP)
    if request.url.path.startswith("/api"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response
