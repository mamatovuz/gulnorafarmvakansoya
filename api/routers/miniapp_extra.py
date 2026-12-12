"""Telegram Mini App — 7-bosqich: 💵 avans (xodim + HR), 💼 vakansiyalarni boshqarish,
🔍 umumiy qidiruv, 🎂 tug'ilgan kunlar. Hammasi /api/v1/app/* ostida.

Mantiq `services/advance.py`, `services/vacancies.py`, `services/search.py`,
`services/birthdays.py` da — bot handlerlari ham (avans) shularni chaqiradi.
Ruxsat serverda tekshiriladi (rol + filial), mijozdan kelgan ID ga ishonilmaydi.
"""
from typing import List, Optional, Union

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from pydantic import BaseModel, Field

from api.core import ok
from api.routers import miniapp as base
from api.routers.miniapp import _http_error, _rate_limit, current_user
from api.routers.miniapp_panels import section
from database import queries as q
from services import advance as adv
from services import birthdays as bday
from services import search as search_svc
from services import vacancies as vac
from services.manager import ActionError

router = APIRouter(prefix="/app", tags=["Mini App (7-bosqich)"])

base.RATE_LIMITS.setdefault("search", (60, 60))
base.RATE_LIMITS.setdefault("report", (30, 600))


async def _act(coro):
    try:
        return await coro
    except ActionError as e:
        raise _http_error(e)


def _bot():
    return base.get_bot()   # testlarda almashtiriladi (miniapp.get_bot)


# ================= 💵 AVANS — XODIM =================
class AdvanceBody(BaseModel):
    amount: Optional[Union[int, str]] = Field(None, description="Miqdor (so'm); summasiz rejimda bo'sh")
    custom: bool = Field(False, description="«✏️ Boshqa» — o'zi yozgan summa (oylikdan oshmaydi)")
    card: str = Field(..., max_length=40, description="16 xonali karta yoki 'saved' — oxirgi karta")


@router.get("/employee/advance", summary="💵 Shu oy avans so'rovi (holat, miqdorlar, mening javobim)")
async def employee_advance(me=Depends(current_user)):
    return ok(await _act(adv.employee_status(me["user"])))


@router.post("/employee/advance", summary="✅ Avans olaman (miqdor + karta)")
async def employee_advance_submit(body: AdvanceBody, me=Depends(current_user)):
    _rate_limit(me["tg"], "write")
    return ok(await _act(adv.submit(me["user"], body.amount, body.card, custom=body.custom)))


@router.post("/employee/advance/decline", summary="❌ Bu oy avans kerak emas")
async def employee_advance_decline(me=Depends(current_user)):
    _rate_limit(me["tg"], "write")
    return ok(await _act(adv.decline(me["user"])))


# ================= 💵 AVANS — HR =================
class AdvanceSettingsBody(BaseModel):
    enabled: Optional[bool] = None
    summasiz: Optional[bool] = None
    prompt_day: Optional[int] = None
    pay_day: Optional[int] = None
    amounts: Optional[List[int]] = Field(None, max_length=12)


@router.get("/hr/advance", summary="HR: shu oy avans ro'yxati va holati")
async def hr_advance(me=section("hr")):
    return ok(await _act(adv.hr_overview(me["user"])))


@router.post("/hr/advance/xlsx", summary="HR: avans Excel'ini bot chatiga yuborish")
async def hr_advance_xlsx(me=section("hr")):
    _rate_limit(me["tg"], "report")
    return ok({"count": await _act(adv.send_xlsx(_bot(), me["user"], me["tg"]))})


@router.post("/hr/advance/release", summary="HR: ro'yxatni moliya bo'limiga yuborish")
async def hr_advance_release(me=section("hr")):
    _rate_limit(me["tg"], "write")
    return ok({"count": await _act(adv.send_to_finance(_bot(), me["user"], me["tg"]))})


async def _send_prompt(bot, period):
    from services.reminders import send_advance_prompt
    await send_advance_prompt(bot, period, mark_sent=False)


@router.post("/hr/advance/restart", summary="HR: shu oy javoblarini o'chirib, so'rovni boshidan yuborish")
async def hr_advance_restart(background: BackgroundTasks, me=section("hr")):
    _rate_limit(me["tg"], "write")
    deleted, period = await _act(adv.reset_period(me["user"], me["tg"]))
    # So'rov darhol «ochiq» bo'lsin (ilovada ham javob berish mumkin), xabarlar fonda
    await q.set_setting(f"avans_prompt_sent:{period}", "1")
    recipients = len(await q.advance_employee_tg_ids())
    background.add_task(_send_prompt, _bot(), period)
    return ok({"deleted": deleted, "recipients": recipients, "period": period})


@router.put("/hr/advance/settings", summary="HR: avans sozlamalari")
async def hr_advance_settings(body: AdvanceSettingsBody, me=section("hr")):
    _rate_limit(me["tg"], "write")
    return ok(await _act(adv.update_settings(
        me["user"], me["tg"], enabled_=body.enabled, summasiz=body.summasiz,
        prompt_day_=body.prompt_day, pay_day_=body.pay_day, amounts=body.amounts)))


# ================= 💼 VAKANSIYALAR (HR) =================
class VacancyBody(BaseModel):
    title: Optional[str] = Field(None, max_length=120)
    branch_id: Optional[int] = None
    job_type: Optional[str] = Field(None, max_length=120)
    shift: Optional[str] = Field(None, max_length=120)
    salary: Optional[str] = Field(None, max_length=120)
    work_time: Optional[str] = Field(None, max_length=120)
    staff_count: Optional[str] = Field(None, max_length=20)
    experience: Optional[str] = Field(None, max_length=300)
    requirements: Optional[str] = Field(None, max_length=1500)
    responsibilities: Optional[str] = Field(None, max_length=1500)
    conditions: Optional[str] = Field(None, max_length=1500)
    active: Optional[bool] = Field(None, description="Faqat yaratishda: darhol e'lon qilinsinmi")


class ActiveBody(BaseModel):
    active: bool


@router.get("/hr/vacancies", summary="HR: vakansiyalar (faol / yopilgan / hammasi)")
async def hr_vacancies(status: str = Query("active", max_length=10), me=section("hr")):
    return ok(await _act(vac.list_all(me["user"], status)))


@router.get("/hr/vacancies/options", summary="HR: vakansiya formasi uchun variantlar")
async def hr_vacancy_options(me=section("hr")):
    return ok(await _act(vac.options(me["user"])))


@router.get("/hr/vacancies/{vid}", summary="HR: vakansiya tafsiloti")
async def hr_vacancy(vid: int, me=section("hr")):
    return ok(await _act(vac.detail(me["user"], vid)))


@router.post("/hr/vacancies", summary="HR: yangi vakansiya")
async def hr_vacancy_create(body: VacancyBody, me=section("hr")):
    _rate_limit(me["tg"], "write")
    data = body.model_dump(exclude={"active"})
    return ok(await _act(vac.create(_bot(), me["user"], me["tg"], data,
                                    active=True if body.active is None else body.active)))


@router.put("/hr/vacancies/{vid}", summary="HR: vakansiyani tahrirlash (faqat yuborilgan maydonlar)")
async def hr_vacancy_update(vid: int, body: VacancyBody, me=section("hr")):
    _rate_limit(me["tg"], "write")
    data = body.model_dump(exclude={"active"}, exclude_unset=True)
    return ok(await _act(vac.update(me["user"], me["tg"], vid, data)))


@router.post("/hr/vacancies/{vid}/active", summary="HR: vakansiyani ochish / yopish")
async def hr_vacancy_active(vid: int, body: ActiveBody, me=section("hr")):
    _rate_limit(me["tg"], "write")
    return ok(await _act(vac.set_active(me["user"], me["tg"], vid, body.active)))


@router.delete("/hr/vacancies/{vid}", summary="HR: vakansiyani o'chirish (arizasi yo'q bo'lsa)")
async def hr_vacancy_delete(vid: int, me=section("hr")):
    _rate_limit(me["tg"], "write")
    return ok(await _act(vac.delete(me["user"], me["tg"], vid)))


# ================= 🔍 UMUMIY QIDIRUV =================
@router.get("/search", summary="🔍 Xodim, ariza va vakansiya bo'yicha qidiruv")
async def search(q_: str = Query(..., alias="q", max_length=100), me=Depends(current_user)):
    _rate_limit(me["tg"], "search")
    return ok(await _act(search_svc.search(me["user"], q_)))


# ================= 🎂 TUG'ILGAN KUNLAR =================
class GreetBody(BaseModel):
    text: Optional[str] = Field(None, max_length=bday.MAX_TEXT)


@router.get("/birthdays", summary="🎂 Yaqin tug'ilgan kunlar (rahbar — o'z filiali)")
async def birthdays(days: int = Query(30, ge=1, le=120), me=Depends(current_user)):
    return ok(await _act(bday.upcoming(me["user"], days)))


@router.post("/birthdays/{uid}/greet", summary="🎉 Xodimni bot orqali tabriklash")
async def birthday_greet(uid: int, body: GreetBody, me=Depends(current_user)):
    _rate_limit(me["tg"], "write")
    return ok(await _act(bday.greet(_bot(), me["user"], me["tg"], uid, body.text)))
