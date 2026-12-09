"""Domain errors raised by services. The message is shown to the end user."""


class DomainError(Exception):
    status_code = 400
    message = "No se ha podido completar la operación."

    def __init__(self) -> None:
        super().__init__(self.message)


class EmailAlreadyRegistered(DomainError):
    status_code = 409
    message = "Ya existe una cuenta con ese correo."


class InvalidCredentials(DomainError):
    status_code = 401
    message = "Correo o contraseña incorrectos."


class NotAuthenticated(DomainError):
    status_code = 401
    message = "Tu sesión no es válida o ha caducado."


class InvalidResetCode(DomainError):
    status_code = 400
    message = "El código no es válido o ha caducado. Solicita uno nuevo."
