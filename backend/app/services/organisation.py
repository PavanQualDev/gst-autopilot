import hashlib
import uuid
from datetime import date, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.gst.calendar import financial_year_bounds
from app.gst.gstin import parse_gstin, validate_pan
from app.gst.permissions import Role
from app.gst.states import state_name
from app.models.base import utcnow
from app.models.organisation import (
    AuthorisedSignatory,
    CaFirm,
    Company,
    Engagement,
    FinancialYear,
    GstRegistration,
    StoredDocument,
    Tenant,
)
from app.services.access import Access, visible_company_tenant_ids
from app.services.audit import record
from app.services.storage import get_scanner, get_storage

REGISTRATION_TYPES = {
    "regular",
    "composition",
    "casual",
    "sez_unit",
    "sez_developer",
    "isd",
    "tds",
    "tcs",
    "non_resident",
    "uin",
    "oidar",
}
CONSTITUTIONS = {
    "proprietorship",
    "partnership",
    "llp",
    "private_limited",
    "public_limited",
    "huf",
    "trust",
    "society",
    "government",
    "other",
}
FILE_SIGNATURES = {
    "application/pdf": b"%PDF",
    "image/png": b"\x89PNG\r\n\x1a\n",
    "image/jpeg": b"\xff\xd8\xff",
}


def create_ca_firm(db: Session, *, name: str, contact_email: str | None, phone: str | None) -> Tenant:
    tenant = Tenant(kind="ca_firm", name=name.strip(), status="active")
    db.add(tenant)
    db.flush()
    db.add(CaFirm(tenant_id=tenant.id, contact_email=contact_email, phone=phone))
    return tenant


def create_company_tenant(
    db: Session,
    *,
    legal_name: str,
    trade_name: str | None,
    pan: str | None,
    constitution: str | None,
    email: str | None,
    phone: str | None,
    address_line1: str,
    address_line2: str | None,
    city: str,
    state_code: str,
    pincode: str,
    gstin: str | None = None,
    registration_type: str | None = None,
) -> tuple[Tenant, Company]:
    pan_value = _pan(pan)
    state = _state(state_code)
    pin = _pincode(pincode)
    if constitution and constitution not in CONSTITUTIONS:
        raise AppError("validation_error", "Business constitution is not recognised.", 422)
    tenant = Tenant(kind="company", name=legal_name.strip(), status="active")
    db.add(tenant)
    db.flush()
    company = Company(
        tenant_id=tenant.id,
        legal_name=legal_name.strip(),
        trade_name=_blank(trade_name),
        pan=pan_value,
        constitution=constitution,
        email=_blank(email),
        phone=_blank(phone),
        address_line1=address_line1.strip(),
        address_line2=_blank(address_line2),
        city=city.strip(),
        state_code=state,
        pincode=pin,
    )
    db.add(company)
    db.flush()
    _ensure_financial_years(db, company)
    if gstin:
        add_gst_registration(
            db,
            company,
            gstin=gstin,
            legal_name=company.legal_name,
            trade_name=company.trade_name,
            registration_type=registration_type or "regular",
            address_line1=company.address_line1,
            city=company.city,
            pincode=company.pincode,
            commit=False,
        )
    return tenant, company


def create_client_company(db: Session, access: Access, payload, ip: str | None) -> dict:
    _require_company_creator(access)
    _tenant, company = create_company_tenant(
        db,
        legal_name=payload.legal_name,
        trade_name=payload.trade_name,
        pan=payload.pan,
        constitution=payload.constitution,
        email=payload.email,
        phone=payload.phone,
        address_line1=payload.address_line1,
        address_line2=payload.address_line2,
        city=payload.city,
        state_code=payload.state_code,
        pincode=payload.pincode,
        gstin=payload.gstin,
        registration_type=payload.registration_type,
    )
    if access.tenant.kind == "ca_firm":
        db.add(
            Engagement(
                ca_firm_tenant_id=access.tenant.id,
                company_tenant_id=company.tenant_id,
                status="active",
            )
        )
        record(
            db,
            action="company.created",
            entity_type="company",
            tenant_id=access.tenant.id,
            actor_user_id=access.user.id,
            entity_id=str(company.id),
            details={"legal_name": company.legal_name, "client_tenant_id": str(company.tenant_id)},
            ip_address=ip,
        )
    record(
        db,
        action="company.created",
        entity_type="company",
        tenant_id=company.tenant_id,
        actor_user_id=access.user.id,
        entity_id=str(company.id),
        details={"legal_name": company.legal_name},
        ip_address=ip,
    )
    db.commit()
    db.refresh(company)
    return company_dict(db, company)


def list_companies(db: Session, access: Access, *, q: str | None, limit: int, offset: int) -> dict:
    statement = select(Company).where(Company.deleted_at.is_(None))
    scope = visible_company_tenant_ids(db, access)
    if scope is not None:
        statement = statement.where(Company.tenant_id.in_(scope or [uuid.UUID(int=0)]))
    if q:
        like = f"%{q.strip()}%"
        gstin_match = (
            select(GstRegistration.id)
            .where(
                GstRegistration.company_id == Company.id,
                GstRegistration.deleted_at.is_(None),
                GstRegistration.gstin.ilike(like),
            )
            .exists()
        )
        statement = statement.where(
            or_(
                Company.legal_name.ilike(like),
                Company.trade_name.ilike(like),
                Company.pan.ilike(like),
                gstin_match,
            )
        )
    total = db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    rows = db.scalars(statement.order_by(Company.legal_name.asc()).limit(limit).offset(offset)).all()
    return {
        "items": [company_dict(db, row) for row in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


def get_company_or_404(db: Session, access: Access, company_id: uuid.UUID) -> Company:
    company = db.get(Company, company_id)
    if company is None or company.deleted_at is not None or not _tenant_in_scope(db, access, company.tenant_id):
        raise AppError("not_found", "Company not found.", 404)
    return company


def get_company(db: Session, access: Access, company_id: uuid.UUID) -> dict:
    return company_dict(db, get_company_or_404(db, access, company_id))


def update_company(db: Session, access: Access, company_id: uuid.UUID, payload, ip: str | None) -> dict:
    company = get_company_or_404(db, access, company_id)
    data = payload.model_dump(exclude_unset=True)
    if "pan" in data:
        data["pan"] = _pan(data["pan"])
        _assert_pan_matches_gstins(db, company, data["pan"])
    if "state_code" in data and data["state_code"] is not None:
        data["state_code"] = _state(data["state_code"])
    if "pincode" in data and data["pincode"] is not None:
        data["pincode"] = _pincode(data["pincode"])
    if "constitution" in data and data["constitution"] is not None and data["constitution"] not in CONSTITUTIONS:
        raise AppError("validation_error", "Business constitution is not recognised.", 422)
    for key, value in data.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(company, key, value)
    if "legal_name" in data:
        tenant = db.get(Tenant, company.tenant_id)
        if tenant is not None:
            tenant.name = company.legal_name
    record(
        db,
        action="company.updated",
        entity_type="company",
        tenant_id=company.tenant_id,
        actor_user_id=access.user.id,
        entity_id=str(company.id),
        details={"fields": sorted(data.keys())},
        ip_address=ip,
    )
    db.commit()
    db.refresh(company)
    return company_dict(db, company)


def delete_company(db: Session, access: Access, company_id: uuid.UUID, ip: str | None) -> None:
    company = get_company_or_404(db, access, company_id)
    now = utcnow()
    company.deleted_at = now
    tenant = db.get(Tenant, company.tenant_id)
    if tenant is not None:
        tenant.deleted_at = now
        tenant.status = "suspended"
    engagements = db.scalars(select(Engagement).where(Engagement.company_tenant_id == company.tenant_id)).all()
    for engagement in engagements:
        engagement.status = "revoked"
    record(
        db,
        action="company.deleted",
        entity_type="company",
        tenant_id=company.tenant_id,
        actor_user_id=access.user.id,
        entity_id=str(company.id),
        ip_address=ip,
    )
    db.commit()


def list_gst_registrations(
    db: Session, access: Access, *, company_id: uuid.UUID | None, limit: int, offset: int
) -> dict:
    statement = select(GstRegistration).where(GstRegistration.deleted_at.is_(None))
    if company_id is not None:
        company = get_company_or_404(db, access, company_id)
        statement = statement.where(GstRegistration.company_id == company.id)
    else:
        scope = visible_company_tenant_ids(db, access)
        if scope is not None:
            statement = statement.where(GstRegistration.tenant_id.in_(scope or [uuid.UUID(int=0)]))
    total = db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    rows = db.scalars(statement.order_by(GstRegistration.gstin.asc()).limit(limit).offset(offset)).all()
    return {
        "items": [gst_dict(row) for row in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


def create_gst_registration(db: Session, access: Access, company_id: uuid.UUID, payload, ip: str | None) -> dict:
    company = get_company_or_404(db, access, company_id)
    registration = add_gst_registration(
        db,
        company,
        gstin=payload.gstin,
        legal_name=payload.legal_name,
        trade_name=payload.trade_name,
        registration_type=payload.registration_type,
        address_line1=payload.address_line1,
        city=payload.city,
        pincode=payload.pincode,
        commit=False,
    )
    record(
        db,
        action="gstin.created",
        entity_type="gst_registration",
        tenant_id=company.tenant_id,
        actor_user_id=access.user.id,
        entity_id=str(registration.id),
        details={"gstin": registration.gstin, "verification_status": registration.verification_status},
        ip_address=ip,
    )
    db.commit()
    db.refresh(registration)
    return gst_dict(registration)


def add_gst_registration(
    db: Session,
    company: Company,
    *,
    gstin: str,
    legal_name: str,
    trade_name: str | None,
    registration_type: str,
    address_line1: str | None,
    city: str | None,
    pincode: str | None,
    commit: bool,
) -> GstRegistration:
    parsed = parse_gstin(gstin)
    if not parsed.ok:
        raise AppError("gstin_invalid", " ".join(parsed.problems), 422)
    if company.pan and parsed.pan and company.pan != parsed.pan:
        raise AppError("gstin_invalid", "GSTIN PAN does not match the company PAN.", 422)
    if registration_type not in REGISTRATION_TYPES:
        raise AppError("validation_error", "Registration type is not recognised.", 422)
    duplicate = db.scalar(
        select(GstRegistration).where(GstRegistration.gstin == parsed.gstin, GstRegistration.deleted_at.is_(None))
    )
    if duplicate is not None:
        raise AppError("conflict", "This GSTIN is already on the platform.", 409)
    if company.pan is None and parsed.pan:
        company.pan = parsed.pan
    registration = GstRegistration(
        tenant_id=company.tenant_id,
        company_id=company.id,
        gstin=parsed.gstin,
        legal_name=legal_name.strip(),
        trade_name=_blank(trade_name),
        state_code=parsed.state_code or "",
        registration_type=registration_type,
        status="unknown",
        verification_status="unverified",
        address_line1=_blank(address_line1),
        city=_blank(city),
        pincode=_pincode(pincode) if pincode else None,
    )
    db.add(registration)
    if commit:
        db.commit()
        db.refresh(registration)
    else:
        db.flush()
    return registration


def update_gst_registration(db: Session, access: Access, registration_id: uuid.UUID, payload, ip: str | None) -> dict:
    registration = _registration_or_404(db, access, registration_id)
    data = payload.model_dump(exclude_unset=True)
    if "registration_type" in data and data["registration_type"] not in REGISTRATION_TYPES:
        raise AppError("validation_error", "Registration type is not recognised.", 422)
    if "pincode" in data and data["pincode"]:
        data["pincode"] = _pincode(data["pincode"])
    for key, value in data.items():
        setattr(registration, key, value.strip() if isinstance(value, str) else value)
    record(
        db,
        action="gstin.updated",
        entity_type="gst_registration",
        tenant_id=registration.tenant_id,
        actor_user_id=access.user.id,
        entity_id=str(registration.id),
        details={"fields": sorted(data.keys())},
        ip_address=ip,
    )
    db.commit()
    db.refresh(registration)
    return gst_dict(registration)


def delete_gst_registration(db: Session, access: Access, registration_id: uuid.UUID, ip: str | None) -> None:
    registration = _registration_or_404(db, access, registration_id)
    registration.deleted_at = utcnow()
    record(
        db,
        action="gstin.deleted",
        entity_type="gst_registration",
        tenant_id=registration.tenant_id,
        actor_user_id=access.user.id,
        entity_id=str(registration.id),
        details={"gstin": registration.gstin},
        ip_address=ip,
    )
    db.commit()


def list_signatories(db: Session, access: Access, registration_id: uuid.UUID) -> list[dict]:
    registration = _registration_or_404(db, access, registration_id)
    rows = db.scalars(
        select(AuthorisedSignatory).where(
            AuthorisedSignatory.gst_registration_id == registration.id,
            AuthorisedSignatory.deleted_at.is_(None),
        )
    ).all()
    return [signatory_dict(row) for row in rows]


def add_signatory(db: Session, access: Access, registration_id: uuid.UUID, payload, ip: str | None) -> dict:
    registration = _registration_or_404(db, access, registration_id)
    try:
        pan = validate_pan(payload.pan)
    except ValueError as exc:
        raise AppError("validation_error", str(exc), 422) from exc
    signatory = AuthorisedSignatory(
        tenant_id=registration.tenant_id,
        gst_registration_id=registration.id,
        name=payload.name.strip(),
        designation=_blank(payload.designation),
        pan=pan,
        email=_blank(payload.email),
        din=_blank(payload.din),
    )
    db.add(signatory)
    db.flush()
    record(
        db,
        action="signatory.created",
        entity_type="authorised_signatory",
        tenant_id=registration.tenant_id,
        actor_user_id=access.user.id,
        entity_id=str(signatory.id),
        ip_address=ip,
    )
    db.commit()
    db.refresh(signatory)
    return signatory_dict(signatory)


def delete_signatory(db: Session, access: Access, signatory_id: uuid.UUID, ip: str | None) -> None:
    signatory = db.get(AuthorisedSignatory, signatory_id)
    if signatory is None or signatory.deleted_at is not None or not _tenant_in_scope(db, access, signatory.tenant_id):
        raise AppError("not_found", "Signatory not found.", 404)
    signatory.deleted_at = utcnow()
    record(
        db,
        action="signatory.deleted",
        entity_type="authorised_signatory",
        tenant_id=signatory.tenant_id,
        actor_user_id=access.user.id,
        entity_id=str(signatory.id),
        ip_address=ip,
    )
    db.commit()


def list_documents(db: Session, access: Access, registration_id: uuid.UUID) -> list[dict]:
    registration = _registration_or_404(db, access, registration_id)
    rows = db.scalars(
        select(StoredDocument)
        .where(StoredDocument.gst_registration_id == registration.id)
        .order_by(StoredDocument.created_at.desc())
    ).all()
    return [document_dict(row) for row in rows]


def store_certificate(
    db: Session,
    access: Access,
    registration_id: uuid.UUID,
    *,
    filename: str,
    content_type: str,
    data: bytes,
    ip: str | None,
) -> dict:
    registration = _registration_or_404(db, access, registration_id)
    settings = get_settings()
    if len(data) > settings.upload_max_bytes:
        raise AppError("payload_too_large", "Files must be 10 MB or smaller.", 413)
    signature = FILE_SIGNATURES.get(content_type)
    if signature is None or not data.startswith(signature):
        raise AppError("unsupported_file", "Upload a PDF, JPEG, or PNG.", 415)
    extension = {"application/pdf": ".pdf", "image/png": ".png", "image/jpeg": ".jpg"}[content_type]
    key = f"{registration.tenant_id}/{uuid.uuid4()}{extension}"
    scan_status = get_scanner().scan(data, filename)
    get_storage().save(key, data, content_type)
    document = StoredDocument(
        tenant_id=registration.tenant_id,
        company_id=registration.company_id,
        gst_registration_id=registration.id,
        kind="registration_certificate",
        original_filename=filename.rsplit("/", 1)[-1][:255] or "certificate",
        content_type=content_type,
        size_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        storage_key=key,
        scan_status=scan_status,
    )
    db.add(document)
    db.flush()
    record(
        db,
        action="document.uploaded",
        entity_type="stored_document",
        tenant_id=registration.tenant_id,
        actor_user_id=access.user.id,
        entity_id=str(document.id),
        details={"scan_status": scan_status, "content_type": content_type},
        ip_address=ip,
    )
    db.commit()
    db.refresh(document)
    return document_dict(document)


def read_document(db: Session, access: Access, document_id: uuid.UUID) -> tuple[StoredDocument, bytes]:
    document = db.get(StoredDocument, document_id)
    if document is None or not _tenant_in_scope(db, access, document.tenant_id):
        raise AppError("not_found", "Document not found.", 404)
    return document, get_storage().read(document.storage_key)


def list_financial_years(db: Session, access: Access, company_id: uuid.UUID) -> list[dict]:
    company = get_company_or_404(db, access, company_id)
    rows = db.scalars(
        select(FinancialYear)
        .where(FinancialYear.company_id == company.id)
        .order_by(FinancialYear.start_date.desc())
    ).all()
    return [year_dict(row) for row in rows]


def add_financial_year(db: Session, access: Access, company_id: uuid.UUID, start_year: int, ip: str | None) -> dict:
    company = get_company_or_404(db, access, company_id)
    if start_year < 2017 or start_year > date.today().year + 1:
        raise AppError("validation_error", "Financial year is outside the supported range.", 422)
    start = date(start_year, 4, 1)
    end = date(start_year + 1, 3, 31)
    label = f"{start_year}-{str(start_year + 1)[-2:]}"
    existing = db.scalar(
        select(FinancialYear).where(FinancialYear.company_id == company.id, FinancialYear.label == label)
    )
    if existing is not None:
        raise AppError("conflict", "That financial year already exists.", 409)
    year = FinancialYear(
        tenant_id=company.tenant_id,
        company_id=company.id,
        label=label,
        start_date=start,
        end_date=end,
    )
    db.add(year)
    db.flush()
    record(
        db,
        action="financial_year.created",
        entity_type="financial_year",
        tenant_id=company.tenant_id,
        actor_user_id=access.user.id,
        entity_id=str(year.id),
        details={"label": label},
        ip_address=ip,
    )
    db.commit()
    db.refresh(year)
    return year_dict(year)


def company_dict(db: Session, company: Company) -> dict:
    gst_count = db.scalar(
        select(func.count())
        .select_from(GstRegistration)
        .where(GstRegistration.company_id == company.id, GstRegistration.deleted_at.is_(None))
    )
    return {
        "id": company.id,
        "tenant_id": company.tenant_id,
        "legal_name": company.legal_name,
        "trade_name": company.trade_name,
        "pan": company.pan,
        "constitution": company.constitution,
        "email": company.email,
        "phone": company.phone,
        "address_line1": company.address_line1,
        "address_line2": company.address_line2,
        "city": company.city,
        "state_code": company.state_code,
        "state_name": state_name(company.state_code),
        "pincode": company.pincode,
        "gst_registration_count": gst_count or 0,
    }


def gst_dict(registration: GstRegistration) -> dict:
    return {
        "id": registration.id,
        "company_id": registration.company_id,
        "tenant_id": registration.tenant_id,
        "gstin": registration.gstin,
        "legal_name": registration.legal_name,
        "trade_name": registration.trade_name,
        "state_code": registration.state_code,
        "state_name": state_name(registration.state_code),
        "registration_type": registration.registration_type,
        "status": registration.status,
        "verification_status": registration.verification_status,
        "verification_source": registration.verification_source,
        "address_line1": registration.address_line1,
        "city": registration.city,
        "pincode": registration.pincode,
    }


def signatory_dict(signatory: AuthorisedSignatory) -> dict:
    return {
        "id": signatory.id,
        "gst_registration_id": signatory.gst_registration_id,
        "name": signatory.name,
        "designation": signatory.designation,
        "pan": signatory.pan,
        "email": signatory.email,
        "din": signatory.din,
    }


def document_dict(document: StoredDocument) -> dict:
    return {
        "id": document.id,
        "gst_registration_id": document.gst_registration_id,
        "kind": document.kind,
        "original_filename": document.original_filename,
        "content_type": document.content_type,
        "size_bytes": document.size_bytes,
        "sha256": document.sha256,
        "scan_status": document.scan_status,
        "created_at": document.created_at,
    }


def year_dict(year: FinancialYear) -> dict:
    return {
        "id": year.id,
        "company_id": year.company_id,
        "label": year.label,
        "start_date": year.start_date,
        "end_date": year.end_date,
    }


def _ensure_financial_years(db: Session, company: Company, on: date | None = None) -> None:
    anchor = on or date.today()
    start, _end, _label = financial_year_bounds(anchor)
    for day in (start - timedelta(days=1), anchor):
        year_start, year_end, label = financial_year_bounds(day)
        db.add(
            FinancialYear(
                tenant_id=company.tenant_id,
                company_id=company.id,
                label=label,
                start_date=year_start,
                end_date=year_end,
            )
        )
    db.flush()


def _registration_or_404(db: Session, access: Access, registration_id: uuid.UUID) -> GstRegistration:
    registration = db.get(GstRegistration, registration_id)
    if (
        registration is None
        or registration.deleted_at is not None
        or not _tenant_in_scope(db, access, registration.tenant_id)
    ):
        raise AppError("not_found", "GST registration not found.", 404)
    return registration


def _tenant_in_scope(db: Session, access: Access, tenant_id: uuid.UUID) -> bool:
    scope = visible_company_tenant_ids(db, access)
    if scope is None:
        return True
    return tenant_id in scope


def _require_company_creator(access: Access) -> None:
    if access.role == Role.SUPER_ADMIN:
        return
    if access.tenant.kind == "ca_firm" and access.role == Role.CA_FIRM_ADMIN:
        return
    raise AppError(
        "forbidden",
        "Additional companies are created from a CA firm admin workspace.",
        403,
    )


def _assert_pan_matches_gstins(db: Session, company: Company, pan: str | None) -> None:
    if not pan:
        return
    mismatch = db.scalar(
        select(GstRegistration).where(
            GstRegistration.company_id == company.id,
            GstRegistration.deleted_at.is_(None),
            func.substr(GstRegistration.gstin, 3, 10) != pan,
        )
    )
    if mismatch is not None:
        raise AppError("validation_error", "PAN does not match an existing GSTIN on this company.", 422)


def _pan(value: str | None) -> str | None:
    try:
        return validate_pan(value)
    except ValueError as exc:
        raise AppError("validation_error", str(exc), 422) from exc


def _state(code: str) -> str:
    normalised = code.strip()
    if state_name(normalised) is None:
        raise AppError("validation_error", "State code is not a known GST state code.", 422)
    return normalised


def _pincode(value: str) -> str:
    pin = value.strip()
    if len(pin) != 6 or not pin.isdigit() or pin[0] == "0":
        raise AppError("validation_error", "PIN code must be a 6 digit Indian PIN.", 422)
    return pin


def _blank(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None
