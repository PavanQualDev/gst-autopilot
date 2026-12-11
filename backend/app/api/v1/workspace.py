from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import client_ip, require
from app.core.database import get_db
from app.gst.permissions import Permission
from app.schemas import (
    AssignmentIn,
    AssignmentOut,
    CompanyIn,
    CompanyOut,
    CompanyPage,
    CompanyPatch,
    DocumentOut,
    FinancialYearIn,
    FinancialYearOut,
    GstIn,
    GstOut,
    GstPage,
    GstPatch,
    InviteIn,
    MembershipOut,
    MembershipPatch,
    SignatoryIn,
    SignatoryOut,
)
from app.services.access import Access
from app.services import organisation, people

router = APIRouter(tags=["workspace"])


@router.get("/companies", response_model=CompanyPage)
def list_companies(
    q: str | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    access: Access = Depends(require(Permission.COMPANY_READ)),
    db: Session = Depends(get_db),
):
    return organisation.list_companies(db, access, q=q, limit=limit, offset=offset)


@router.post("/companies", response_model=CompanyOut, status_code=201)
def create_company(
    payload: CompanyIn,
    request: Request,
    access: Access = Depends(require(Permission.COMPANY_WRITE)),
    db: Session = Depends(get_db),
):
    return organisation.create_client_company(db, access, payload, client_ip(request))


@router.get("/companies/{company_id}", response_model=CompanyOut)
def get_company(
    company_id: UUID,
    access: Access = Depends(require(Permission.COMPANY_READ)),
    db: Session = Depends(get_db),
):
    return organisation.get_company(db, access, company_id)


@router.patch("/companies/{company_id}", response_model=CompanyOut)
def update_company(
    company_id: UUID,
    payload: CompanyPatch,
    request: Request,
    access: Access = Depends(require(Permission.COMPANY_WRITE)),
    db: Session = Depends(get_db),
):
    return organisation.update_company(db, access, company_id, payload, client_ip(request))


@router.delete("/companies/{company_id}", status_code=204)
def delete_company(
    company_id: UUID,
    request: Request,
    access: Access = Depends(require(Permission.COMPANY_WRITE)),
    db: Session = Depends(get_db),
):
    organisation.delete_company(db, access, company_id, client_ip(request))


@router.get("/companies/{company_id}/financial-years", response_model=list[FinancialYearOut])
def list_years(
    company_id: UUID,
    access: Access = Depends(require(Permission.COMPANY_READ)),
    db: Session = Depends(get_db),
):
    return organisation.list_financial_years(db, access, company_id)


@router.post("/companies/{company_id}/financial-years", response_model=FinancialYearOut, status_code=201)
def add_year(
    company_id: UUID,
    payload: FinancialYearIn,
    request: Request,
    access: Access = Depends(require(Permission.COMPANY_WRITE)),
    db: Session = Depends(get_db),
):
    return organisation.add_financial_year(db, access, company_id, payload.start_year, client_ip(request))


@router.get("/gst-registrations", response_model=GstPage)
def list_all_gst(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    access: Access = Depends(require(Permission.GSTIN_READ)),
    db: Session = Depends(get_db),
):
    return organisation.list_gst_registrations(db, access, company_id=None, limit=limit, offset=offset)


@router.get("/companies/{company_id}/gst-registrations", response_model=GstPage)
def list_gst(
    company_id: UUID,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    access: Access = Depends(require(Permission.GSTIN_READ)),
    db: Session = Depends(get_db),
):
    return organisation.list_gst_registrations(db, access, company_id=company_id, limit=limit, offset=offset)


@router.post("/companies/{company_id}/gst-registrations", response_model=GstOut, status_code=201)
def create_gst(
    company_id: UUID,
    payload: GstIn,
    request: Request,
    access: Access = Depends(require(Permission.GSTIN_WRITE)),
    db: Session = Depends(get_db),
):
    return organisation.create_gst_registration(db, access, company_id, payload, client_ip(request))


@router.patch("/gst-registrations/{registration_id}", response_model=GstOut)
def update_gst(
    registration_id: UUID,
    payload: GstPatch,
    request: Request,
    access: Access = Depends(require(Permission.GSTIN_WRITE)),
    db: Session = Depends(get_db),
):
    return organisation.update_gst_registration(db, access, registration_id, payload, client_ip(request))


@router.delete("/gst-registrations/{registration_id}", status_code=204)
def delete_gst(
    registration_id: UUID,
    request: Request,
    access: Access = Depends(require(Permission.GSTIN_WRITE)),
    db: Session = Depends(get_db),
):
    organisation.delete_gst_registration(db, access, registration_id, client_ip(request))


@router.get("/gst-registrations/{registration_id}/signatories", response_model=list[SignatoryOut])
def list_signatories(
    registration_id: UUID,
    access: Access = Depends(require(Permission.GSTIN_READ)),
    db: Session = Depends(get_db),
):
    return organisation.list_signatories(db, access, registration_id)


@router.post("/gst-registrations/{registration_id}/signatories", response_model=SignatoryOut, status_code=201)
def add_signatory(
    registration_id: UUID,
    payload: SignatoryIn,
    request: Request,
    access: Access = Depends(require(Permission.GSTIN_WRITE)),
    db: Session = Depends(get_db),
):
    return organisation.add_signatory(db, access, registration_id, payload, client_ip(request))


@router.delete("/signatories/{signatory_id}", status_code=204)
def delete_signatory(
    signatory_id: UUID,
    request: Request,
    access: Access = Depends(require(Permission.GSTIN_WRITE)),
    db: Session = Depends(get_db),
):
    organisation.delete_signatory(db, access, signatory_id, client_ip(request))


@router.get("/gst-registrations/{registration_id}/documents", response_model=list[DocumentOut])
def list_documents(
    registration_id: UUID,
    access: Access = Depends(require(Permission.GSTIN_READ)),
    db: Session = Depends(get_db),
):
    return organisation.list_documents(db, access, registration_id)


@router.post("/gst-registrations/{registration_id}/documents", response_model=DocumentOut, status_code=201)
async def upload_document(
    registration_id: UUID,
    request: Request,
    access: Access = Depends(require(Permission.GSTIN_WRITE)),
    db: Session = Depends(get_db),
):
    form = await request.form()
    upload = form.get("file")
    if upload is None or not hasattr(upload, "read"):
        from app.core.errors import AppError

        raise AppError("validation_error", "Choose a file to upload.", 422)
    data = await upload.read()
    content_type = upload.content_type or ""
    return organisation.store_certificate(
        db,
        access,
        registration_id,
        filename=upload.filename or "certificate",
        content_type=content_type,
        data=data,
        ip=client_ip(request),
    )


@router.get("/documents/{document_id}/content")
def download_document(
    document_id: UUID,
    access: Access = Depends(require(Permission.GSTIN_READ)),
    db: Session = Depends(get_db),
):
    document, data = organisation.read_document(db, access, document_id)
    return Response(
        content=data,
        media_type=document.content_type,
        headers={"Content-Disposition": f'attachment; filename="{document.original_filename}"'},
    )


@router.get("/users", response_model=list[MembershipOut])
def list_users(
    access: Access = Depends(require(Permission.USER_READ)),
    db: Session = Depends(get_db),
):
    return people.list_users(db, access)


@router.post("/users", response_model=MembershipOut, status_code=201)
def invite_user(
    payload: InviteIn,
    request: Request,
    access: Access = Depends(require(Permission.USER_MANAGE)),
    db: Session = Depends(get_db),
):
    return people.invite_user(db, access, payload, client_ip(request))


@router.patch("/memberships/{membership_id}", response_model=MembershipOut)
def update_membership(
    membership_id: UUID,
    payload: MembershipPatch,
    request: Request,
    access: Access = Depends(require(Permission.USER_MANAGE)),
    db: Session = Depends(get_db),
):
    return people.update_membership(db, access, membership_id, payload, client_ip(request))


@router.get("/companies/{company_id}/assignments", response_model=list[AssignmentOut])
def list_assignments(
    company_id: UUID,
    access: Access = Depends(require(Permission.COMPANY_READ)),
    db: Session = Depends(get_db),
):
    return people.list_assignments(db, access, company_id)


@router.post("/companies/{company_id}/assignments", response_model=AssignmentOut, status_code=201)
def create_assignment(
    company_id: UUID,
    payload: AssignmentIn,
    request: Request,
    access: Access = Depends(require(Permission.ASSIGNMENT_MANAGE)),
    db: Session = Depends(get_db),
):
    return people.create_assignment(db, access, company_id, payload, client_ip(request))


@router.delete("/assignments/{assignment_id}", status_code=204)
def revoke_assignment(
    assignment_id: UUID,
    request: Request,
    access: Access = Depends(require(Permission.ASSIGNMENT_MANAGE)),
    db: Session = Depends(get_db),
):
    people.revoke_assignment(db, access, assignment_id, client_ip(request))
