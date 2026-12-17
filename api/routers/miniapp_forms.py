"""Telegram Mini App — 📝 anketa savollari, tugmalari va smenalar muharriri.

Admin, HR va direktor (`section("staff")`) ishga ariza va xodim ro'yxati anketalaridagi:
  * savol matnlarini (o'zbekcha / ruscha),
  * savol ostidagi tugmalarni (matni, tartibi, qo'shish / o'chirish),
  * xodim ro'yxatidagi smenalar va ularning ish vaqtini (nechidan nechigacha)
o'zgartiradi. Mantiq `services/form_config.py` da — botdagi «📝 Anketa savollari»
muharriri ham shuni chaqiradi, shuning uchun ikkalasi bitta sozlamani ko'radi.
"""
from typing import List, Optional, Union

from fastapi import APIRouter
from pydantic import BaseModel, Field

from api.core import ApiError, ok
from api.routers.miniapp import _rate_limit
from api.routers.miniapp_panels import section
from services import form_config as fc

router = APIRouter(prefix="/app/form-config", tags=["Mini App: anketa sozlamalari"])


class QuestionBody(BaseModel):
    uz: str = Field("", max_length=fc.MAX_QUESTION)
    ru: str = Field("", max_length=fc.MAX_QUESTION)


class OptionItem(BaseModel):
    id: Optional[str] = Field(None, max_length=20)
    uz: str = Field(..., max_length=200)
    ru: Optional[str] = Field("", max_length=200)


class OptionsBody(BaseModel):
    options: List[OptionItem] = Field(..., max_length=fc.MAX_OPTIONS + 5)


class ShiftItem(BaseModel):
    id: Optional[str] = Field(None, max_length=20)
    uz: str = Field(..., max_length=200)
    ru: Optional[str] = Field("", max_length=200)
    hours: Union[List[str], str] = Field(...)


class ShiftsBody(BaseModel):
    shifts: List[ShiftItem] = Field(..., max_length=fc.MAX_SHIFTS + 5)


def _actor(me):
    return {"tg_id": me["tg"], "name": me["user"].get("full_name") or me["tg_name"]}


async def _model(me, **extra):
    await fc.refresh(force=True)
    return ok({**fc.editor_model(me["lang"]), **extra})


async def _run(coro):
    try:
        return await coro
    except fc.Invalid as e:
        raise ApiError(422, "invalid", str(e))


@router.get("", summary="Anketa savollari, tugmalar va smenalar (tahrirlash uchun)")
async def form_config(me=section("staff")):
    return await _model(me)


@router.put("/questions/{form}/{key}", summary="Savol matnini o'zgartirish (bo'sh — standart)")
async def set_question(form: str, key: str, body: QuestionBody, me=section("staff")):
    _rate_limit(me["tg"], "write")
    if form not in fc.FORM_KEYS:
        raise ApiError(404, "not_found", "Anketa topilmadi.")
    await _run(fc.set_question(form, key, body.uz, body.ru, actor=_actor(me)))
    return await _model(me)


@router.put("/choices/{group}", summary="Savol ostidagi tugmalarni saqlash")
async def set_choices(group: str, body: OptionsBody, me=section("staff")):
    _rate_limit(me["tg"], "write")
    if group not in fc.groups():
        raise ApiError(404, "not_found", "Tugmalar guruhi topilmadi.")
    opts = [o.model_dump() for o in body.options]
    await _run(fc.set_options(group, opts, actor=_actor(me)))
    return await _model(me)


@router.delete("/choices/{group}", summary="Tugmalarni standart holatga qaytarish")
async def reset_choices(group: str, me=section("staff")):
    _rate_limit(me["tg"], "write")
    if group not in fc.groups():
        raise ApiError(404, "not_found", "Tugmalar guruhi topilmadi.")
    await _run(fc.reset_options(group, actor=_actor(me)))
    return await _model(me)


@router.put("/shifts", summary="Xodim ro'yxati: smenalar va ish vaqtlari")
async def set_shifts(body: ShiftsBody, me=section("staff")):
    _rate_limit(me["tg"], "write")
    res = await _run(fc.set_shifts([s.model_dump() for s in body.shifts], actor=_actor(me)))
    # Smena nomi / vaqti o'zgarsa — shu smenadagi xodimlar ish vaqti ham yangilanadi
    return await _model(me, employees_updated=res["updated"])


@router.delete("/shifts", summary="Smenalarni standart holatga qaytarish")
async def reset_shifts(me=section("staff")):
    _rate_limit(me["tg"], "write")
    updated = await _run(fc.reset_shifts(actor=_actor(me)))
    return await _model(me, employees_updated=updated)
