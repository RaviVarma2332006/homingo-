import os
from hashlib import sha256
from contextlib import asynccontextmanager, contextmanager
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Annotated, Literal

import bcrypt
import jwt
from fastapi import Depends, FastAPI, HTTPException, UploadFile
from fastapi.responses import Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import JSON, ForeignKey, create_engine, event, or_, select, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from invoice_parser import MAX_PDF_BYTES, PARSER_LABEL, compare_invoice, parse_invoice

db_path = Path(__file__).with_name("zyvex.db")
engine = create_engine(os.getenv("DATABASE_URL", f"sqlite:///{db_path.as_posix()}"))
secret = os.environ["SECRET_KEY"]
if len(secret.encode()) < 32:
    raise RuntimeError("SECRET_KEY must be at least 32 bytes")


@event.listens_for(engine, "connect")
def configure_sqlite(connection, _):
    connection.execute("PRAGMA busy_timeout=5000")
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA foreign_keys=ON")


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(unique=True)
    name: Mapped[str]
    role: Mapped[str]
    department: Mapped[str]
    password_hash: Mapped[bytes]


class Passport(Base):
    __tablename__ = "request_passports"
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[str]
    status: Mapped[str] = mapped_column(default="OPEN")

    @property
    def passport_no(self):
        return f"ZVX-{self.created_at[:4]}-{self.id:06d}"


class PurchaseRequest(Base):
    __tablename__ = "purchase_requests"
    passport_id: Mapped[int] = mapped_column(ForeignKey("request_passports.id"), primary_key=True)
    requester_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str]
    justification: Mapped[str]
    needed_by: Mapped[date | None]
    priority: Mapped[str]
    status: Mapped[str] = mapped_column(default="SUBMITTED")


class RequestItem(Base):
    __tablename__ = "request_items"
    passport_id: Mapped[int] = mapped_column(ForeignKey("purchase_requests.passport_id"), primary_key=True)
    description: Mapped[str]
    quantity: Mapped[int]
    estimated_unit_price_minor: Mapped[int | None]


class WorkflowRun(Base):
    __tablename__ = "workflow_runs"
    passport_id: Mapped[int] = mapped_column(ForeignKey("request_passports.id"), primary_key=True)
    current_step: Mapped[str] = mapped_column(default="REQUEST_SUBMITTED")
    status: Mapped[str] = mapped_column(default="WAITING_FOR_HUMAN")
    waiting_on_department: Mapped[str] = mapped_column(default="Procurement")
    waiting_reason: Mapped[str] = mapped_column(default="Awaiting procurement acceptance")


class AuditEvent(Base):
    __tablename__ = "audit_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    passport_id: Mapped[int] = mapped_column(ForeignKey("request_passports.id"), index=True)
    event_type: Mapped[str]
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[str]


class Quote(Base):
    __tablename__ = "quotes"
    id: Mapped[int] = mapped_column(primary_key=True)
    passport_id: Mapped[int] = mapped_column(ForeignKey("purchase_requests.passport_id"), index=True)
    supplier: Mapped[str]
    description: Mapped[str]
    quantity: Mapped[int]
    unit_price_minor: Mapped[int]
    tax_minor: Mapped[int]
    delivery_days: Mapped[int]
    payment_terms: Mapped[str]
    status: Mapped[str] = mapped_column(default="RECEIVED")
    selection_reason: Mapped[str | None]


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"
    passport_id: Mapped[int] = mapped_column(ForeignKey("purchase_requests.passport_id"), primary_key=True)
    quote_id: Mapped[int] = mapped_column(ForeignKey("quotes.id"))
    creator_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    approver_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    supplier: Mapped[str]
    description: Mapped[str]
    quantity: Mapped[int]
    unit_price_minor: Mapped[int]
    tax_minor: Mapped[int]
    delivery_days: Mapped[int]
    payment_terms: Mapped[str]
    status: Mapped[str] = mapped_column(default="DRAFT")


class Invoice(Base):
    __tablename__ = "invoices"
    id: Mapped[int] = mapped_column(primary_key=True)
    passport_id: Mapped[int] = mapped_column(ForeignKey("purchase_orders.passport_id"), index=True)
    uploader_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    file_digest: Mapped[str]
    pdf: Mapped[bytes] = mapped_column(deferred=True)
    fields: Mapped[dict] = mapped_column(JSON)
    comparisons: Mapped[list] = mapped_column(JSON)
    status: Mapped[str]


class InvoiceReview(Base):
    __tablename__ = "invoice_reviews"
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"), primary_key=True)
    status: Mapped[str]
    reviewer_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    comment: Mapped[str | None]


class PaymentReady(Base):
    __tablename__ = "payment_ready_records"
    passport_id: Mapped[int] = mapped_column(ForeignKey("purchase_orders.passport_id"), primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"), unique=True)
    basis: Mapped[str]
    approved_amount_minor: Mapped[int]
    po_amount_minor: Mapped[int]
    created_at: Mapped[str]


class AuditEvidence(Base):
    __tablename__ = "audit_evidence"
    event_id: Mapped[int] = mapped_column(ForeignKey("audit_events.id"), primary_key=True)
    payload: Mapped[dict] = mapped_column(JSON)


demo_users = [
    ("finance@zyvex.demo", "Priya", "FINANCE_EMPLOYEE", "Finance"),
    ("procurement@zyvex.demo", "Rahul", "PROCUREMENT_EMPLOYEE", "Procurement"),
    ("manager@zyvex.demo", "Meera", "MANAGER", "Management"),
]
request_roles = ("FINANCE_EMPLOYEE", "PROCUREMENT_EMPLOYEE", "MANAGER")


@asynccontextmanager
async def lifespan(_):
    Base.metadata.create_all(engine)
    with Session(engine) as session, session.begin():
        for email, name, role, department in demo_users:
            if session.scalar(select(User.id).where(User.email == email)) is None:
                password = os.environ["DEMO_USER_PASSWORD"].encode()
                session.add(User(email=email, name=name, role=role, department=department,
                                 password_hash=bcrypt.hashpw(password, bcrypt.gensalt())))
    yield


app = FastAPI(title="ZYVEX", lifespan=lifespan)
bearer = HTTPBearer(auto_error=False)


def database():
    with Session(engine) as session:
        yield session


DB = Annotated[Session, Depends(database)]


def authentication_error():
    return HTTPException(401, {"code": "UNAUTHENTICATED", "message": "Sign in to continue."},
                         headers={"WWW-Authenticate": "Bearer"})


def current_user(db: DB, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    if credentials is None:
        raise authentication_error()
    try:
        claims = jwt.decode(credentials.credentials, secret, algorithms=["HS256"],
                            options={"require": ["exp", "sub"]})
        user = db.get(User, int(claims["sub"]))
    except (jwt.InvalidTokenError, ValueError, OverflowError):
        raise authentication_error() from None
    if user is None:
        raise authentication_error()
    return user


Authenticated = Annotated[User, Depends(current_user)]


def purchase_order_number(passport):
    return f"PO-{passport.created_at[:4]}-{passport.id:05d}"


def require_roles(*roles):
    def authorize(user: Authenticated):
        if user.role not in roles:
            raise HTTPException(403, {"code": "FORBIDDEN", "message": "Your role cannot perform this action."})
        return user
    return authorize


class Login(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=72)


ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]


class ItemInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    description: ShortText
    quantity: int = Field(strict=True, ge=1, le=1_000_000)
    estimated_unit_price_minor: int | None = Field(default=None, strict=True, ge=0, le=1_000_000_000)


class RequestInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: ShortText
    justification: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    priority: Literal["LOW", "NORMAL", "HIGH"] = "NORMAL"
    needed_by: date | None = None
    item: ItemInput


def profile(user):
    return {"name": user.name, "email": user.email, "role": user.role, "department": user.department}


@app.post("/api/v1/auth/login")
def login(payload: Login, db: DB):
    user = db.scalar(select(User).where(User.email == payload.email.strip().lower()))
    password = payload.password.encode()
    if user is None or len(password) > 72 or not bcrypt.checkpw(password, user.password_hash):
        raise HTTPException(401, {"code": "INVALID_CREDENTIALS", "message": "Incorrect email or password."})
    token = jwt.encode({"sub": str(user.id), "exp": datetime.now(UTC) + timedelta(hours=1)},
                       secret, algorithm="HS256")
    return {"access_token": token, "user": profile(user)}


@app.get("/api/v1/auth/me")
def me(user: Authenticated):
    return profile(user)


def request_summary(passport, request, run, requester):
    return {
        "passport_no": passport.passport_no, "created_at": passport.created_at,
        "status": passport.status, "request_no": f"PR-{passport.created_at[:4]}-{passport.id:05d}",
        "request_status": request.status, "title": request.title, "requester": requester.name,
        "department": requester.department, "current_step": run.current_step,
        "workflow_status": run.status, "waiting_on_department": run.waiting_on_department or None,
        "waiting_reason": run.waiting_reason or None,
    }


request_query = (select(Passport, PurchaseRequest, WorkflowRun, User)
                 .join(PurchaseRequest, PurchaseRequest.passport_id == Passport.id)
                 .join(WorkflowRun, WorkflowRun.passport_id == Passport.id)
                 .join(User, User.id == PurchaseRequest.requester_id))


@app.get("/api/v1/requests")
def list_requests(db: DB, user: Authenticated):
    return [
        {**request_summary(passport, request, run, requester),
         "needs_your_action": needs_your_action(db, user, request, run)}
        for passport, request, run, requester in db.execute(request_query.order_by(Passport.id.desc()))
    ]


def needs_your_action(db, user, request, run):
    if run.status != "WAITING_FOR_HUMAN":
        return False
    step = run.current_step
    if user.role == "PROCUREMENT_EMPLOYEE":
        return step in {"REQUEST_SUBMITTED", "PROCUREMENT_REVIEW", "PO_PREPARATION"}
    if user.role == "FINANCE_EMPLOYEE":
        return step == "AWAITING_INVOICE"
    if user.role != "MANAGER":
        return False
    if step == "PO_APPROVAL":
        order = db.get(PurchaseOrder, request.passport_id)
        return order is not None and order.status == "PENDING_APPROVAL" and can_approve(user, request, order)
    if step == "EXCEPTION_REVIEW":
        invoices = db.scalars(select(Invoice).join(InvoiceReview).where(
            Invoice.passport_id == request.passport_id,
            Invoice.status == "EXCEPTION", InvoiceReview.status == "PENDING",
        ))
        return any(can_review_invoice(user, request, invoice) for invoice in invoices)
    return False


@app.post("/api/v1/requests", status_code=201)
def create_request(payload: RequestInput, db: DB, user: Annotated[User, Depends(require_roles(*request_roles))]):
    now = datetime.now(UTC).isoformat()
    passport = Passport(created_at=now)
    db.add(passport)
    db.flush()
    request = PurchaseRequest(passport_id=passport.id, requester_id=user.id,
                              **payload.model_dump(exclude={"item"}))
    db.add(request)
    db.flush()
    run = WorkflowRun(passport_id=passport.id)
    db.add_all([
        RequestItem(passport_id=passport.id, **payload.item.model_dump()),
        run,
        AuditEvent(passport_id=passport.id, actor_id=user.id, created_at=now, event_type="REQUEST_CREATED"),
    ])
    db.flush()
    result = request_summary(passport, request, run, user)
    db.commit()
    return result


def passport_row(db, passport_no):
    parts = passport_no.split("-")
    row = None
    if len(parts) == 3 and parts[2].isascii() and parts[2].isdigit() and len(parts[2]) <= 18:
        row = db.execute(request_query.where(Passport.id == int(parts[2]))).one_or_none()
    if row is None or row[0].passport_no != passport_no:
        raise HTTPException(404, {"code": "NOT_FOUND", "message": "Passport not found."})
    return row


def quotes_for(db, passport_id):
    return list(db.scalars(select(Quote).where(Quote.passport_id == passport_id).order_by(Quote.id)))


def commercial_terms(record):
    return {
        "supplier": record.supplier, "description": record.description,
        "quantity": record.quantity, "unit_price_minor": record.unit_price_minor,
        "tax_minor": record.tax_minor, "delivery_days": record.delivery_days,
        "payment_terms": record.payment_terms,
    }


def quote_total(record):
    return record.quantity * record.unit_price_minor + record.tax_minor


def can_approve(user, request, order):
    return user.role == "MANAGER" and user.id not in (request.requester_id, order.creator_id)


@app.get("/api/v1/passports/{passport_no}")
def get_passport(passport_no: str, db: DB, user: Authenticated):
    passport, request, run, requester = passport_row(db, passport_no)
    quotes = quotes_for(db, passport.id)
    order = db.get(PurchaseOrder, passport.id)
    order_details = None
    if order:
        approver = db.get(User, order.approver_id) if order.approver_id is not None else None
        order_details = {
            **commercial_terms(order), "quote_id": order.quote_id, "status": order.status,
            "po_no": purchase_order_number(passport),
            "total_minor": quote_total(order), "approved_by": approver.name if approver else None,
            "can_approve": order.status == "PENDING_APPROVAL" and can_approve(user, request, order),
        }
    item = db.get(RequestItem, passport.id)
    audit = db.execute(select(AuditEvent, User.name, AuditEvidence.payload)
                       .join(User, User.id == AuditEvent.actor_id)
                       .outerjoin(AuditEvidence, AuditEvidence.event_id == AuditEvent.id)
                       .where(AuditEvent.passport_id == passport.id).order_by(AuditEvent.id))
    return {
        **request_summary(passport, request, run, requester),
        "justification": request.justification, "priority": request.priority, "needed_by": request.needed_by,
        "item": {"description": item.description, "quantity": item.quantity,
                 "estimated_unit_price_minor": item.estimated_unit_price_minor},
        "quotes": [
            {**commercial_terms(quote), "id": quote.id, "status": quote.status,
             "total_minor": quote_total(quote), "selection_reason": quote.selection_reason}
            for quote in quotes
        ],
        "purchase_order": order_details,
        **invoice_details(db, passport, request, user),
        "timeline": [audit_summary(entry, name, evidence, user)
                     for entry, name, evidence in audit],
    }


class QuoteInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    supplier: ShortText
    quantity: int = Field(strict=True, ge=1, le=1_000_000)
    unit_price_minor: int = Field(strict=True, ge=0, le=1_000_000_000)
    tax_minor: int = Field(default=0, strict=True, ge=0, le=1_000_000_000)
    delivery_days: int = Field(strict=True, ge=0, le=3650)
    payment_terms: ShortText


class SupplierSelection(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    quote_id: int = Field(strict=True, gt=0)
    reason: str = Field(default="", max_length=1000)


Procurement = Annotated[User, Depends(require_roles("PROCUREMENT_EMPLOYEE"))]
Manager = Annotated[User, Depends(require_roles("MANAGER"))]
workflow_path = "/api/v1/passports/{passport_no}"


def invalid_transition(message):
    return HTTPException(409, {"code": "INVALID_TRANSITION", "message": message})


@contextmanager
def workflow_write(passport_no, expected_step):
    with Session(engine) as db, db.begin():
        # Serialize writers before reading stage, quote or PO state.
        db.execute(text("BEGIN IMMEDIATE"))
        passport, request, run, _ = passport_row(db, passport_no)
        if run.current_step != expected_step or run.status != "WAITING_FOR_HUMAN":
            raise invalid_transition("This action is unavailable at the current workflow step.")
        yield db, passport, request, run


def record_event(db, run, user, event_type, reason, *, step=None, department=None, evidence=None):
    if step is not None:
        run.current_step = step
    if department is not None:
        run.waiting_on_department = department
    run.waiting_reason = reason
    entry = AuditEvent(passport_id=run.passport_id, actor_id=user.id,
                       created_at=datetime.now(UTC).isoformat(), event_type=event_type)
    db.add(entry)
    if evidence is not None:
        db.flush()
        db.add(AuditEvidence(event_id=entry.id, payload=evidence))


@app.post(workflow_path + "/accept")
def accept_request(passport_no: str, user: Procurement):
    with workflow_write(passport_no, "REQUEST_SUBMITTED") as (db, _, request, run):
        request.status = "IN_PROCUREMENT"
        record_event(db, run, user, "PROCUREMENT_ACCEPTED", "Awaiting two supplier quotes",
                     step="PROCUREMENT_REVIEW", department="Procurement")
    return {"passport_no": passport_no}


@app.post(workflow_path + "/quotes", status_code=201)
def add_quote(passport_no: str, payload: QuoteInput, user: Procurement):
    with workflow_write(passport_no, "PROCUREMENT_REVIEW") as (db, passport, _, run):
        quotes = quotes_for(db, passport.id)
        if any(quote.supplier.casefold() == payload.supplier.casefold() for quote in quotes):
            raise invalid_transition("A quote from this supplier is already recorded.")
        item = db.get(RequestItem, passport.id)
        quote = Quote(passport_id=passport.id, description=item.description, **payload.model_dump())
        db.add(quote)
        db.flush()
        reason = "Awaiting supplier selection" if quotes else "Awaiting a second supplier quote"
        record_event(db, run, user, "QUOTE_ADDED", reason)
        quote_id = quote.id
    return {"quote_id": quote_id}


@app.post(workflow_path + "/select-supplier")
def select_supplier(passport_no: str, payload: SupplierSelection, user: Procurement):
    with workflow_write(passport_no, "PROCUREMENT_REVIEW") as (db, passport, _, run):
        quotes = quotes_for(db, passport.id)
        selected = next((quote for quote in quotes if quote.id == payload.quote_id), None)
        if selected is None or len(quotes) < 2:
            raise invalid_transition("Select a quote from at least two suppliers on this Passport.")
        if quote_total(selected) > min(map(quote_total, quotes)) and not payload.reason:
            raise invalid_transition("Enter a reason for selecting a higher-priced quote.")
        for quote in quotes:
            quote.status = "SELECTED" if quote.id == selected.id else "NOT_SELECTED"
        selected.selection_reason = payload.reason or None
        record_event(db, run, user, "SUPPLIER_SELECTED", "Awaiting purchase order generation",
                     step="PO_PREPARATION", department="Procurement")
    return {"passport_no": passport_no}


@app.post(workflow_path + "/purchase-order", status_code=201)
def generate_order(passport_no: str, user: Procurement):
    with workflow_write(passport_no, "PO_PREPARATION") as (db, passport, _, run):
        selected = db.scalar(select(Quote).where(Quote.passport_id == passport.id, Quote.status == "SELECTED"))
        if selected is None or db.get(PurchaseOrder, passport.id) is not None:
            raise invalid_transition("A selected quote and an empty purchase order are required.")
        db.add(PurchaseOrder(passport_id=passport.id, quote_id=selected.id, creator_id=user.id,
                             **commercial_terms(selected)))
        record_event(db, run, user, "PO_GENERATED", "Awaiting purchase order submission")
    return {"passport_no": passport_no}


@app.post(workflow_path + "/purchase-order/submit")
def submit_order(passport_no: str, user: Procurement):
    with workflow_write(passport_no, "PO_PREPARATION") as (db, passport, _, run):
        order = db.get(PurchaseOrder, passport.id)
        if order is None or order.status != "DRAFT":
            raise invalid_transition("A draft purchase order is required.")
        order.status = "PENDING_APPROVAL"
        record_event(db, run, user, "PO_SUBMITTED", "Awaiting PO approval",
                     step="PO_APPROVAL", department="Management")
    return {"passport_no": passport_no}


@app.post(workflow_path + "/purchase-order/approve")
def approve_order(passport_no: str, user: Manager):
    with workflow_write(passport_no, "PO_APPROVAL") as (db, passport, request, run):
        order = db.get(PurchaseOrder, passport.id)
        if order is None or order.status != "PENDING_APPROVAL":
            raise invalid_transition("A pending purchase order is required.")
        if not can_approve(user, request, order):
            raise HTTPException(403, {"code": "SEPARATION_OF_DUTIES",
                                      "message": "The requester and PO creator cannot approve this purchase order."})
        order.status = "APPROVED"
        order.approver_id = user.id
        request.status = "ORDERED"
        record_event(db, run, user, "PO_APPROVED", "Awaiting supplier invoice upload",
                     step="AWAITING_INVOICE", department="Finance")
    return {"passport_no": passport_no}


Finance = Annotated[User, Depends(require_roles("FINANCE_EMPLOYEE"))]
invoice_detail_roles = {"FINANCE_EMPLOYEE", "MANAGER", "ADMIN"}
InvoiceReader = Annotated[User, Depends(require_roles(*invoice_detail_roles))]
automatic_invoice_events = {"INVOICE_VERIFIED_CLEAN", "EXCEPTIONS_RAISED", "PAYMENT_READY"}


@app.get("/api/v1/invoices")
def recent_invoices(db: DB, user: Authenticated):
    detailed = user.role in invoice_detail_roles
    query = (select(Invoice.id, Invoice.status, Passport)
             .join(Passport, Passport.id == Invoice.passport_id)
             .order_by(Invoice.id.desc()).limit(10))
    if detailed:
        query = query.add_columns(Invoice.fields)
    return [
        {"id": row.id, "status": row.status, "passport_no": row.Passport.passport_no,
         **({"fields": row.fields} if detailed else {})}
        for row in db.execute(query)
    ]


@app.get(workflow_path + "/invoices/{invoice_id}/pdf", response_class=Response)
def view_invoice_pdf(passport_no: str, invoice_id: int, db: DB, user: InvoiceReader):
    passport, *_ = passport_row(db, passport_no)
    pdf = db.scalar(select(Invoice.pdf).where(Invoice.id == invoice_id, Invoice.passport_id == passport.id))
    if pdf is None:
        raise HTTPException(404, {"code": "NOT_FOUND", "message": "Invoice PDF not found."})
    return Response(pdf, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="invoice-{invoice_id}.pdf"',
        "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff",
    })


class InvoiceDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["approve", "reject"]
    comment: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


def can_review_invoice(user, request, invoice):
    return user.role == "MANAGER" and user.id not in (request.requester_id, invoice.uploader_id)


def audit_summary(entry, name, evidence, user):
    return {
        "id": entry.id, "event_type": entry.event_type, "created_at": entry.created_at,
        "actor": "System" if entry.event_type in automatic_invoice_events else name,
        "evidence": evidence if user.role in invoice_detail_roles else None,
    }


def find_same_pdf(db, digest, invoice_id=None):
    query = (select(Invoice, Passport)
             .join(Passport, Passport.id == Invoice.passport_id)
             .outerjoin(PaymentReady, PaymentReady.invoice_id == Invoice.id)
             .where(Invoice.file_digest == digest, Invoice.status != "REJECTED"))
    if invoice_id is not None:
        # The original can finish while later copies are in review. A paid copy
        # always blocks another payment, including for invoices already on disk.
        query = query.where(Invoice.id != invoice_id,
                            or_(Invoice.id < invoice_id, PaymentReady.invoice_id.is_not(None)))
    return db.execute(query.order_by(Invoice.id).limit(1)).first()


def duplicate_comparison(original, invoice_number):
    invoice, passport = original
    return {"field": "duplicate_invoice", "code": "DUPLICATE_INVOICE",
            "original_invoice_id": invoice.id,
            "po_value": f"{invoice.fields['invoice_number']} · {purchase_order_number(passport)} ({passport.passport_no})",
            "invoice_value": invoice_number, "matches": False, "variance": None}


def invoice_duplicate(db, invoice):
    for comparison in invoice.comparisons:
        if comparison.get("code") == "DUPLICATE_INVOICE":
            return comparison
    if invoice.status in ("EXCEPTION", "VERIFIED"):
        original = find_same_pdf(db, invoice.file_digest, invoice.id)
        if original:
            return duplicate_comparison(original, invoice.fields["invoice_number"])
    return None


def invoice_details(db, passport, request, user):
    invoices = db.scalars(select(Invoice).where(Invoice.passport_id == passport.id).order_by(Invoice.id))
    detailed = user.role in invoice_detail_roles
    records = []
    for invoice in invoices:
        record = {"id": invoice.id, "status": invoice.status}
        if detailed:
            review = db.get(InvoiceReview, invoice.id)
            reviewer = db.get(User, review.reviewer_id) if review and review.reviewer_id else None
            duplicate = invoice_duplicate(db, invoice)
            comparisons = invoice.comparisons
            if duplicate and duplicate not in comparisons:
                comparisons = [*comparisons, duplicate]
            record.update(
                fields=invoice.fields, comparisons=comparisons,
                review={"status": review.status, "comment": review.comment,
                        "approval_blocked": duplicate is not None,
                        "reviewer": reviewer.name if reviewer else None,
                        "can_decide": review.status == "PENDING" and can_review_invoice(user, request, invoice)}
                if review else None,
            )
        records.append(record)

    payment = db.get(PaymentReady, passport.id)
    payment_details = None
    if payment:
        payment_details = {"status": "READY"}
        if detailed:
            payment_details.update(
                number=payment_number(passport), basis=payment.basis,
                approved_amount_minor=payment.approved_amount_minor, po_amount_minor=payment.po_amount_minor,
                variance_minor=payment.approved_amount_minor - payment.po_amount_minor,
                invoice_id=payment.invoice_id,
            )
    return {"invoices": records, "payment_ready": payment_details, "invoice_parser": PARSER_LABEL}


def payment_number(passport):
    return f"PAY-{passport.created_at[:4]}-{passport.id:05d}"


def complete_payment_ready(db, passport, request, run, order, invoice, actor, basis):
    # Both completion paths hold the workflow's BEGIN IMMEDIATE write lock.
    if invoice_duplicate(db, invoice):
        raise HTTPException(409, {"code": "DUPLICATE_INVOICE",
                                  "message": "An identical invoice PDF already exists. This invoice cannot be approved for payment."})
    po_amount = quote_total(order)
    invoice_amount = invoice.fields["total_minor"]
    invoice.status = "PAYMENT_READY"
    request.status = "COMPLETED"
    passport.status = "COMPLETED"
    run.status = "COMPLETED"
    db.add(PaymentReady(passport_id=passport.id, invoice_id=invoice.id, basis=basis,
                        approved_amount_minor=invoice_amount, po_amount_minor=po_amount,
                        created_at=datetime.now(UTC).isoformat()))
    record_event(db, run, actor, "PAYMENT_READY", "", step="PAYMENT_READY", department="",
                 evidence={"payment_number": payment_number(passport), "basis": basis,
                           "invoice_number": invoice.fields["invoice_number"], "po_amount_minor": po_amount,
                           "invoice_amount_minor": invoice_amount, "variance_minor": invoice_amount - po_amount})


@app.post(workflow_path + "/invoices", status_code=201)
def upload_invoice(passport_no: str, file: UploadFile, user: Finance):
    contents = file.file.read(MAX_PDF_BYTES + 1)
    with workflow_write(passport_no, "AWAITING_INVOICE") as (db, passport, request, run):
        order = db.get(PurchaseOrder, passport.id)
        if order is None or order.status != "APPROVED":
            raise invalid_transition("An approved purchase order is required.")
        try:
            fields = parse_invoice(file.filename, file.content_type, contents)
        except ValueError as error:
            raise HTTPException(422, {"code": "INVALID_INVOICE", "message": str(error)}) from None
        comparisons = compare_invoice(fields, order, purchase_order_number(passport))
        digest = sha256(contents).hexdigest()
        original = find_same_pdf(db, digest)
        if original:
            comparisons.append(duplicate_comparison(original, fields.invoice_number))
        has_mismatch = any(not comparison["matches"] for comparison in comparisons)
        invoice = Invoice(passport_id=passport.id, uploader_id=user.id, file_digest=digest,
                          pdf=contents, fields=fields.model_dump(), comparisons=comparisons,
                          status="EXCEPTION" if has_mismatch else "VERIFIED")
        db.add(invoice)
        db.flush()
        invoice_id = invoice.id
        record_event(db, run, user, "INVOICE_UPLOADED", "Verifying supplier invoice",
                     step="INVOICE_PROCESSING",
                     evidence={"invoice_number": fields.invoice_number, "file_sha256": invoice.file_digest,
                               "parser": PARSER_LABEL})
        verification = {"invoice_number": fields.invoice_number, "parser": PARSER_LABEL, "comparisons": comparisons}
        if has_mismatch:
            db.add(InvoiceReview(invoice_id=invoice.id, status="PENDING"))
            record_event(db, run, user, "EXCEPTIONS_RAISED", "Awaiting invoice exception review",
                         step="EXCEPTION_REVIEW", department="Management", evidence=verification)
        else:
            record_event(db, run, user, "INVOICE_VERIFIED_CLEAN", "Invoice matched the purchase order",
                         evidence=verification)
            complete_payment_ready(db, passport, request, run, order, invoice, user, "AUTO_VERIFIED")
    return {"invoice_id": invoice_id}


@app.post(workflow_path + "/invoices/{invoice_id}/decision")
def decide_invoice(passport_no: str, invoice_id: int, payload: InvoiceDecision, user: Manager):
    with workflow_write(passport_no, "EXCEPTION_REVIEW") as (db, passport, request, run):
        invoice = db.get(Invoice, invoice_id)
        if invoice is None or invoice.passport_id != passport.id or invoice.status != "EXCEPTION":
            raise invalid_transition("An open invoice exception on this Passport is required.")
        review = db.get(InvoiceReview, invoice.id)
        if review is None or review.status != "PENDING":
            raise invalid_transition("A pending invoice review is required.")
        if not can_review_invoice(user, request, invoice):
            raise HTTPException(403, {"code": "SEPARATION_OF_DUTIES",
                                      "message": "The requester and invoice uploader cannot decide this review."})
        review.reviewer_id = user.id
        review.comment = payload.comment
        evidence = {"invoice_number": invoice.fields["invoice_number"],
                    "decision": payload.decision, "comment": payload.comment}
        if payload.decision == "reject":
            review.status = "REJECTED"
            invoice.status = "REJECTED"
            record_event(db, run, user, "INVOICE_REJECTED", "Awaiting replacement supplier invoice",
                         step="AWAITING_INVOICE", department="Finance", evidence=evidence)
        else:
            review.status = "APPROVED"
            order = db.get(PurchaseOrder, passport.id)
            record_event(db, run, user, "EXCEPTIONS_APPROVED", "Invoice approved with exceptions",
                         evidence=evidence)
            complete_payment_ready(db, passport, request, run, order, invoice, user, "APPROVED_WITH_EXCEPTIONS")
    return {"invoice_id": invoice_id}
