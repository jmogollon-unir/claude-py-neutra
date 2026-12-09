"""Role names shown to users."""

from ticketflow.models import Role

ROLE_LABELS = {
    Role.ADMIN: "Administrador global",
    Role.ORG_ADMIN: "Administrador de organización",
    Role.AGENT: "Agente de soporte",
    Role.CLIENT: "Cliente",
}
