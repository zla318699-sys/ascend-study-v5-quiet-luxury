"""The operator commands: the only way an owner or a real study library enters the system."""

from __future__ import annotations

import uuid
from io import BytesIO
from pathlib import Path

import pytest
from ascend_api import cli
from ascend_api.core.config import Settings
from conftest import Database, Person, World
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

SECRET = "a long owner password"


def text_pdf(*pages: str) -> bytes:
    writer = PdfWriter()
    font = DictionaryObject(
        {NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1")}
        | {NameObject("/BaseFont"): NameObject("/Helvetica")}
    )
    for words in pages:
        page = writer.add_blank_page(400, 400)
        content = DecodedStreamObject()
        content.set_data(f"BT /F1 12 Tf 40 300 Td ({words}) Tj ET".encode())
        page[NameObject("/Contents")] = writer._add_object(content)
        fonts = DictionaryObject({NameObject("/F1"): font})
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): fonts})
    buffer = BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


@pytest.fixture
def operator(monkeypatch: pytest.MonkeyPatch, database: Database, settings: Settings):
    """Types the given answers at a pretend terminal."""
    monkeypatch.setenv("ASCEND_V5_MIGRATOR_DSN", database.migrator_dsn)
    monkeypatch.setattr(cli, "get_settings", lambda: settings)

    def run(*arguments: str, typed: tuple[str, ...] = (), terminal: bool = True) -> int:
        answers = iter(typed)
        monkeypatch.setattr("sys.stdin.isatty", lambda: terminal, raising=False)
        monkeypatch.setattr(cli.getpass, "getpass", lambda _prompt: next(answers))
        return cli.main(list(arguments))

    return run


def owner_arguments() -> tuple[str, list[str]]:
    mark = uuid.uuid4().hex[:10]
    identifier = f"owner-{mark}@synthetic.test"
    names = ["--institution", "معهد حقيقي", "--slug", f"real-{mark}", "--name", "المالك"]
    return mark, ["create-owner", *names, "--identifier", identifier]


def tenant_of(database: Database, mark: str) -> uuid.UUID | None:
    with database.admin() as connection:
        row = connection.execute("SELECT id FROM ascend.tenants WHERE slug = %s", (f"real-{mark}",)).fetchone()
    return row[0] if row else None


def test_the_first_owner_signs_in_to_seven_empty_subjects(operator, world: World, database: Database, capsys) -> None:
    mark, arguments = owner_arguments()
    assert operator(*arguments, typed=(SECRET, SECRET)) == 0
    assert SECRET not in "".join(capsys.readouterr())
    tenant = tenant_of(database, mark)
    assert tenant
    owner = Person(world.make_client(), uuid.uuid4(), tenant, arguments[-1])
    owner.sign_in(SECRET)
    subjects = owner.get("/subjects").json()["items"]
    assert len(subjects) == 7 and all(item["concept_count"] == 0 for item in subjects)
    assert operator(*arguments, typed=(SECRET, SECRET)) == 1, "a second run changes nothing"
    assert "already exists" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("typed", "terminal", "said"),
    [
        ((SECRET, SECRET + "x"), True, "differ"),
        (("short", "short"), True, "at least"),
        ((SECRET, SECRET), False, "never piped"),
    ],
)
def test_a_doubtful_password_creates_nobody(operator, database, capsys, typed, terminal, said) -> None:
    mark, arguments = owner_arguments()
    assert operator(*arguments, typed=typed, terminal=terminal) == 1
    assert said in capsys.readouterr().err and tenant_of(database, mark) is None


def test_a_password_is_never_an_argument(operator) -> None:
    with pytest.raises(SystemExit):
        operator(*owner_arguments()[1], "--password", SECRET)


def test_the_library_arrives_paired_searchable_and_untouched(
    operator, world: World, database: Database, tmp_path: Path, settings: Settings, capsys
) -> None:
    mark, arguments = owner_arguments()
    assert operator(*arguments, typed=(SECRET, SECRET)) == 0
    tenant = tenant_of(database, mark)
    assert tenant
    folder, originals = tmp_path / "library", {}
    for name, pages in {
        "Switching/StudyGuide/Guide.pdf": ("Chapter one", "A trunk port carries many VLANs"),
        "Switching/Exams/Final 2024.pdf": ("Question one",),
        "Switching/ExamsSolutions/Final 2024 Solutions.pdf": ("Model answer one",),
        "Switching/ExamsSolutions/Quiz answers.pdf": ("Orphan answer",),
        "Cooking/StudyGuide/Soup.pdf": ("Salt",),
    }.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text_pdf(*pages))
        originals[path] = path.read_bytes()
    (folder / "Switching/StudyGuide/Broken.pdf").write_bytes(b"not a pdf")
    command = ("import-library", "--slug", f"real-{mark}", "--folder", str(folder))

    assert operator(*command, "--dry-run") == 0
    report = capsys.readouterr().out
    assert report.count("added ") == 4 and "skipped Cooking" in report and "refused switching/Broken.pdf" in report
    learner = world.person(tenant)
    assert learner.get("/library").json()["items"] == [] and not settings.storage_dir.exists()

    assert operator(*command) == 0
    items = {item["title"]: item for item in learner.get("/library").json()["items"]}
    assert set(items) == {"Guide", "Final 2024", "Final 2024 Solutions"}, "the unpaired solution stays with staff"
    assert items["Final 2024"]["year"] == 2024 and items["Final 2024 Solutions"]["locked"]
    assert learner.get(f"/library/{items['Final 2024 Solutions']['id']}/file").status_code == 409
    hits = learner.get("/library/search", params={"q": "trunk"}).json()["items"]
    assert [(hit["document_title"], hit["page_number"]) for hit in hits] == [("Guide", 2)]
    stored = learner.get(f"/library/{items['Guide']['id']}/file")
    assert stored.content == originals[folder / "Switching/StudyGuide/Guide.pdf"]

    capsys.readouterr()
    assert operator(*command) == 0
    assert capsys.readouterr().out.count("kept ") == 4 and len(learner.get("/library").json()["items"]) == 3
    assert {path: path.read_bytes() for path in originals} == originals
