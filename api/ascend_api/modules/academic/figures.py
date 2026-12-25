"""Declarative figures for the Visual Explanation Studio.

A figure is data: named parts plus the steps that build it. The client draws every kind with the same controls
and reads the same steps as text, so the picture and its accessible alternative can never disagree.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Annotated, Literal, Self

from pydantic import Field, StringConstraints, model_validator

from ascend_api.core.http import DTO

PartId = Annotated[str, StringConstraints(min_length=1, max_length=40, pattern=r"^[a-z0-9-]+$")]
Label = Annotated[str, StringConstraints(min_length=1, max_length=80)]
Remark = Annotated[str, StringConstraints(min_length=1, max_length=200)]
Tone = Literal["plain", "key", "good", "bad"]


class FigureStep(DTO):
    focus: list[PartId] = Field(min_length=1, max_length=12)
    say: Annotated[str, StringConstraints(min_length=3, max_length=400)]


class Figure(DTO):
    title: Label
    steps: list[FigureStep] = Field(min_length=1, max_length=10)

    def parts_of(self) -> Iterable[str]:
        raise NotImplementedError

    @model_validator(mode="after")
    def steps_point_at_parts(self) -> Self:
        ids = list(self.parts_of())
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate part id")
        if unknown := {item for step in self.steps for item in step.focus} - set(ids):
            raise ValueError(f"unknown parts: {sorted(unknown)}")
        return self


class FlowNode(DTO):
    id: PartId
    label: Label
    note: Remark | None = None
    column: int = Field(ge=0, le=5)
    row: int = Field(ge=0, le=4)
    tone: Tone = "plain"


class Link(DTO):
    source: PartId
    target: PartId
    label: Label | None = None


def _known(links: Iterable[Link], ids: set[str]) -> None:
    if any(link.source not in ids or link.target not in ids for link in links):
        raise ValueError("a link points at an unknown part")


class FlowFigure(Figure):
    kind: Literal["flow"]
    nodes: list[FlowNode] = Field(min_length=2, max_length=12)
    links: list[Link] = Field(max_length=20)

    def parts_of(self) -> Iterable[str]:
        return (node.id for node in self.nodes)

    @model_validator(mode="after")
    def links_are_known(self) -> Self:
        _known(self.links, {node.id for node in self.nodes})
        if len({(node.column, node.row) for node in self.nodes}) != len(self.nodes):
            raise ValueError("two nodes share a place")
        return self


class FramePart(DTO):
    id: PartId
    label: Label
    size: Label
    weight: int = Field(ge=1, le=6)
    note: Remark


class FrameFigure(Figure):
    kind: Literal["frame"]
    parts: list[FramePart] = Field(min_length=2, max_length=10)

    def parts_of(self) -> Iterable[str]:
        return (part.id for part in self.parts)


class CompareRow(DTO):
    id: PartId
    label: Label
    cells: list[Remark] = Field(min_length=2, max_length=4)


class CompareFigure(Figure):
    kind: Literal["compare"]
    columns: list[Label] = Field(min_length=2, max_length=4)
    rows: list[CompareRow] = Field(min_length=2, max_length=8)

    def parts_of(self) -> Iterable[str]:
        return (row.id for row in self.rows)

    @model_validator(mode="after")
    def rows_fill_columns(self) -> Self:
        if any(len(row.cells) != len(self.columns) for row in self.rows):
            raise ValueError("every row needs one cell per column")
        return self


class EntityField(DTO):
    name: Label
    key: Literal["primary", "foreign", "both"] | None = None


class Entity(DTO):
    id: PartId
    label: Label
    column: int = Field(ge=0, le=3)
    row: int = Field(ge=0, le=2)
    fields: list[EntityField] = Field(min_length=1, max_length=8)


class EntityFigure(Figure):
    kind: Literal["entities"]
    entities: list[Entity] = Field(min_length=2, max_length=6)
    links: list[Link] = Field(max_length=10)

    def parts_of(self) -> Iterable[str]:
        return (entity.id for entity in self.entities)

    @model_validator(mode="after")
    def links_are_known(self) -> Self:
        _known(self.links, {entity.id for entity in self.entities})
        return self


class Item(DTO):
    id: PartId
    label: Label
    note: Remark


class LayersFigure(Figure):
    """A stack that widens downwards: the top is smallest, fastest or most general."""

    kind: Literal["layers"]
    items: list[Item] = Field(min_length=2, max_length=7)

    def parts_of(self) -> Iterable[str]:
        return (item.id for item in self.items)


class TimelineFigure(Figure):
    kind: Literal["timeline"]
    items: list[Item] = Field(min_length=2, max_length=9)

    def parts_of(self) -> Iterable[str]:
        return (item.id for item in self.items)


class TreeItem(DTO):
    id: PartId
    label: Label
    parent: PartId | None = None
    note: Remark | None = None
    tone: Tone = "plain"


class TreeFigure(Figure):
    kind: Literal["tree"]
    items: list[TreeItem] = Field(min_length=2, max_length=16)

    def parts_of(self) -> Iterable[str]:
        return (item.id for item in self.items)

    @model_validator(mode="after")
    def parents_come_first(self) -> Self:
        seen: set[str] = set()
        for item in self.items:
            if item.parent and item.parent not in seen:
                raise ValueError("a parent must be listed before its children")
            seen.add(item.id)
        return self


Visual = Annotated[
    FlowFigure | FrameFigure | CompareFigure | EntityFigure | LayersFigure | TimelineFigure | TreeFigure,
    Field(discriminator="kind"),
]
