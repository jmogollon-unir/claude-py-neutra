"""Names shown to users."""

from ticketflow.models import AuditAction, Role, TicketPriority, TicketStatus

ROLE_LABELS = {
    Role.ADMIN: "Administrador global",
    Role.ORG_ADMIN: "Administrador de organización",
    Role.AGENT: "Agente de soporte",
    Role.CLIENT: "Cliente",
}
PRIORITY_LABELS = {
    TicketPriority.LOW: "Baja",
    TicketPriority.MEDIUM: "Media",
    TicketPriority.HIGH: "Alta",
    TicketPriority.URGENT: "Urgente",
}
STATUS_LABELS = {
    TicketStatus.OPEN: "Abierto",
    TicketStatus.IN_PROGRESS: "En progreso",
    TicketStatus.ON_HOLD: "En espera",
    TicketStatus.RESOLVED: "Resuelto",
    TicketStatus.CLOSED: "Cerrado",
}
AUDIT_ACTION_LABELS = {
    AuditAction.REGISTERED: "Registro de cuenta",
    AuditAction.LOGIN: "Inicio de sesión",
    AuditAction.LOGIN_FAILED: "Inicio de sesión fallido",
    AuditAction.LOGOUT: "Cierre de sesión",
    AuditAction.PASSWORD_RESET_REQUESTED: "Solicitud de recuperación",
    AuditAction.PASSWORD_RESET: "Cambio de contraseña",
    AuditAction.ORGANIZATION_CREATED: "Organización creada",
    AuditAction.ORGANIZATION_DEACTIVATED: "Organización desactivada",
    AuditAction.USER_INVITED: "Invitación enviada",
    AuditAction.INVITATION_ACCEPTED: "Invitación aceptada",
    AuditAction.ROLE_CHANGED: "Cambio de rol",
    AuditAction.USER_DEACTIVATED: "Usuario desactivado",
    AuditAction.USER_REACTIVATED: "Usuario reactivado",
    AuditAction.TICKET_CREATED: "Ticket creado",
    AuditAction.TICKET_UPDATED: "Ticket modificado",
    AuditAction.TICKET_DELETED: "Ticket eliminado",
    AuditAction.TICKETS_EXPORTED: "Exportación de tickets",
    AuditAction.REPORT_EXPORTED: "Exportación del resumen mensual",
}
