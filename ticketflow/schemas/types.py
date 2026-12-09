from typing import Annotated

from pydantic import AfterValidator, EmailStr, StringConstraints

Email = Annotated[EmailStr, AfterValidator(str.lower)]
FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
NewPassword = Annotated[str, StringConstraints(min_length=8, max_length=128)]
