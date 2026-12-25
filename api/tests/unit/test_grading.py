from __future__ import annotations

import pytest
from ascend_api.modules.assessment import sandbox
from ascend_api.modules.assessment import schemas as s
from ascend_api.modules.assessment.grading import Key, check_key, grade


def options(*ids: str) -> list[s.Choice]:
    return [s.Choice(id=item, text=item) for item in ids]


MCQ = Key(
    s.McqPayload(options=options("hub", "switch", "router")),
    s.SolutionBody(option_ids=["switch"]),
    error_tags={"hub": ["confusion:hub-switch"], "default": ["misconception:layers"]},
)
IDEAS = (
    s.RubricIdea(id="table", label="جدول العناوين", any_of=["جدول العناوين", "MAC table"]),
    s.RubricIdea(id="port", label="المنفذ", any_of=["المنفذ", "port"]),
    s.RubricIdea(id="flood", label="الإغراق", any_of=["يبعت لكل المنافذ", "flooding", "flood"]),
)
SHORT = Key(
    s.ShortPayload(min_words=6),
    s.SolutionBody(model_answer="السويتش يبص في جدول العناوين ويبعت على المنفذ المناسب، ولو مش معروف يعمل flooding"),
    IDEAS,
)
SQL = Key(
    s.SqlPayload(dataset="academy"),
    s.SolutionBody(sql="SELECT name FROM students WHERE grade = 2 ORDER BY name", ordered=True),
)


def test_single_choice_carries_the_tag_of_the_wrong_option() -> None:
    assert grade(MCQ, s.McqAnswer(option_ids=["switch"])).result == "correct"
    wrong = grade(MCQ, s.McqAnswer(option_ids=["hub"]))
    assert (wrong.result, wrong.score) == ("incorrect", 0)
    assert wrong.tags == ("confusion:hub-switch", "misconception:layers")


def test_single_choice_rejects_foreign_or_several_options() -> None:
    for ids in (["nope"], ["hub", "switch"]):
        with pytest.raises(ValueError, match="unknown option"):
            grade(MCQ, s.McqAnswer(option_ids=ids))


def test_multiple_choice_cannot_be_won_by_ticking_everything() -> None:
    key = Key(s.McqPayload(options=options("a", "b", "c", "d"), multiple=True), s.SolutionBody(option_ids=["a", "b"]))
    assert grade(key, s.McqAnswer(option_ids=["a", "b"])).result == "correct"
    assert grade(key, s.McqAnswer(option_ids=["a"])).result == "partial"
    assert grade(key, s.McqAnswer(option_ids=["a", "b", "c", "d"])).score == 0


def test_true_false_needs_the_reason_for_full_credit() -> None:
    key = Key(s.TrueFalsePayload(), s.SolutionBody(value=False), IDEAS[:1])
    assert grade(key, s.TrueFalseAnswer(value=True)).result == "incorrect"
    bare = grade(key, s.TrueFalseAnswer(value=False))
    assert (bare.result, bare.note) == ("partial", "reason_incomplete")
    full = s.TrueFalseAnswer(value=False, justification="لأنه بيبص في جَدْوَل العناوين الأول")
    assert grade(key, full).result == "correct", "diacritics and the definite article do not matter"


def test_cloze_accepts_spelling_variants_and_arabic_digits() -> None:
    key = Key(
        s.ClozePayload(text="[[a]] و [[b]]", blanks=["a", "b"]),
        s.SolutionBody(blanks={"a": ["الذاكرة"], "b": ["48"]}),
    )
    assert grade(key, s.ClozeAnswer(blanks={"a": "ذاكره", "b": "٤٨"})).result == "correct"
    half = grade(key, s.ClozeAnswer(blanks={"a": "الذاكرة", "b": "32"}))
    assert (half.result, half.score) == ("partial", 0.5)
    assert grade(key, s.ClozeAnswer(blanks={"a": "", "b": ""})).score == 0


def test_ordering_credits_relative_order_and_rejects_missing_steps() -> None:
    key = Key(s.OrderingPayload(items=options("f", "d", "e", "w")), s.SolutionBody(order=["f", "d", "e", "w"]))
    assert grade(key, s.OrderingAnswer(order=["f", "d", "e", "w"])).result == "correct"
    assert grade(key, s.OrderingAnswer(order=["f", "e", "d", "w"])).result == "partial"
    assert grade(key, s.OrderingAnswer(order=["w", "e", "d", "f"])).score == 0
    with pytest.raises(ValueError, match="exactly once"):
        grade(key, s.OrderingAnswer(order=["f", "f", "d", "e"]))


def test_short_answers_are_scored_by_ideas_or_sent_to_a_person() -> None:
    assert grade(SHORT, s.ShortAnswer(text=SHORT.solution.model_answer or "")).result == "correct"
    partial = grade(SHORT, s.ShortAnswer(text="بيبعت على المنفذ اللي في الـ MAC table"))
    assert partial.result == "partial" and [p.ok for p in partial.parts] == [True, True, False]
    own_words = "الجهاز بيفتكر كل كمبيوتر كان راكب فين وبعدها يوصل الرسالة لصاحبها بس من غير ما يزعج الباقيين"
    assert grade(SHORT, s.ShortAnswer(text=own_words)).result == "needs_review"
    assert grade(SHORT, s.ShortAnswer(text="مش فاكر")).result == "incorrect"


def test_i_dont_know_is_an_honest_attempt() -> None:
    result = grade(SHORT, s.DontKnow())
    assert (result.result, result.tags) == ("incorrect", ("gave_up",))


@pytest.mark.parametrize(
    ("sql", "result", "note"),
    [
        ("select name from students where grade=2 order by name asc;", "correct", None),
        ("SELECT name FROM students WHERE grade = 2 ORDER BY name DESC", "partial", "order_differs"),
        ("SELECT name, grade FROM students WHERE grade = 2", "incorrect", "columns_differ"),
        ("SELECT name FROM students", "incorrect", "rows_differ"),
        ("SELEC name", "incorrect", "query_failed"),
        ("DROP TABLE students", "incorrect", "query_failed"),
    ],
)
def test_sql_is_graded_by_its_result(sql: str, result: str, note: str | None) -> None:
    given = grade(SQL, s.SqlAnswer(sql=sql))
    assert (given.result, given.note) == (result, note)


@pytest.mark.parametrize(
    "sql",
    [
        "ATTACH DATABASE '/etc/passwd' AS x",
        "PRAGMA table_info(students)",
        "INSERT INTO students VALUES (9,'x',1,1)",
        "UPDATE students SET grade = 9",
        "CREATE TABLE t (a)",
        "SELECT load_extension('evil')",
        "SELECT 1; DELETE FROM students",
        "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) SELECT max(i) FROM n",
        "SELECT hex(zeroblob(90000000))",
        "",
        "-- nothing",
    ],
)
def test_sandbox_refuses_everything_but_one_bounded_read(sql: str) -> None:
    with pytest.raises(sandbox.QueryRejected):
        sandbox.run("academy", sql)
    assert len(sandbox.run("academy", "SELECT * FROM students").rows) == 5, "each run starts from a clean dataset"


def test_sandbox_truncates_large_results() -> None:
    table = sandbox.run("academy", "SELECT a.id FROM students a, students b, students c, students d")
    assert (len(table.rows), table.truncated) == (sandbox.MAX_ROWS, True)


def test_answer_kind_must_match_the_question() -> None:
    with pytest.raises(ValueError, match="does not fit"):
        grade(MCQ, s.ShortAnswer(text="switch"))


def test_broken_answer_keys_are_reported() -> None:
    assert [check_key(key) for key in (MCQ, SHORT, SQL)] == [[], [], []]
    assert check_key(Key(MCQ.payload, s.SolutionBody(option_ids=["ghost"]))) == ["option_ids"]
    assert check_key(Key(SHORT.payload, s.SolutionBody(model_answer="كلام بعيد"), IDEAS)) == ["model_answer"]
    assert check_key(Key(SQL.payload, s.SolutionBody(sql="SELECT nothing FROM nowhere"))) == ["sql"]
    assert check_key(Key(s.ClozePayload(text="[[a]] only", blanks=["a", "b"]), s.SolutionBody(blanks={}))) == ["blanks"]
