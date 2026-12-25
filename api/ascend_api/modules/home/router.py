from __future__ import annotations

from fastapi import APIRouter

from ascend_api.core.context import Member

from . import schemas, service

router = APIRouter()


@router.get("/home", operation_id="getHome")
def get_home(ctx: Member) -> schemas.Home:
    return service.home(ctx)
