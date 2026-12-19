class AppError(Exception):
    status_code = 500
    default_message = "Внутренняя ошибка сервера"

    def __init__(self, message: str | None = None):
        self.message = message or self.default_message
        super().__init__(self.message)

class AuthRequiredError(AppError):
    status_code = 401
    default_message = "Требуется вход в аккаунт"

class AccessDeniedError(AppError):
    status_code = 403
    default_message = "У вас нет прав для этого действия"

class NotFoundError(AppError):
    status_code = 404
    default_message = "Объект не найден"