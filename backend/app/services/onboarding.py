"""Client onboarding and *simulated* KYC. No real identity provider is involved."""

import re
import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import Conflict, NotFound
from app.models import Client, Portfolio

BLOCKED_COUNTRIES = {"XX", "ZZ"}  # fictitious codes standing in for a sanctions list
DOCUMENT_PATTERN = re.compile(r"SYN-\d{8}")


def age_on(born: date, today: date) -> int:
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def kyc_decision(born: date, country: str, document: str, today: date) -> tuple[str, str | None]:
    if age_on(born, today) < 18:
        return "REJECTED", "Applicant is under 18"
    if country in BLOCKED_COUNTRIES:
        return "REJECTED", "Country is on the simulated restricted list"
    if not DOCUMENT_PATTERN.fullmatch(document):
        return "REJECTED", "Identity document reference must match SYN-########"
    return "VERIFIED", None


def create_client(session: Session, data: dict) -> Client:
    email = data["email"].lower()
    if session.scalar(select(Client.id).where(Client.email == email)):
        raise Conflict("DUPLICATE_CLIENT", "A client with this email already exists")
    client = Client(**{**data, "email": email}, client_code=uuid.uuid4().hex)
    session.add(client)
    session.flush()
    client.client_code = f"CL-{client.id:04d}"
    session.flush()
    return client


def run_kyc(session: Session, client_id: int, today: date | None = None) -> Client:
    client = session.get(Client, client_id, with_for_update=True)
    if not client:
        raise NotFound("Client")
    if client.kyc_status != "PENDING":
        raise Conflict("INVALID_STATE", f"KYC already {client.kyc_status}")
    client.kyc_status, client.kyc_reason = kyc_decision(
        client.date_of_birth, client.country, client.id_document_ref, today or date.today()
    )
    session.flush()
    return client


def create_portfolio(session: Session, client_id: int, name: str) -> Portfolio:
    client = session.get(Client, client_id)
    if not client:
        raise NotFound("Client")
    if client.kyc_status != "VERIFIED":
        raise Conflict("KYC_NOT_VERIFIED", "Portfolios require a KYC-verified client")
    portfolio = Portfolio(client_id=client_id, name=name, code=uuid.uuid4().hex)
    session.add(portfolio)
    session.flush()
    portfolio.code = f"PF-{portfolio.id:04d}"
    session.flush()
    return portfolio
