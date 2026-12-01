from flask import jsonify
from werkzeug.exceptions import HTTPException


def error_response(code, message, status, details=None):
    error = {"code": code, "message": message}
    if details is not None:
        error["details"] = details
    return jsonify({"error": error}), status


def register_error_handlers(app):
    @app.errorhandler(400)
    def bad_request(_error):
        return error_response(
            "validation_error",
            "La solicitud está mal formada.",
            400,
        )

    @app.errorhandler(404)
    def not_found(_error):
        return error_response(
            "not_found",
            "El recurso solicitado no existe.",
            404,
        )

    @app.errorhandler(405)
    def method_not_allowed(_error):
        return error_response(
            "method_not_allowed",
            "Método no permitido para este endpoint.",
            405,
        )

    @app.errorhandler(HTTPException)
    def handle_http_exception(error):
        return error_response(
            "http_error",
            error.description,
            error.code,
        )

    @app.errorhandler(Exception)
    def handle_unexpected_exception(error):
        app.logger.exception("Error no controlado en la API")
        return error_response(
            "internal_error",
            "Ocurrió un error interno del servidor.",
            500,
        )
