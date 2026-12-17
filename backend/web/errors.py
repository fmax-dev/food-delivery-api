from fastapi import FastAPI, Request
from fastapi.exception_handlers import (
    http_exception_handler,
    request_validation_exception_handler,
)
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.web.template import templates


def _is_api_request(request: Request) -> bool:
    path = request.url.path
    return path == "/api" or path.startswith("/api/")


def register_error_pages(app: FastAPI) -> None:
    """Show errors on the website as HTML pages while the /api routes keep returning JSON."""

    # Starlette's HTTPException is the parent of FastAPI's, so this one handler
    # also covers unknown URLs and wrong HTTP methods, not just our own raises.
    @app.exception_handler(StarletteHTTPException)
    async def http_error_page(request: Request, exc: StarletteHTTPException):
        if _is_api_request(request):
            return await http_exception_handler(request, exc)

        return templates.TemplateResponse(
            request,
            "error.html",
            {"status_code": exc.status_code, "message": exc.detail},
            status_code=exc.status_code,
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_page(request: Request, exc: RequestValidationError):
        if _is_api_request(request):
            return await request_validation_exception_handler(request, exc)

        return templates.TemplateResponse(
            request,
            "error.html",
            {"status_code": 422, "message": "That request doesn't look right."},
            status_code=422,
        )
