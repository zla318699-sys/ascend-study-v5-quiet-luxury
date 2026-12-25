"""Operator commands. They run on the machine that owns the database and use the migrator role.

There is no public sign-up: the first owner exists only because an operator typed a password here, hidden and
never on the command line.
"""

from __future__ import annotations

import argparse
import getpass
import hashlib
import os
import re
import sys
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import Engine, create_engine, select
from sqlalchemy.orm import Session

from .core.config import Settings, get_settings
from .core.context import AppState
from .core.db import build_engine, build_sessions
from .core.security import MIN_PASSWORD, hash_password
from .core.text import search_text
from .modules.academic.models import Subject
from .modules.identity.models import Membership, Tenant, User
from .modules.materials import pdf
from .modules.materials.models import Document, DocumentPage
from .seed.content import load

FOLDERS = {"studyguide": "study_guide", "exams": "exam", "examssolutions": "exam_solution"}


class Stop(Exception):
    """An operator mistake, reported in one line."""


def operator_engine() -> Engine:
    dsn = os.environ.get("ASCEND_V5_MIGRATOR_DSN", "")
    if not dsn:
        raise Stop("ASCEND_V5_MIGRATOR_DSN is not set.")
    return create_engine(dsn, connect_args={"application_name": "ascend-v5-cli"})


def ask_password(prompt: str) -> str:
    if not sys.stdin.isatty():
        raise Stop("A password is typed at a terminal, never piped or passed as an argument.")
    first = getpass.getpass(f"{prompt}: ")
    if len(first) < MIN_PASSWORD:
        raise Stop(f"Use at least {MIN_PASSWORD} characters.")
    if getpass.getpass("Again: ") != first:
        raise Stop("The two entries differ. Nothing was changed.")
    return first


# ------------------------------------------------------------------ create-owner
def create_owner(args: argparse.Namespace) -> None:
    identifier = args.identifier.strip().lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,58}", args.slug):
        raise Stop("The slug uses small letters, digits and hyphens.")
    with Session(operator_engine()) as db, db.begin():
        if db.scalar(select(User.id).where(User.identifier == identifier)):
            raise Stop("This sign-in name already exists.")
        if db.scalar(select(Tenant.id).where(Tenant.slug == args.slug)):
            raise Stop("This institution already exists.")
        secret = hash_password(ask_password("Owner password"))
        tenant = Tenant(id=uuid.uuid4(), name=args.institution, slug=args.slug, synthetic=False)
        user = User(id=uuid.uuid4(), identifier=identifier, display_name=args.name, password_hash=secret)
        db.add_all([tenant, user])
        db.flush()
        db.add(Membership(tenant_id=tenant.id, id=uuid.uuid4(), user_id=user.id, display_name=args.name, role="owner"))
        # The seven fixed subjects exist from the start. Their chapters and questions come from the real library.
        for order, subject in enumerate(load()):
            db.add(
                Subject(
                    tenant_id=tenant.id,
                    id=uuid.uuid4(),
                    code=subject.code,
                    title_ar=subject.title_ar,
                    title_en=subject.title_en,
                    summary_ar=subject.summary,
                    sort_order=order,
                    lab_id=subject.lab,
                )
            )
    print(f"Created {args.institution} with owner {identifier}. The seven subjects are ready and empty.")


# ------------------------------------------------------------------ seed-demo
def seed_demo(args: argparse.Namespace) -> None:
    from .main import build_bus
    from .seed import demo

    settings = get_settings()
    if settings.environment == "production":
        raise Stop("Demo data is never written to a production database.")
    operator = operator_engine()
    with Session(operator) as db, db.begin():
        exists = db.scalar(select(Tenant.id).where(Tenant.slug.in_(demo.SLUGS)))
        if exists and not args.reset:
            raise Stop("The demo is already there. Use --reset to rebuild it; nothing else is touched.")
    password = os.environ.get("ASCEND_V5_DEMO_PASSWORD") or ask_password("One password for every demo account")
    if len(password) < MIN_PASSWORD:
        raise Stop(f"ASCEND_V5_DEMO_PASSWORD needs at least {MIN_PASSWORD} characters.")
    if exists:
        with Session(operator) as db, db.begin():
            demo.remove(db)
    engine = build_engine(settings)
    print("Writing the synthetic curriculum and simulating four weeks of study. This takes a minute or two.")
    demo.seed(operator, AppState(settings, engine, build_sessions(engine)), build_bus(), password, datetime.now(UTC))
    print(f"Ready. Sign in as student@{demo.DOMAIN}, teacher@…, admin@…, owner@… or new@… with that password.")


# ------------------------------------------------------------------ import-library
def import_library(args: argparse.Namespace) -> None:
    """Reads <folder>/<Subject>/{StudyGuide,Exams,ExamsSolutions}/*.pdf. The originals are only read."""
    folder = Path(args.folder).resolve()
    settings = get_settings()
    with Session(operator_engine()) as db, db.begin():
        tenant = db.scalars(select(Tenant).where(Tenant.slug == args.slug)).one_or_none()
        if tenant is None:
            raise Stop("No institution has this slug.")
        known = {
            _plain(name): row
            for row in db.scalars(select(Subject).where(Subject.tenant_id == tenant.id))
            for name in (row.code, row.title_en, row.title_ar)
        }
        report = Importer(db, tenant.id, settings, args.dry_run).walk(folder, known)
        if args.dry_run:
            db.rollback()
    print("\n".join(report))


def _plain(name: str) -> str:
    return re.sub(r"[\W_]+", "", name).casefold()


def _year(name: str) -> int | None:
    found = re.search(r"(?<!\d)(20[0-4]\d)(?!\d)", name)
    return int(found.group(1)) if found else None


def _pair_key(name: str) -> str:
    """'Final 2024 Solutions.pdf' and 'Final 2024.pdf' share the key 'final2024'."""
    return re.sub(r"(model)?(solutions?|answers?|answered|solved|حل|اجابات|إجابات|الاجابات)", "", _plain(name))


class Importer:
    def __init__(self, db: Session, tenant_id: uuid.UUID, settings: Settings, dry_run: bool) -> None:
        self.db, self.tenant_id, self.settings, self.dry_run = db, tenant_id, settings, dry_run
        self.report: list[str] = []

    def walk(self, folder: Path, subjects: dict[str, Subject]) -> list[str]:
        if not folder.is_dir():
            raise Stop("The library folder does not exist.")
        for home in sorted(item for item in folder.iterdir() if item.is_dir()):
            subject = subjects.get(_plain(home.name))
            if subject is None:
                self.report.append(f"skipped {home.name}: not one of the fixed subjects")
                continue
            papers: dict[str, uuid.UUID] = {}
            shelves = {_plain(item.name): item for item in home.iterdir() if item.is_dir()}
            for shelf, kind in FOLDERS.items():
                for path in sorted(shelves[shelf].glob("*.pdf")) if shelf in shelves else []:
                    paired = papers.get(_pair_key(path.stem)) if kind == "exam_solution" else None
                    made = self.add(subject, kind, path, paired)
                    if made and kind == "exam":
                        papers[_pair_key(path.stem)] = made
        return self.report

    def add(self, subject: Subject, kind: str, path: Path, paired: uuid.UUID | None) -> uuid.UUID | None:
        label = f"{subject.code}/{path.name}"
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        twin = self.db.scalars(
            select(Document).where(
                Document.tenant_id == self.tenant_id, Document.sha256 == digest, Document.origin == "library"
            )
        ).first()
        if twin:
            self.report.append(f"kept {label}: already imported")
            return twin.id
        if kind == "exam_solution" and paired is None:
            # Without its exam a solution could never be locked behind an attempt, so only staff may read it.
            self.report.append(f"note {label}: no matching exam, visible to staff only")
        try:
            content = pdf.inspect(data, self.settings.max_pdf_pages)
        except pdf.Rejected as error:
            self.report.append(f"refused {label}: {error.code}")
            return None
        row = Document(
            tenant_id=self.tenant_id,
            id=uuid.uuid4(),
            subject_id=subject.id,
            kind=kind,
            title=path.stem[:200],
            year=_year(path.stem),
            origin="library",
            visibility="staff" if kind == "exam_solution" and paired is None else "everyone",
            paired_document_id=paired,
            page_count=len(content.pages),
            byte_size=len(data),
            sha256=digest,
            storage_key=f"{uuid.uuid4().hex}{uuid.uuid4().hex[:16]}.pdf",
            extraction="text" if content.has_text else "none",
        )
        self.db.add(row)
        self.db.flush()
        self.db.add_all(
            DocumentPage(
                tenant_id=self.tenant_id,
                id=uuid.uuid4(),
                document_id=row.id,
                page_number=number,
                body=body,
                search_text=search_text(body),
            )
            for number, body in enumerate(content.pages, 1)
            if body
        )
        if not self.dry_run:
            self.settings.storage_dir.mkdir(parents=True, exist_ok=True)
            (self.settings.storage_dir / str(row.storage_key)).write_bytes(data)
        text = "text found" if content.has_text else "scanned pages, no text to search"
        self.report.append(f"added {label}: {len(content.pages)} pages, {text}")
        return row.id


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ascend", description=__doc__)
    commands = parser.add_subparsers(required=True)
    actions: list[tuple[str, str, Callable[[argparse.Namespace], None]]] = [
        ("create-owner", "Create an institution and its owner. The password is asked for, hidden.", create_owner),
        ("seed-demo", "Create two synthetic institutions with simulated history.", seed_demo),
        ("import-library", "Import your local Study Library PDFs. The originals are only read.", import_library),
    ]
    made = {}
    for name, text, run in actions:
        made[name] = commands.add_parser(name, help=text, description=text)
        made[name].set_defaults(run=run)
    for flag in ("--institution", "--slug", "--identifier", "--name"):
        made["create-owner"].add_argument(flag, required=True)
    made["seed-demo"].add_argument("--reset", action="store_true", help="Rebuild the two demo institutions.")
    made["import-library"].add_argument("--slug", required=True)
    made["import-library"].add_argument("--folder", required=True)
    made["import-library"].add_argument("--dry-run", action="store_true", help="Report without writing anything.")
    args = parser.parse_args(argv)
    try:
        args.run(args)
    except Stop as stop:
        print(stop, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
