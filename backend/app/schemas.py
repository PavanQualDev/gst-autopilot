from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator


def strong_password(value: str) -> str:
    if len(value) < 10 or not any(char.isalpha() for char in value) or not any(char.isdigit() for char in value):
        raise ValueError("Use at least 10 characters with a letter and a digit.")
    return value


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    password: str
    account_type: Literal["company", "ca_firm"]
    organization_name: str = Field(min_length=2, max_length=255)
    trade_name: str | None = None
    pan: str | None = None
    constitution: str | None = None
    phone: str | None = None
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    state_code: str | None = None
    pincode: str | None = None
    gstin: str | None = None
    registration_type: str | None = None

    @field_validator("password")
    @classmethod
    def password_strength(cls, value: str) -> str:
        return strong_password(value)

    @model_validator(mode="after")
    def company_needs_address(self):
        if self.account_type == "company":
            missing = [
                name
                for name in ("address_line1", "city", "state_code", "pincode")
                if not getattr(self, name)
            ]
            if missing:
                raise ValueError(f"Company registration needs {', '.join(missing)}.")
        return self


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenRequest(BaseModel):
    token: str = Field(min_length=10)


class PasswordResetRequest(BaseModel):
    token: str = Field(min_length=10)
    password: str

    @field_validator("password")
    @classmethod
    def password_strength(cls, value: str) -> str:
        return strong_password(value)


class EmailRequest(BaseModel):
    email: EmailStr


class InviteAcceptRequest(BaseModel):
    token: str = Field(min_length=10)
    password: str
    full_name: str | None = None

    @field_validator("password")
    @classmethod
    def password_strength(cls, value: str) -> str:
        return strong_password(value)


class MfaCodeRequest(BaseModel):
    code: str = Field(min_length=6, max_length=8)


class MfaVerifyRequest(BaseModel):
    mfa_token: str
    code: str = Field(min_length=6, max_length=8)


class MfaDisableRequest(BaseModel):
    password: str
    code: str = Field(min_length=6, max_length=8)


class ProfileUpdate(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)


class SwitchTenantRequest(BaseModel):
    tenant_id: UUID


class ActiveTenant(BaseModel):
    tenant_id: UUID
    name: str
    kind: str
    role: str
    via: str


class MeResponse(BaseModel):
    id: UUID
    email: EmailStr
    full_name: str
    mfa_enabled: bool
    email_verified: bool
    active_tenant: ActiveTenant


class LoginResponse(BaseModel):
    mfa_required: bool
    mfa_token: str | None = None
    access_token: str | None = None
    token_type: str | None = None
    user: MeResponse | None = None


class RegisterResponse(BaseModel):
    user_id: UUID
    tenant_id: UUID
    company_id: UUID | None = None
    email: EmailStr
    verification_required: bool
    dev_token: str | None = None


class MessageResponse(BaseModel):
    message: str
    dev_token: str | None = None


class MfaSetupResponse(BaseModel):
    secret: str
    otpauth_uri: str


class Page(BaseModel):
    total: int
    limit: int
    offset: int


class CompanyIn(BaseModel):
    legal_name: str = Field(min_length=2, max_length=255)
    trade_name: str | None = None
    pan: str | None = None
    constitution: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    address_line1: str = Field(min_length=2, max_length=255)
    address_line2: str | None = None
    city: str = Field(min_length=2, max_length=120)
    state_code: str = Field(min_length=2, max_length=2)
    pincode: str = Field(min_length=6, max_length=6)
    gstin: str | None = None
    registration_type: str | None = None


class CompanyPatch(BaseModel):
    legal_name: str | None = Field(default=None, min_length=2, max_length=255)
    trade_name: str | None = None
    pan: str | None = None
    constitution: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    state_code: str | None = None
    pincode: str | None = None


class CompanyOut(BaseModel):
    id: UUID
    tenant_id: UUID
    legal_name: str
    trade_name: str | None
    pan: str | None
    constitution: str | None
    email: str | None
    phone: str | None
    address_line1: str
    address_line2: str | None
    city: str
    state_code: str
    state_name: str | None
    pincode: str
    gst_registration_count: int


class CompanyPage(Page):
    items: list[CompanyOut]


class GstIn(BaseModel):
    gstin: str = Field(min_length=15, max_length=15)
    legal_name: str = Field(min_length=2, max_length=255)
    trade_name: str | None = None
    registration_type: str
    address_line1: str | None = None
    city: str | None = None
    pincode: str | None = None


class GstPatch(BaseModel):
    legal_name: str | None = None
    trade_name: str | None = None
    registration_type: str | None = None
    address_line1: str | None = None
    city: str | None = None
    pincode: str | None = None


class GstOut(BaseModel):
    id: UUID
    company_id: UUID
    tenant_id: UUID
    gstin: str
    legal_name: str
    trade_name: str | None
    state_code: str
    state_name: str | None
    registration_type: str
    status: str
    verification_status: str
    verification_source: str | None
    address_line1: str | None
    city: str | None
    pincode: str | None


class GstPage(Page):
    items: list[GstOut]


class SignatoryIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    designation: str | None = None
    pan: str | None = None
    email: EmailStr | None = None
    din: str | None = None


class SignatoryOut(BaseModel):
    id: UUID
    gst_registration_id: UUID
    name: str
    designation: str | None
    pan: str | None
    email: str | None
    din: str | None


class DocumentOut(BaseModel):
    id: UUID
    gst_registration_id: UUID | None
    kind: str
    original_filename: str
    content_type: str
    size_bytes: int
    sha256: str
    scan_status: str
    created_at: datetime


class FinancialYearIn(BaseModel):
    start_year: int


class FinancialYearOut(BaseModel):
    id: UUID
    company_id: UUID
    label: str
    start_date: date
    end_date: date


class InviteIn(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=200)
    role: str


class MembershipOut(BaseModel):
    membership_id: UUID
    user_id: UUID
    email: EmailStr
    full_name: str
    role: str
    status: str
    dev_token: str | None = None


class MembershipPatch(BaseModel):
    role: str | None = None
    status: str | None = None

    @model_validator(mode="after")
    def at_least_one(self):
        if self.role is None and self.status is None:
            raise ValueError("Provide a role or a status.")
        return self


class AssignmentIn(BaseModel):
    user_id: UUID
    role: str


class AssignmentOut(BaseModel):
    id: UUID
    user_id: UUID
    email: EmailStr
    full_name: str
    role: str


class GstinCheck(BaseModel):
    gstin: str


class GstinCheckResult(BaseModel):
    gstin: str
    format_valid: bool
    checksum_valid: bool
    state_code: str | None
    state_name: str | None
    pan: str | None
    registration_active: None
    problems: list[str]
    message: str


class StateOut(BaseModel):
    code: str
    name: str


class ModuleOut(BaseModel):
    key: str
    name: str
    phase: int
    status: str


class MetricBlock(BaseModel):
    available: bool
    phase: int
    reason: str


class ActivityOut(BaseModel):
    id: UUID
    action: str
    entity_type: str
    entity_id: str | None
    created_at: datetime


class StateCount(BaseModel):
    state_code: str
    state_name: str
    count: int


class DashboardOut(BaseModel):
    context: str
    active_tenant_name: str
    company_count: int
    gst_registration_count: int
    unverified_gstin_count: int
    financial_year: str | None
    period_from: date | None
    period_to: date | None
    registrations_by_state: list[StateCount]
    metrics: dict[str, MetricBlock]
    recent_activity: list[ActivityOut]


class AuditOut(BaseModel):
    id: UUID
    tenant_id: UUID | None
    actor_user_id: UUID | None
    action: str
    entity_type: str
    entity_id: str | None
    details: dict
    ip_address: str | None
    created_at: datetime


class AuditPage(Page):
    items: list[AuditOut]
