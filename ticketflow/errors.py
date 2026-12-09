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


class Forbidden(DomainError):
    status_code = 403
    message = "No tienes permiso para realizar esta acción."


class OrganizationNotFound(DomainError):
    status_code = 404
    message = "La organización no existe."


class UserNotFound(DomainError):
    status_code = 404
    message = "El usuario no existe en esta organización."


class OrganizationNameTaken(DomainError):
    status_code = 409
    message = "Ya existe una organización con ese nombre."


class OrganizationInactive(DomainError):
    status_code = 409
    message = "La organización está desactivada."


class EmailNotInvitable(DomainError):
    status_code = 409
    message = "No se puede invitar a ese correo: ya pertenece a una organización o no admite invitaciones."


class CannotModifySelf(DomainError):
    status_code = 409
    message = "No puedes cambiar tu propio rol ni desactivar tu propia cuenta."


class InvalidInvitation(DomainError):
    status_code = 400
    message = "La invitación no es válida o ha caducado. Pide que te envíen otra."
