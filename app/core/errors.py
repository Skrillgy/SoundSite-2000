"""The single place that defines the API error format:

{"error": {"code": "...", "message": "...", "details": {...}}}

"details" is always a JSON object: {} when there is nothing to add,
{"<field>": "<message>"} for validation errors.
"""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)

HTTP_ERROR_CODES = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}


class ApiError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        self.headers = headers


def unauthorized(message: str = "Требуется авторизация") -> ApiError:
    return ApiError(401, "UNAUTHORIZED", message, {"WWW-Authenticate": "Bearer"})


def invalid_credentials() -> ApiError:
    # One response for an unknown email and a wrong password: it must not reveal which one.
    return ApiError(
        401, "INVALID_CREDENTIALS", "Неверный email или пароль", {"WWW-Authenticate": "Bearer"}
    )


def error_response(
    status_code: int,
    code: str,
    message: str,
    details: dict[str, str] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message, "details": details or {}}},
        headers=headers,
    )


async def handle_api_error(_: Request, exc: ApiError) -> JSONResponse:
    return error_response(exc.status_code, exc.code, exc.message, headers=exc.headers)


async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    # Only the location and message are returned: "input" may contain the password.
    details: dict[str, str] = {}
    for error in exc.errors():
        field = ".".join(str(part) for part in error["loc"] if part != "body") or "body"
        # Several errors on one field are joined so none of them is lost.
        details[field] = f"{details[field]}; {error['msg']}" if field in details else error["msg"]
    return error_response(400, "VALIDATION_ERROR", "Некорректные данные запроса", details)


async def handle_http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    code = HTTP_ERROR_CODES.get(exc.status_code, "HTTP_ERROR")
    return error_response(exc.status_code, code, str(exc.detail), headers=exc.headers)


async def handle_unexpected_error(_: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled error", exc_info=exc)
    return error_response(500, "INTERNAL_ERROR", "Внутренняя ошибка сервера")


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, handle_api_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(StarletteHTTPException, handle_http_error)
    app.add_exception_handler(Exception, handle_unexpected_error)
