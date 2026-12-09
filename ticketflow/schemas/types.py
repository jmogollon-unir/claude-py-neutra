from typing import Annotated

from pydantic import AfterValidator, EmailStr, Field, StringConstraints

from ticketflow.models import Role

# Largest id SQLite can hold; anything bigger is a validation error instead of a crash.
MAX_ID = 2**63 - 1
RecordId = Annotated[int, Field(ge=1, le=MAX_ID)]
Email = Annotated[EmailStr, AfterValidator(str.lower)]
FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
NewPassword = Annotated[str, StringConstraints(min_length=8, max_length=128)]


def _reject_global_admin(role: Role) -> Role:
    if role == Role.ADMIN:
        raise ValueError("The global administrator role cannot be assigned inside an organization")
    return role


# Roles that can be given to the members of an organization.
AssignableRole = Annotated[Role, AfterValidator(_reject_global_admin)]
OrganizationName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
