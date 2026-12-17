"""Barcha routerlarni ro'yxatga olish."""
from aiogram import Dispatcher
from handlers import (
    common, candidate, hr, admin, staff, staffreg, attendance, accountant,
    dayoff, positions, advance, it, salaryraise, dayoff_plan, hrrequest,
    branchtransfer, empmanage, tech, reports, fines, ai_interview, formcfg,
)


def register_all(dp: Dispatcher):
    dp.include_router(common.router)
    # 🤖 AI saralash suhbati — o'z FSM holati (nomzod javoblari) bilan, oldinroq
    dp.include_router(ai_interview.router)
    # Excel hisobotlar (aniq tugma matnlari + o'z FSM holati) — oldinroq
    dp.include_router(reports.router)
    # Jarimalar nazorati (ijro/bekor) — o'z FSM holati va tugmalari bilan
    dp.include_router(fines.router)
    # 📝 Anketa savollari/tugmalari/smenalar muharriri (admin + HR) — o'z FSM holati bilan
    dp.include_router(formcfg.router)
    dp.include_router(candidate.router)
    dp.include_router(hr.router)
    dp.include_router(admin.router)
    dp.include_router(staff.router)
    dp.include_router(staffreg.router)
    dp.include_router(attendance.router)
    dp.include_router(accountant.router)
    dp.include_router(dayoff.router)
    dp.include_router(positions.router)
    dp.include_router(advance.router)
    dp.include_router(it.router)
    dp.include_router(salaryraise.router)
    dp.include_router(dayoff_plan.router)
    dp.include_router(hrrequest.router)
    dp.include_router(branchtransfer.router)
    dp.include_router(empmanage.router)
    dp.include_router(tech.router)
