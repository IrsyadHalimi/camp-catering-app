from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=10)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class PermissionOut(BaseModel):
    id: str
    code: str
    description: str

    model_config = {"from_attributes": True}


class RoleOut(BaseModel):
    id: str
    code: str
    name: str
    description: Optional[str] = None
    is_system: bool = False
    permissions: List[PermissionOut] = []


class RoleCreate(BaseModel):
    code: str = Field(min_length=2, max_length=60)
    name: str = Field(min_length=2, max_length=120)
    description: Optional[str] = None
    permission_ids: List[str] = []


class RolePermissionsUpdate(BaseModel):
    permission_ids: List[str]


class UserRoleBrief(BaseModel):
    id: str
    code: str
    name: str


class UserOut(BaseModel):
    id: str
    employee_code: str
    full_name: str
    email: EmailStr
    phone: Optional[str] = None
    site_id: Optional[str] = None
    site_name: Optional[str] = None
    department_id: Optional[str] = None
    department_name: Optional[str] = None
    is_active: bool
    roles: List[UserRoleBrief] = []
    permissions: List[str] = []


class UserCreate(BaseModel):
    employee_code: str = Field(min_length=2, max_length=40)
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    phone: Optional[str] = None
    password: str = Field(min_length=6, max_length=128)
    site_id: Optional[str] = None
    department_id: Optional[str] = None
    role_ids: List[str] = []


class UserUpdate(BaseModel):
    employee_code: Optional[str] = Field(default=None, min_length=2, max_length=40)
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    password: Optional[str] = Field(default=None, min_length=6, max_length=128)
    site_id: Optional[str] = None
    department_id: Optional[str] = None
    is_active: Optional[bool] = None


class UserRolesUpdate(BaseModel):
    role_ids: List[str]
    scope_site_id: Optional[str] = None
