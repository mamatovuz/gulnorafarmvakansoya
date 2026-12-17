"""Telegram Mini App — rol panellari (3-bosqich): HR, Moliya, Direktor, Admin, IT,
Texnik. Hammasi /api/v1/app/{bo'lim}/* ostida.

Kirish va ruxsat: `current_user` (Telegram imzolagan initData) + rol
`PANEL_SECTIONS` bo'yicha SERVERDA tekshiriladi; filial cheklovi (direktor,
texnik) servislarda. Mijoz yuborgan ID larga ishonilmaydi — har amal bazadagi
yozuvning o'zidan tekshiriladi.

Mantiq botdan nusxa emas: `services/*_panel.py`, `services/finance.py`,
`services/director.py` — bot handlerlari ham shularni chaqiradi. Yozuvlar
atomik (claim_request va boshq.), shuning uchun botdagi tugma va Mini App
tugmasi bir vaqtda bosilsa ham amal bir marta bajariladi (ikkinchisi 409).
"""
import logging
from typing import Optional
from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from pydantic import BaseModel, Field
from starlette.responses import Response

from api.core import ApiError, ok
from api.routers import miniapp as base
from api.routers.miniapp import PANEL_SECTIONS, _http_error, _rate_limit, current_user
from database import queries as q
from database.db import ROLE_ADMIN
from services import admin_panel, director, finance, hiring, hr_panel, it_panel, tech_panel
from services import manager as mgr
from services.manager import ActionError
from utils import safe_send

router = APIRouter(prefix="/app", tags=["Mini App panels"])
logger = logging.getLogger("hrbot.api.miniapp.panels")

# Excel hisobot og'ir (openpyxl) — alohida, qattiqroq chegara
base.RATE_LIMITS.setdefault("report", (30, 600))
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


# API ruxsati bosh sahifa plitkalaridan (PANEL_SECTIONS) kengroq bo'lgan guruhlar.
# Direktor administratorning barcha funksiyalaridan foydalanadi — ular «📈 Direktor
# panel» ichida (alohida «👑 Administrator» plitkasi chiqmaydi).
# «staff» — xodimlarni boshqarish (rol/maqom/filial/oylik/hujjat) va anketa sozlamalari.
SECTION_ACCESS = {
    "admin": ("admin", "director"),
    "staff": ("hr", "admin", "director"),
    # 🔎 xodim qidiruvi filtrlari — xodimlar ro'yxati bor barcha panellar
    "people": ("hr", "admin", "director", "accountant"),
}


def emp_filters(q_: Optional[str] = Query(None, alias="q", max_length=100),
                branch_id: Optional[int] = Query(None, ge=0, description="0 — filiali yo'qlar"),
                role: Optional[str] = Query(None, max_length=20),
                status: Optional[str] = Query(None, max_length=20, description="regular / trial / learner"),
                uniform: Optional[str] = Query(None, max_length=20, description="yes / no / unknown"),
                diploma: Optional[str] = Query(None, max_length=20, description="yes / no / unknown")):
    """Botdagi «🔍 Xodim qidirish» filtrlari: matn, filial, lavozim + maqom, forma, diplom."""
    return {"text": q_, "branch_id": branch_id, "role": role, "status": status,
            "uniform": uniform, "diploma": diploma}


def section(name):
    """Bo'lim ruxsati: foydalanuvchi roli PANEL_SECTIONS[name] (yoki SECTION_ACCESS) ichida."""
    roles = SECTION_ACCESS.get(name) or PANEL_SECTIONS[name]

    async def dep(me=Depends(current_user)):
        if (me["user"].get("role") or "") not in roles:
            raise ApiError(403, "forbidden", "Bu bo'limga ruxsat yo'q.")
        return me
    return Depends(dep)


async def _act(coro):
    try:
        return await coro
    except ActionError as e:
        raise _http_error(e)


def _bot():
    return base.get_bot()   # testlarda almashtiriladi (miniapp.get_bot)


def _write(me, bucket="write"):
    _rate_limit(me["tg"], bucket)


# ================= SO'ROV TANALARI =================
class ReasonBody(BaseModel):
    reason: str = Field(..., max_length=1000)


class DecisionBody(BaseModel):
    approve: bool
    reason: Optional[str] = Field(None, max_length=1000)


class RaiseBody(BaseModel):
    action: str = Field(..., max_length=10)
    value: Optional[str] = Field(None, max_length=1000)


class ArrivalBody(BaseModel):
    arrived: bool


class AppRejectBody(BaseModel):
    template: Optional[str] = Field(None, max_length=40)
    reason: Optional[str] = Field(None, max_length=1000)


class RoleBody(BaseModel):
    role: str = Field(..., max_length=20)


class StatusBody(BaseModel):
    status: str = Field(..., max_length=20)


class BranchBody(BaseModel):
    branch_id: int


class FineBody(BaseModel):
    user_id: int
    amount: str = Field(..., max_length=40)
    reason: str = Field(..., max_length=500)


class RangeBody(BaseModel):
    months: Optional[int] = None
    date_from: Optional[str] = Field(None, max_length=10)
    date_to: Optional[str] = Field(None, max_length=10)


class ProfileUpdateBody(BaseModel):
    scope: str = Field(..., max_length=10)
    branch_id: Optional[int] = None
    user_id: Optional[int] = None


class NameBody(BaseModel):
    name: str = Field(..., max_length=120)


class FinishBody(BaseModel):
    cost: Optional[str] = Field(None, max_length=30)
    photo: Optional[str] = Field(None, max_length=base.MAX_UPLOAD_B64,
                                 description="Natija rasmi, base64 (ixtiyoriy, maks. 8 MB)")


class RateBody(BaseModel):
    stars: int
    review: Optional[str] = Field(None, max_length=1000)


# =====================================================================
#                                HR
# =====================================================================
@router.get("/hr", summary="HR: kutayotgan ishlar soni + filiallar")
async def hr_home(me=section("hr")):
    return ok(await hr_panel.dashboard())


@router.get("/hr/staff-regs", summary="HR: xodim so'rovlari (new / handled / missing)")
async def hr_staff_regs(kind: str = "new", me=section("hr")):
    return ok(await hr_panel.staff_regs(kind))


@router.get("/hr/staff-regs/{rid}", summary="HR: xodim so'rovi tafsiloti")
async def hr_staff_reg(rid: int, me=section("hr")):
    return ok(await _act(hr_panel.staff_reg_detail(rid)))


@router.post("/hr/staff-regs/{rid}/approve", summary="HR: xodim so'rovini tasdiqlash")
async def hr_staff_reg_approve(rid: int, me=section("hr")):
    _write(me)
    return ok(await _act(hr_panel.approve_staff_reg(_bot(), me["user"], me["tg"], rid)))


@router.post("/hr/staff-regs/{rid}/reject", summary="HR: xodim so'rovini rad etish")
async def hr_staff_reg_reject(rid: int, body: ReasonBody, me=section("hr")):
    _write(me)
    return ok(await _act(hr_panel.reject_staff_reg(_bot(), me["user"], me["tg"], rid,
                                                   body.reason)))


@router.get("/hr/requests", summary="HR: ochiq so'rovlar (ish vaqti, filial, maosh, dam)")
async def hr_requests(me=section("hr")):
    return ok(await hr_panel.pending_requests())


@router.post("/hr/work-hours/{rid}", summary="HR: ish vaqti so'rovi — tasdiq / rad")
async def hr_work_hours(rid: int, body: DecisionBody, me=section("hr")):
    _write(me)
    res = await _act(hr_panel.decide_work_hours(_bot(), me["user"], me["tg"], rid,
                                                body.approve, reason=body.reason))
    return ok({"id": rid, "status": res["status"], "hours": res["hours"]})


@router.post("/hr/transfers/{rid}", summary="HR: filial o'zgartirish so'rovi — tasdiq / rad")
async def hr_transfer(rid: int, body: DecisionBody, me=section("hr")):
    _write(me)
    res = await _act(hr_panel.decide_transfer(_bot(), me["user"], me["tg"], rid, body.approve))
    return ok({"id": rid, "status": res["status"]})


@router.post("/hr/raises/{rid}", summary="HR: maosh so'rovi — approve / reject / offer")
async def hr_raise(rid: int, body: RaiseBody, me=section("hr")):
    _write(me)
    res = await _act(hr_panel.decide_raise(_bot(), me["user"], me["tg"], rid, body.action,
                                           value=body.value))
    return ok({"id": rid, "status": res["status"]})


@router.post("/hr/dayoff/{rid}", summary="HR: dam olish kunini almashtirish — tasdiq / rad")
async def hr_dayoff(rid: int, body: DecisionBody, me=section("hr")):
    _write(me)
    await _act(mgr.decide_dayoff_request(_bot(), me["user"], me["tg"], rid, body.approve))
    return ok({"id": rid, "status": "approved" if body.approve else "rejected"})


@router.get("/hr/probations", summary="HR: sinov paneli (toifalar bo'yicha)")
async def hr_probations(branch_id: Optional[int] = None, me=section("hr")):
    buckets = await hr_panel.probation_buckets(branch_id=branch_id)
    data = {k: [hr_panel.probation_brief(p) for p in rows[:100]] for k, rows in buckets.items()}
    data["counts"] = {k: len(rows) for k, rows in buckets.items()}
    return ok(data)


@router.post("/hr/probations/{pid}/permanent", summary="HR: doimiy xodim qilish")
async def hr_probation_permanent(pid: int, me=section("hr")):
    _write(me)
    await _act(hr_panel.make_permanent(_bot(), me["user"], me["tg"], pid))
    return ok({"id": pid, "status": "passed"})


@router.post("/hr/probations/{pid}/nudge", summary="HR: «Ishga keldi?» ni rahbarga qayta yuborish")
async def hr_probation_nudge(pid: int, me=section("hr")):
    _write(me)
    return ok({"id": pid, "sent": await _act(hr_panel.nudge_manager(_bot(), me["user"], pid))})


@router.post("/hr/probations/{pid}/arrival", summary="HR: ishga keldi / kelmadi")
async def hr_probation_arrival(pid: int, body: ArrivalBody, me=section("hr")):
    _write(me)
    await _act(mgr.decide_probation_arrival(_bot(), me["user"], me["tg"], pid, body.arrived))
    return ok({"id": pid, "arrived": body.arrived})


@router.get("/hr/employees", summary="HR: xodimlarni qidirish (filtrlar bilan)")
async def hr_employees(f: dict = Depends(emp_filters), me=section("staff")):
    return ok(await _act(hr_panel.search_employees(**f)))


@router.get("/employee-filters", summary="Xodim qidiruvi filtrlari: lavozim, maqom, forma, diplom, filial")
async def employee_filters(me=section("people")):
    return ok(await hr_panel.employee_filter_options())


@router.get("/hr/employee-options", summary="HR: rol / maqom / filial variantlari")
async def hr_employee_options(me=section("staff")):
    return ok({"roles": admin_panel.role_options(), "statuses": admin_panel.status_options(),
               "branches": [{"id": b["id"], "name": b["name"]} for b in await q.list_branches()]})


@router.get("/hr/employees/{uid}", summary="HR: xodim profili")
async def hr_employee(uid: int, me=section("staff")):
    return ok(await _act(hr_panel.employee_detail(uid)))


@router.post("/hr/employees/{uid}/role", summary="HR/Admin: rolni o'zgartirish")
async def hr_employee_role(uid: int, body: RoleBody, me=section("staff")):
    _write(me)
    return ok(await _act(admin_panel.set_role(_bot(), me["user"], me["tg"], uid, body.role)))


@router.post("/hr/employees/{uid}/status", summary="HR/Admin: maqomni o'zgartirish")
async def hr_employee_status(uid: int, body: StatusBody, me=section("staff")):
    _write(me)
    return ok(await _act(admin_panel.set_status(_bot(), me["user"], me["tg"], uid,
                                                body.status)))


@router.post("/hr/employees/{uid}/branch", summary="HR/Admin: boshqa filialga ko'chirish")
async def hr_employee_branch(uid: int, body: BranchBody, me=section("staff")):
    _write(me)
    return ok(await _act(admin_panel.set_branch(_bot(), me["user"], me["tg"], uid,
                                                body.branch_id)))


@router.get("/hr/dismissed", summary="HR: ishdan bo'shaganlar (ko'rish)")
async def hr_dismissed(q_: Optional[str] = Query(None, alias="q", max_length=100),
                       branch_id: Optional[int] = None, me=section("hr")):
    return ok(await hr_panel.dismissed(q_, branch_id))


@router.get("/hr/applications", summary="HR: arizalar (AI bali bilan; sort=score — ball bo'yicha)")
async def hr_applications(status: str = "new", sort: Optional[str] = None,
                          ai_filter: Optional[str] = Query(None, alias="ai"),
                          me=section("hr")):
    from database import ai_queries as aq
    items = await hr_panel.applications(status)
    amap = await aq.ai_map_for_apps([a["id"] for a in items])
    for a in items:
        m = amap.get(a["id"]) or {}
        a["ai_score"] = m.get("score") if m.get("status") == "evaluated" else None
        a["ai_verdict"] = m.get("verdict") if m.get("status") == "evaluated" else None
        a["ai_status"] = m.get("status")
    if ai_filter == "strong":
        items = [a for a in items if a["ai_verdict"] == "strong"]
    elif ai_filter == "scored":
        items = [a for a in items if a["ai_score"] is not None]
    if sort == "score":
        items.sort(key=lambda a: (a["ai_score"] is None, -(a["ai_score"] or 0), -a["id"]))
    return ok(items)


@router.get("/hr/applications/{aid}", summary="HR: ariza tafsiloti + tayyor rad javoblari")
async def hr_application(aid: int, me=section("hr")):
    data = await _act(hr_panel.application_detail(aid))
    data["reject_templates"] = hr_panel.reject_templates()
    return ok(data)


@router.post("/hr/applications/{aid}/reject", summary="HR: arizani rad etish")
async def hr_application_reject(aid: int, body: AppRejectBody, me=section("hr")):
    _write(me)
    return ok(await _act(hr_panel.reject_application(_bot(), me["user"], me["tg"], aid,
                                                     template=body.template,
                                                     reason=body.reason)))


# ---------- Arizadan ishga qabulgacha (services/hiring.py — bot bilan umumiy) ----------
class InterviewBody(BaseModel):
    date: str = Field(..., max_length=40)
    time: str = Field(..., max_length=20)
    location: str = Field(..., max_length=300)
    comment: Optional[str] = Field(None, max_length=1000)


class AttendanceBody(BaseModel):
    came: bool


class AmountBody(BaseModel):
    amount: str = Field(..., max_length=100)


class TextBody(BaseModel):
    text: str = Field(..., max_length=3500)


class AcceptBody(BaseModel):
    kind: str = Field(..., max_length=10)
    branch_id: Optional[int] = None
    start_date: str = Field(..., max_length=20)
    shift: int = Field(..., ge=0, le=10)
    days: Optional[int] = Field(None, ge=1, le=365)
    reaccept: bool = False


class DaysBody(BaseModel):
    days: int = Field(..., ge=1, le=365)


class RehireBody(BaseModel):
    branch_id: int
    salary: str = Field(..., max_length=100)


class SalaryBody(BaseModel):
    value: str = Field(..., max_length=100)
    action: str = Field("set", max_length=10)


@router.post("/hr/applications/{aid}/wait", summary="HR: ⏳ kutuvchilar bazasiga qo'shish")
async def hr_application_wait(aid: int, me=section("hr")):
    _write(me)
    return ok(await _act(hiring.wait_application(_bot(), me["user"], me["tg"], aid)))


@router.post("/hr/applications/{aid}/interview", summary="HR: 📅 suhbatga chaqirish")
async def hr_application_interview(aid: int, body: InterviewBody, me=section("hr")):
    _write(me)
    return ok(await _act(hiring.invite_interview(_bot(), me["user"], me["tg"], aid, body.date,
                                                 body.time, body.location, body.comment)))


@router.post("/hr/interviews/{iid}/attendance", summary="HR: suhbatga ✅ keldi / ❌ kelmadi")
async def hr_interview_attendance(iid: int, body: AttendanceBody, me=section("hr")):
    _write(me)
    return ok(await _act(hiring.mark_interview(_bot(), me["user"], me["tg"], iid,
                                               "came" if body.came else "absent")))


@router.post("/hr/applications/{aid}/salary-offer", summary="HR: 💰 nomzodga oylik taklifi")
async def hr_application_salary_offer(aid: int, body: AmountBody, me=section("hr")):
    _write(me)
    return ok(await _act(hiring.offer_salary(_bot(), me["user"], me["tg"], aid, body.amount)))


@router.post("/hr/applications/{aid}/salary-agree",
             summary="HR: nomzod taklif qilgan oylikka ✅ rozi bo'lish")
async def hr_application_salary_agree(aid: int, me=section("hr")):
    _write(me)
    return ok(await _act(hiring.agree_salary(_bot(), me["user"], me["tg"], aid)))


@router.post("/hr/applications/{aid}/accept",
             summary="HR: ✅ ishga / 🧪 sinovga / 🎓 o'rganuvchi qabul (yoki 🔄 boshidan)")
async def hr_application_accept(aid: int, body: AcceptBody, me=section("hr")):
    _write(me)
    res = await _act(hiring.accept_application(
        _bot(), me["user"], me["tg"], aid, body.kind, branch_id=body.branch_id,
        start_date=body.start_date, shift=body.shift, days=body.days, reaccept=body.reaccept))
    return ok(res)


@router.post("/hr/applications/{aid}/comment", summary="HR: 📝 ichki izoh")
async def hr_application_comment(aid: int, body: TextBody, me=section("hr")):
    _write(me)
    return ok(await _act(hiring.set_comment(me["user"], me["tg"], aid, body.text)))


@router.post("/hr/applications/{aid}/favorite", summary="HR: ⭐ saralanganlarga qo'shish / olish")
async def hr_application_favorite(aid: int, me=section("hr")):
    _write(me)
    return ok(await _act(hiring.toggle_favorite(me["user"], aid)))


@router.post("/hr/applications/{aid}/message", summary="HR: 💬 nomzodga xabar")
async def hr_application_message(aid: int, body: TextBody, me=section("hr")):
    _write(me)
    return ok(await _act(hiring.message_candidate(_bot(), me["user"], me["tg"], aid,
                                                  body.text)))


@router.post("/hr/applications/{aid}/send-card",
             summary="HR: ariza kartochkasi + rezyumeni bot chatiga yuborish")
async def hr_application_send_card(aid: int, me=section("hr")):
    _write(me)
    return ok(await _act(hiring.send_application_card(_bot(), me["user"], me["tg"], aid)))


@router.post("/hr/probations/{pid}/extend", summary="HR: 🔁 sinov muddatini uzaytirish")
async def hr_probation_extend(pid: int, body: DaysBody, me=section("hr")):
    _write(me)
    res = await _act(hiring.extend_probation(_bot(), me["user"], me["tg"], pid, body.days))
    return ok({"id": pid, "added": res["added"], "end_date": res["end_date"],
               "probation": res["brief"]})


@router.post("/hr/dismissed/{did}/rehire", summary="HR: ♻️ ishga qayta olish")
async def hr_dismissed_rehire(did: int, body: RehireBody, me=section("hr")):
    _write(me)
    return ok(await _act(hiring.rehire(_bot(), me["user"], me["tg"], did, body.branch_id,
                                       body.salary)))


@router.post("/hr/employees/{uid}/salary", summary="HR: 💰 oylik belgilash")
async def hr_employee_salary(uid: int, body: SalaryBody, me=section("staff")):
    _write(me)
    return ok(await _act(hiring.set_monthly_salary(_bot(), me["user"], me["tg"], uid,
                                                   body.value)))


@router.post("/hr/employees/{uid}/documents",
             summary="HR: 🪪 pasport/diplomni bot chatiga yuborish (maxfiy)")
async def hr_employee_documents(uid: int, me=section("staff")):
    _write(me)
    return ok(await _act(hiring.send_employee_documents(_bot(), me["user"], me["tg"], uid)))


@router.post("/hr/staff-regs/{rid}/documents",
             summary="HR: 🪪 xodim so'rovidagi hujjatlarni bot chatiga yuborish")
async def hr_staff_reg_documents(rid: int, me=section("hr")):
    _write(me)
    return ok(await _act(hiring.send_staff_reg_documents(_bot(), me["user"], me["tg"], rid)))


@router.get("/hr/manager-requests", summary="HR: rahbar so'rovlari (xodim kerak / texnik)")
async def hr_manager_requests(status: str = "new", me=section("hr")):
    return ok(await _act(hr_panel.manager_requests(status)))


@router.post("/hr/manager-requests/{rid}",
             summary="HR: rahbar so'rovi — qabul (vakansiya / texnikka) yoki yopish")
async def hr_manager_request_decide(rid: int, body: DecisionBody, me=section("hr")):
    _write(me)
    res = await _act(hr_panel.decide_manager_request(_bot(), me["user"], me["tg"], rid,
                                                     body.approve))
    return ok({k: v for k, v in res.items() if k != "extra"})


class BroadcastBody(BaseModel):
    target: str = Field(..., max_length=20)
    text: str = Field(..., max_length=3500)
    branch_id: Optional[int] = None
    trust: bool = False


@router.post("/hr/broadcast", summary="HR: 📢 xabarnoma / 🔐 ishonch xabari (fonda yuboriladi)")
async def hr_broadcast(body: BroadcastBody, tasks: BackgroundTasks, me=section("hr")):
    _rate_limit(me["tg"], "submit")
    job = await _act(hr_panel.prepare_broadcast(me["user"], body.target, body.text,
                                                branch_id=body.branch_id, trust=body.trust))
    # Ko'p qabul qiluvchi bo'lsa yuborish vaqt oladi — javob darhol qaytadi,
    # natija HR ning bot chatiga yoziladi
    tasks.add_task(hr_panel.run_broadcast, _bot(), me["user"], me["tg"], job)
    return ok({"queued": job["count"], "label": job["label"], "trust": bool(job["notice_id"])})


# =====================================================================
#                             MOLIYA
# =====================================================================
@router.get("/finance", summary="Moliya: jarimalar holati (soni va summasi)")
async def finance_home(scope: str = "cur", me=section("finance")):
    return ok(await finance.overview(scope))


@router.get("/finance/fines", summary="Moliya: jarimalar ro'yxati (sahifalab)")
async def finance_fines(status: str = "pending", scope: str = "cur", page: int = 0,
                        me=section("finance")):
    return ok(await _act(finance.list_fines(status, scope, page)))


@router.get("/finance/fines/{fid}", summary="Moliya: jarima tafsiloti")
async def finance_fine(fid: int, me=section("finance")):
    return ok(await _act(finance.fine_detail(fid)))


@router.post("/finance/fines/{fid}/execute", summary="Moliya: ✅ ijro etildi")
async def finance_fine_execute(fid: int, me=section("finance")):
    _write(me)
    return ok(finance.fine_brief(await _act(finance.execute(_bot(), me["user"], me["tg"],
                                                            fid))))


@router.post("/finance/fines/{fid}/cancel", summary="Moliya: 🚫 bekor qilish (sabab bilan)")
async def finance_fine_cancel(fid: int, body: ReasonBody, me=section("finance")):
    _write(me)
    return ok(finance.fine_brief(await _act(finance.cancel(_bot(), me["user"], me["tg"], fid,
                                                           body.reason))))


@router.get("/finance/digest", summary="Moliya: 10 kunlik jarimalar ro'yxati")
async def finance_digest(start: Optional[str] = Query(None, max_length=10),
                         me=section("finance")):
    return ok(await _act(finance.digest(start)))


@router.post("/finance/digest/{uid}/execute", summary="Moliya: xodimning 10 kunlikdagi "
                                                      "kutilayotgan jarimalarini ijro etish")
async def finance_digest_execute(uid: int, start: Optional[str] = Query(None, max_length=10),
                                 me=section("finance")):
    _write(me)
    done = await _act(finance.execute_person(_bot(), me["user"], me["tg"], start, uid))
    return ok({"user_id": uid, "executed": done})


@router.get("/finance/employees", summary="Moliya: xodim qidirish (filtrlar bilan)")
async def finance_employees(f: dict = Depends(emp_filters), me=section("finance")):
    return ok(await _act(hr_panel.search_employees(**f)))


@router.get("/finance/employees/{uid}/salary", summary="Moliya: yakuniy oylik hisobi")
async def finance_salary(uid: int, me=section("finance")):
    return ok(await _act(finance.final_salary(uid)))


@router.post("/finance/employees/{uid}/salary/send", summary="Moliya: oylik hisobotini xodimga")
async def finance_salary_send(uid: int, me=section("finance")):
    _write(me)
    await _act(finance.send_salary_report(_bot(), me["user"], me["tg"], uid))
    return ok({"sent": True})


@router.post("/finance/employees/{uid}/salary/set",
             summary="Moliya: 💰 oylik belgilash / ⬆️ oshirish")
async def finance_salary_set(uid: int, body: SalaryBody, me=section("finance")):
    _write(me)
    action = "raise" if body.action == "raise" else "set"
    return ok(await _act(hiring.set_monthly_salary(_bot(), me["user"], me["tg"], uid,
                                                   body.value, action=action)))


@router.get("/finance/advances", summary="Moliya: avans oluvchilar (karta yashirin)")
async def finance_advances(me=section("finance")):
    return ok(await finance.advances())


@router.post("/finance/advances/send", summary="Moliya: avans Excel ro'yxatini chatga")
async def finance_advances_send(me=section("finance")):
    _write(me, "report")
    return ok({"count": await _act(finance.send_advances_xlsx(_bot(), me["user"], me["tg"]))})


# ---------------- Excel hisobotlar (direktor + moliya) ----------------
def _range(months, date_from, date_to):
    try:
        return director.parse_range(months, date_from, date_to)
    except ActionError as e:
        raise _http_error(e)


def _check_report(me, kind):
    if not director.report_allowed(me["user"].get("role"), kind):
        raise ApiError(403, "forbidden", "Bu hisobotga ruxsat yo'q.")


async def _report_file(me, kind, months, date_from, date_to):
    _check_report(me, kind)
    if kind == "all":
        raise ApiError(422, "invalid", "Bir nechta hisobot — «Chatga yuborish» orqali oling.")
    _write(me, "report")
    rng = _range(months, date_from, date_to)
    data, filename, _summary = await director.build_report(kind, rng)
    ascii_name = "".join(c if c.isascii() and (c.isalnum() or c in "._-") else "_"
                         for c in filename)
    await q.add_log(me["tg"], me["user"].get("full_name") or "?", "excel_hisobot",
                    f"{kind}: {rng.since}..{rng.end:%Y-%m-%d} (ilova, yuklab olish)")
    return Response(content=data, media_type=XLSX, headers={
        "Content-Disposition": f"attachment; filename=\"{ascii_name}\"; "
                               f"filename*=UTF-8''{quote(filename)}"})


async def _report_send(me, kind, body):
    _check_report(me, kind)
    _write(me, "report")
    rng = _range(body.months, body.date_from, body.date_to)
    return ok({"sent": await _act(director.send_report(_bot(), me["user"], me["tg"], kind,
                                                       rng))})


@router.get("/finance/reports", summary="Moliya: Excel hisobot turlari")
async def finance_reports(me=section("finance")):
    return ok(director.report_kinds(me["user"].get("role")))


@router.get("/finance/reports/{kind}/file", summary="Moliya: Excel hisobotni yuklab olish")
async def finance_report_file(kind: str, months: Optional[int] = None,
                              date_from: Optional[str] = Query(None, alias="from", max_length=10),
                              date_to: Optional[str] = Query(None, alias="to", max_length=10),
                              me=section("finance")):
    return await _report_file(me, kind, months, date_from, date_to)


@router.post("/finance/reports/{kind}/send", summary="Moliya: Excel hisobotni chatga yuborish")
async def finance_report_send(kind: str, body: RangeBody, me=section("finance")):
    return await _report_send(me, kind, body)


# =====================================================================
#                             DIREKTOR
# =====================================================================
@router.get("/director", summary="Direktor: statistika")
async def director_home(me=section("director")):
    data = await director.stats()
    data["scope_branch"] = await director.branch_scope(me["user"])
    return ok(data)


@router.get("/director/analytics", summary="Direktor: 📊 analitika — ko'rsatkichlar, tendensiya, "
                                           "voronka, filiallar holati, xulosalar (AI'siz)")
async def director_analytics(months: int = Query(6, ge=3, le=12), me=section("director")):
    from services import analytics
    return ok(await analytics.dashboard(me["user"], months))


@router.get("/director/branches", summary="Direktor: filiallar kesimi va reyting")
async def director_branches(me=section("director")):
    return ok(await director.branches())


@router.get("/director/employees", summary="Direktor: xodimlar (filial cheklovi bilan)")
async def director_employees(f: dict = Depends(emp_filters), me=section("director")):
    return ok(await _act(director.search(me["user"], **f)))


@router.get("/director/employees/{uid}", summary="Direktor: xodim profili")
async def director_employee(uid: int, me=section("director")):
    return ok(await _act(director.profile(me["user"], uid)))


@router.post("/director/employees/{uid}/documents",
             summary="Direktor: 🪪 pasport/diplomni bot chatiga yuborish (o'z filiallari)")
async def director_employee_documents(uid: int, me=section("director")):
    _write(me)
    return ok(await _act(hiring.send_employee_documents(_bot(), me["user"], me["tg"], uid)))


@router.get("/director/fines", summary="Direktor: jarimalar holati (faqat ko'rish)")
async def director_fines(scope: str = "cur", me=section("director")):
    return ok(await finance.overview(scope))


@router.get("/director/fines/list", summary="Direktor: jarimalar ro'yxati (faqat ko'rish)")
async def director_fines_list(status: str = "pending", scope: str = "cur", page: int = 0,
                              me=section("director")):
    return ok(await _act(finance.list_fines(status, scope, page)))


@router.get("/director/fine-targets", summary="Direktor: jarima bo'limlari")
async def director_fine_targets(me=section("director")):
    return ok(director.fine_targets())


@router.get("/director/fine-targets/{category}", summary="Direktor: bo'lim xodimlari")
async def director_fine_people(category: str, me=section("director")):
    return ok(await _act(director.fine_people(category)))


@router.post("/director/fines", summary="Direktor: 💸 jarima qo'llash")
async def director_fine(body: FineBody, me=section("director")):
    _write(me)
    res = await _act(director.create_fine(_bot(), me["user"], me["tg"], body.user_id,
                                          body.amount, body.reason))
    return ok({"id": res["id"], "amount": res["amount"]})


@router.get("/director/reports", summary="Direktor: Excel hisobot turlari")
async def director_reports(me=section("director")):
    return ok(director.report_kinds(me["user"].get("role")))


@router.get("/director/reports/{kind}/file", summary="Direktor: Excel hisobotni yuklab olish")
async def director_report_file(kind: str, months: Optional[int] = None,
                               date_from: Optional[str] = Query(None, alias="from", max_length=10),
                               date_to: Optional[str] = Query(None, alias="to", max_length=10),
                               me=section("director")):
    return await _report_file(me, kind, months, date_from, date_to)


@router.post("/director/reports/{kind}/send", summary="Direktor: Excel hisobotni chatga yuborish")
async def director_report_send(kind: str, body: RangeBody, me=section("director")):
    return await _report_send(me, kind, body)


# =====================================================================
#                              ADMIN
# =====================================================================
@router.get("/admin", summary="Admin: umumiy statistika")
async def admin_home(me=section("admin")):
    return ok(await admin_panel.stats())


@router.get("/admin/branches", summary="Admin: filiallar (xodimlar soni bilan)")
async def admin_branches(me=section("admin")):
    return ok(await admin_panel.branches())


@router.post("/admin/branches/{bid}/dayoff-report",
             summary="Admin: filialni dam olish hisobotiga kiritish / chiqarish")
async def admin_branch_dayoff(bid: int, me=section("admin")):
    _write(me)
    return ok(await _act(admin_panel.toggle_dayoff_report(me["user"], me["tg"], bid)))


@router.get("/admin/profile-update", summary="Admin: ma'lumot yangilash qamrovlari va holati")
async def admin_profile_update_info(me=section("admin")):
    return ok(await admin_panel.profile_update_info())


@router.post("/admin/profile-update", summary="Admin: 🔄 ma'lumotlarni yangilash so'rovi")
async def admin_profile_update(body: ProfileUpdateBody, background: BackgroundTasks,
                               me=section("admin")):
    _write(me, "submit")
    ref = body.branch_id if body.scope == "branch" else body.user_id
    total, tg_ids, label = await _act(admin_panel.start_profile_update(me["user"], body.scope,
                                                                       ref))
    # Xabarlar javobdan KEYIN, pauza bilan yuboriladi (yuzlab xodim bo'lsa ham
    # so'rov kutib qolmaydi)
    background.add_task(admin_panel.send_profile_update, _bot(), tg_ids, label, total,
                        me["tg"], me["user"].get("full_name"))
    return ok({"scope": body.scope, "label": label, "total": total})


# ---------- 👁 Kim yangiladi / kim yo'q · ⏰ eslatma · 🚫 bekor (admin va HR) ----------
class RemindBody(BaseModel):
    user_id: Optional[int] = None
    branch_id: Optional[int] = None


async def _update_tracker(me, state, branch_id, q_text):
    return ok(await _act(admin_panel.profile_update_tracker(me["user"], state, branch_id, q_text)))


async def _update_remind(me, body, background):
    # Bittaga — oddiy limit (birma-bir eslatish mumkin); ommaviy — qattiqroq limit
    _write(me, "write" if body.user_id else "submit")
    targets, label = await _act(admin_panel.remind_profile_update(
        me["user"], me["tg"], user_id=body.user_id, branch_id=body.branch_id))
    if body.user_id:
        # Bitta xodim — darhol yuboriladi: yetib bordimi, javobda aytiladi
        sent = await admin_panel.send_profile_reminders(_bot(), targets)
        return ok({"label": label, "total": len(targets), "delivered": bool(sent), "queued": False})
    background.add_task(admin_panel.send_profile_reminders, _bot(), targets)
    return ok({"label": label, "total": len(targets), "queued": True})


async def _update_cancel(me, uid):
    _write(me)
    res = await _act(admin_panel.cancel_profile_update(me["user"], me["tg"], uid))
    if res.get("tg_id"):
        await safe_send(_bot(), res["tg_id"], admin_panel.PROFILE_UPDATE_CANCELLED_TEXT)
    return ok({"user_id": uid, "cancelled": True})


@router.get("/admin/profile-update/tracker",
            summary="Admin: kim yangiladi / kim yangilamadi (filial kesimi bilan)")
async def admin_update_tracker(state: str = Query("waiting", max_length=10),
                               branch_id: Optional[int] = None,
                               q_text: Optional[str] = Query(None, alias="q", max_length=100),
                               me=section("admin")):
    return await _update_tracker(me, state, branch_id, q_text)


@router.post("/admin/profile-update/remind",
             summary="Admin: ⏰ yangilamaganlarga eslatma (bitta / filial / hammasi)")
async def admin_update_remind(body: RemindBody, background: BackgroundTasks, me=section("admin")):
    return await _update_remind(me, body, background)


@router.post("/admin/profile-update/{uid}/cancel", summary="Admin: 🚫 yangilash so'rovini bekor qilish")
async def admin_update_cancel(uid: int, me=section("admin")):
    return await _update_cancel(me, uid)


@router.get("/hr/profile-update/tracker", summary="HR: kim yangiladi / kim yangilamadi")
async def hr_update_tracker(state: str = Query("waiting", max_length=10),
                            branch_id: Optional[int] = None,
                            q_text: Optional[str] = Query(None, alias="q", max_length=100),
                            me=section("hr")):
    return await _update_tracker(me, state, branch_id, q_text)


@router.post("/hr/profile-update/remind", summary="HR: ⏰ yangilamaganlarga eslatma")
async def hr_update_remind(body: RemindBody, background: BackgroundTasks, me=section("hr")):
    return await _update_remind(me, body, background)


@router.post("/hr/profile-update/{uid}/cancel", summary="HR: 🚫 yangilash so'rovini bekor qilish")
async def hr_update_cancel(uid: int, me=section("hr")):
    return await _update_cancel(me, uid)


# =====================================================================
#                                IT
# =====================================================================
@router.get("/it", summary="IT: kadrlar harakati hisoboti (14-sanadan) + filiallar")
async def it_home(me=section("it")):
    return ok(await it_panel.report())


@router.get("/it/employees", summary="IT: filial xodimlari (branch_id=0 — filialsizlar)")
async def it_employees(branch_id: int = 0, me=section("it")):
    return ok(await it_panel.employees(branch_id))


@router.post("/it/employees/{uid}/rename", summary="IT: ism-familiyani o'zgartirish")
async def it_rename(uid: int, body: NameBody, me=section("it")):
    _write(me)
    return ok(await _act(it_panel.rename(_bot(), me["user"], me["tg"], uid, body.name)))


@router.post("/it/employees/{uid}/branch", summary="IT: boshqa filialga ko'chirish")
async def it_move(uid: int, body: BranchBody, me=section("it")):
    _write(me)
    return ok(await _act(it_panel.move(_bot(), me["user"], me["tg"], uid, body.branch_id)))


@router.get("/it/name-changes", summary="IT: ism o'zgartirishlar (joriy davr)")
async def it_name_changes(me=section("it")):
    return ok(await it_panel.name_changes())


@router.get("/it/events", summary="IT: ✅ ishga olindi / bo'shatildi — dasturlarga kiritish ro'yxati")
async def it_events(status: str = "pending", page: int = Query(0, ge=0, le=500),
                    me=section("it")):
    return ok(await it_panel.events(status, page))


@router.post("/it/events/{eid}/done", summary="IT: ✅ bajarildi (dasturlarga kiritildi/o'chirildi)")
async def it_event_done(eid: int, me=section("it")):
    _write(me)
    return ok(await _act(it_panel.set_done(me["user"], eid, True)))


@router.post("/it/events/{eid}/undo", summary="IT: ↩️ bajarilmagan deb qaytarish")
async def it_event_undo(eid: int, me=section("it")):
    _write(me)
    return ok(await _act(it_panel.set_done(me["user"], eid, False)))


# =====================================================================
#                              TEXNIK
# =====================================================================
@router.get("/tech", summary="Texnik: topshiriqlar soni")
async def tech_home(me=section("tech")):
    return ok({"counts": await _act(tech_panel.counts(me["user"])),
               "is_admin": me["user"].get("role") == ROLE_ADMIN})


@router.get("/tech/tasks", summary="Texnik: topshiriqlar (new / active / done / cancelled)")
async def tech_tasks(bucket: str = "new", me=section("tech")):
    return ok(await _act(tech_panel.tasks(me["user"], bucket)))


@router.get("/tech/tasks/{tid}", summary="Texnik: topshiriq tafsiloti")
async def tech_task(tid: int, me=section("tech")):
    task = await q.get_tech_task(tid)
    is_admin = me["user"].get("role") == ROLE_ADMIN
    # Texnik — faqat egasiz (yangi) yoki o'z topshirig'i
    if not task or not (is_admin or task.get("status") == "assigned"
                        or task.get("tech_user_id") == me["user"]["id"]):
        raise ApiError(404, "not_found", "Topshiriq topilmadi.")
    return ok(tech_panel.task_brief(task, for_admin=is_admin, viewer_id=me["user"]["id"]))


async def _tech_step(me, tid, step):
    _write(me)
    fn = {"accept": tech_panel.accept, "tomorrow": tech_panel.tomorrow,
          "start": tech_panel.start}[step]
    task = await _act(fn(_bot(), me["user"], tid))
    return ok(tech_panel.task_brief(task, for_admin=me["user"].get("role") == ROLE_ADMIN,
                                    viewer_id=me["user"]["id"]))


@router.post("/tech/tasks/{tid}/accept", summary="Texnik: 🤝 qabul qilish")
async def tech_accept(tid: int, me=section("tech")):
    return await _tech_step(me, tid, "accept")


@router.post("/tech/tasks/{tid}/tomorrow", summary="Texnik: 🕗 ertaga boshlayman")
async def tech_tomorrow(tid: int, me=section("tech")):
    return await _tech_step(me, tid, "tomorrow")


@router.post("/tech/tasks/{tid}/start", summary="Texnik: ▶️ ishni boshladim")
async def tech_start(tid: int, me=section("tech")):
    return await _tech_step(me, tid, "start")


@router.post("/tech/tasks/{tid}/finish", summary="Texnik: ✅ tugatdim (xarajat ixtiyoriy)")
async def tech_finish(tid: int, body: FinishBody, me=section("tech")):
    _write(me)
    try:
        cost = tech_panel.parse_cost(body.cost)
    except ActionError as e:
        raise _http_error(e)
    file_id = None
    if body.photo:
        # Avval holat tekshiriladi — yopilgan topshiriq uchun rasm Telegramga yuklanmasin
        task = await q.get_tech_task(tid)
        if (not task or task.get("status") != "in_progress"
                or task.get("tech_user_id") != me["user"]["id"]):
            raise ApiError(409, "handled", "Yakunlab bo'lmadi (ish holati o'zgargan yoki "
                                           "sizniki emas).")
        _rate_limit(me["tg"], "upload")
        raw = base.decode_image(body.photo)
        file_id = await base._store_file(me["tg"], raw, "natija.jpg", as_photo=True)
    task = await _act(tech_panel.finish(_bot(), me["user"], tid, cost=cost,
                                        result_file_id=file_id,
                                        result_file_type="photo" if file_id else None))
    return ok(tech_panel.task_brief(task, for_admin=me["user"].get("role") == ROLE_ADMIN,
                                    viewer_id=me["user"]["id"]))


@router.post("/tech/tasks/{tid}/media",
             summary="📎 Topshiriq rasmi/videosi va natija rasmini bot chatiga yuborish")
async def tech_task_media(tid: int, me=Depends(current_user)):
    # Bo'lim ruxsati emas: texnik (o'z / yangi), HR, admin yoki so'rovchi rahbar (servisda)
    _write(me)
    return ok(await _act(hiring.send_tech_media(_bot(), me["user"], me["tg"], tid)))


@router.post("/tech/tasks/{tid}/rate", summary="Rahbar/Admin: ⭐ texnik ishini baholash")
async def tech_rate(tid: int, body: RateBody, me=Depends(current_user)):
    # Bo'lim ruxsati emas: faqat so'rovni yuborgan rahbar yoki admin (servisda)
    _write(me)
    return ok(await _act(tech_panel.rate(_bot(), me["user"], me["tg"], tid, body.stars,
                                         body.review)))
