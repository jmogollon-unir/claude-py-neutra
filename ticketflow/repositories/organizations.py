from sqlalchemy import select
from sqlalchemy.orm import Session

from ticketflow.models import Organization


class OrganizationRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, organization_id: int) -> Organization | None:
        return self._session.get(Organization, organization_id)

    def get_by_name(self, name: str) -> Organization | None:
        return self._session.scalar(select(Organization).where(Organization.name_key == name.casefold()))

    def list_all(self) -> list[Organization]:
        return list(self._session.scalars(select(Organization).order_by(Organization.name_key)))

    def add(self, organization: Organization) -> None:
        self._session.add(organization)
