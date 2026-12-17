"""FSM holatlari (Finite State Machine)."""
from aiogram.fsm.state import State, StatesGroup


class Reg(StatesGroup):
    """Nomzod ro'yxatdan o'tishi."""
    phone = State()


class Apply(StatesGroup):
    """Ishga ariza topshirish."""
    full_name = State()        # 1
    birth_date = State()       # 2 (kun.oy.yil)
    gender = State()           # 3 jins (vakansiyaga moslik uchun)
    city = State()             # 4
    district = State()         # 4
    address = State()          # 5
    branch = State()           # 6
    position = State()         # 7
    position_extra = State()   # 7b
    uniform = State()          # farmatsevtlar uchun
    shift = State()            # 8
    education = State()        # 9
    exp_years = State()        # 10
    prev_years = State()       # 11
    criminal = State()         # 12
    marital = State()          # 13
    children = State()         # 13b
    prev_salary = State()      # 14
    computer_level = State()   # 16 kompyuter savodxonligi (Word/Excel o'rniga)
    languages = State()        # 18
    work_intent = State()      # 19
    reason = State()           # 20
    phone = State()            # 21
    photo = State()            # 21b oxirgi 10 kunda tushgan rasm (majburiy)
    resume = State()           # 22
    confirm = State()          # yakuniy tasdiqlash
    edit_field = State()       # bitta maydonni tahrirlash
    edit_photo = State()       # rasmni qayta yuborish (tahrirlashda)


class VacancyForm(StatesGroup):
    """HR vakansiya yaratish/tahrirlash."""
    title = State()
    branch = State()
    job_type = State()
    shift = State()
    salary = State()
    work_time = State()
    requirements = State()
    responsibilities = State()
    conditions = State()
    edit_value = State()


class InterviewForm(StatesGroup):
    """Suhbatga chaqirish."""
    date = State()
    time = State()
    location = State()
    comment = State()


class CommentForm(StatesGroup):
    text = State()


class RejectForm(StatesGroup):
    reason = State()


class RejectTemplateForm(StatesGroup):
    """HR rad etishdagi tayyor javob matnini tahrirlaydi."""
    text = State()


class RescheduleForm(StatesGroup):
    text = State()


class Broadcast(StatesGroup):
    """Xabarnoma yuborish."""
    target = State()
    content = State()


class SearchForm(StatesGroup):
    query = State()


class DismissedForm(StatesGroup):
    """Ishdan bo'shaganlarni ism bo'yicha qidirish va ishga qayta olish."""
    search = State()          # ism bo'yicha qidiruv
    rehire_salary = State()   # ishga qayta olishda yangi maosh


class EmployeeSearchForm(StatesGroup):
    """HR/admin xodimlarni ism, username, telefon yoki lavozim bo'yicha izlaydi."""
    query = State()


class GenericEmpSearch(StatesGroup):
    """Har qanday panel (moliya/IT/rahbar/direktor) xodimni ism bo'yicha izlaydi.

    Natija tugmalari qaysi panel chaqirganiga qarab (prefix) ochiladi."""
    query = State()


class DirectorEmpSearch(StatesGroup):
    """Direktor «👥 Filial xodimlari» — ism/username/telefon/ID bo'yicha qidirish.
    Filial va lavozim bo'yicha qidiruv inline tugmalar orqali ketadi."""
    query = State()


class EmpManageForm(StatesGroup):
    """«Ma'lumotlarni o'zgartirish» — xodimni ism/username bo'yicha topish."""
    query = State()


class EmpEditForm(StatesGroup):
    """Xodimning bitta maydonini (ism/telefon/rasm/...) tahrirlash."""
    value = State()


class ApplicationFilterForm(StatesGroup):
    """HR arizalarni kengaytirilgan filter bilan izlaydi."""
    query = State()


class BranchForm(StatesGroup):
    name = State()
    address = State()
    location = State()      # filial GPS koordinatasi (qo'shishda)
    radius = State()        # ruxsat etilgan masofa (metr)
    edit_name = State()
    edit_address = State()
    set_location = State()  # mavjud filialga koordinata biriktirish


class StaffReg(StatesGroup):
    """Gulnora Farm mavjud xodimi o'zini ro'yxatdan o'tkazadi."""
    full_name = State()      # 1  Ism familiya
    birth_date = State()     # 2  Tug'ilgan sana kun.oy.yil
    phone = State()          # 3  Telefon raqam (qo'lda yoziladi)
    parent_phone = State()   # 3b Ota yoki ona telefon raqami
    role = State()           # 4  Yo'nalish (rol)
    address = State()        # 4  Manzil
    branch = State()         # 5  Filial (admin ro'yxatidan)
    shift = State()          # 6  Smena (kunduzgi/kechki/qo'sh)
    work_hours = State()     # 7  Ish vaqti (dan-gacha)
    salary = State()         # 7  Oylik
    rest_day = State()       # 8  Dam olish kuni
    uniform = State()        # 9  Forma bormi
    education = State()      # 9b Ma'lumoti / diplomi
    since = State()          # 10 Necha yildan beri Gulnora Farmda ishlaydi
    extra = State()          # 10b rolga oid qo'shimcha savol
    photo = State()          # 11 oxirgi 10 kundagi rasm
    passport = State()       # 12 pasport/ID karta oldi+orqa rasmi (maxfiy)
    diploma = State()        # 13 diplom rasmi/hujjati (maxfiy)
    confirm = State()        # yakuniy tasdiqlash


class DayoffForm(StatesGroup):
    """Dam olish kunini almashtirish so'rovi."""
    from_day = State()
    to_day = State()
    reason = State()


class AccEmpSearch(StatesGroup):
    """Moliya «👥 Xodimlar» — ism/username/telefon/ID bo'yicha qidirish.
    Filial va lavozim bo'yicha qidiruv inline tugmalar orqali ketadi."""
    query = State()


class AccForm(StatesGroup):
    """Buxgalter: oylik/jarima/dori kiritish."""
    salary = State()
    raise_amount = State()
    fine_amount = State()
    fine_reason = State()
    med_amount = State()     # dorixonadan olingan dori qiymati
    med_reason = State()     # dori izohi
    fine_cancel_search = State()  # jarimani bekor qilish — xodim qidirish


class ReportRangeForm(StatesGroup):
    """Excel hisobot — «🗓 Sana bo'yicha» davr (qaysi kundan qaysi kungacha)."""
    start = State()
    end = State()


class ChannelForm(StatesGroup):
    chat_id = State()
    title = State()
    url = State()


class PositionForm(StatesGroup):
    """Ishga arizadagi yo'nalishlarni boshqarish (admin/HR)."""
    name = State()


class RoleForm(StatesGroup):
    """Rol berish (admin/hr/manager/employee)."""
    tg_id = State()
    branch = State()


class ManagerVacancyForm(StatesGroup):
    """Filial rahbari HR ga xodim kerakligi haqida so'rov yuboradi."""
    position = State()      # yo'nalish (lavozim)
    staff_count = State()   # nechta xodim kerak
    gender = State()        # kimlar kerak: erkak / ayol / ikkalasi ham
    shift = State()         # smena (ertalabki/kechki)
    experience = State()    # talab qilinadigan tajriba
    details = State()       # qo'shimcha izoh (ixtiyoriy)
    confirm = State()       # yakuniy tasdiqlash


class TechIssueForm(StatesGroup):
    """Filial rahbari texnik nosozlik yuboradi (matn/rasm/video/dumaloq video)."""
    content = State()   # istalgan turdagi xabar (media/matn)
    category = State()  # muammo turi (⚡ Elektr / 🚰 Suv ...)
    priority = State()  # shoshilinchlik (🚨 Shoshilinch / 🔹 Oddiy)
    deadline = State()  # bajarilishi kerak bo'lgan muddat (rahbar kiritadi)
    confirm = State()   # HR ga yuborilsinmi? tasdiq


class TechDoneForm(StatesGroup):
    """Texnik xodim ishni yakunlaydi — natija rasmi + xarajatni so'raydi."""
    photo = State()     # bajarilgan ish natijasi rasmi/videosi (ixtiyoriy)
    cost = State()      # sarflangan xarajat, so'm (ixtiyoriy)


class TechRecurringForm(StatesGroup):
    """HR/Admin rejali (takrorlanuvchi) texnik xizmat shabloni yaratadi."""
    branch = State()
    category = State()
    title = State()
    period = State()


class TechReplyForm(StatesGroup):
    """Texnik xodim topshiriq bo'yicha filial rahbariga javob yozadi."""
    text = State()


class TechCancelForm(StatesGroup):
    """Texnik xodim topshiriqni bekor qiladi — sabab so'raladi."""
    reason = State()


class TechRatingForm(StatesGroup):
    """Filial rahbari baho qo'ygach — ixtiyoriy otziv (izoh) yozadi."""
    review = State()


class SalaryForm(StatesGroup):
    """HR farmatsevt oyligini belgilaydi."""
    value = State()


class FineForm(StatesGroup):
    """HR farmatsevtga jarima yozadi."""
    amount = State()
    reason = State()


class DirectorFineForm(StatesGroup):
    """Direktor bo'lim/yo'nalish xodimiga jarima qo'llaydi (HR, filial rahbari,
    moliya, ombor, logistika)."""
    amount = State()
    reason = State()


class UserManageForm(StatesGroup):
    """Admin foydalanuvchilarni qidiradi."""
    search = State()


class SettingsForm(StatesGroup):
    """Admin bot sozlamalarini o'zgartiradi."""
    welcome = State()
    secret_channel = State()   # maxfiy kanal chat_id
    vacancy_channel = State()  # vakansiyalar joylanadigan kanal chat_id
    candidate_channel = State()  # kutuvchi nomzodlar joylanadigan maxfiy kanal chat_id
    interview_channel = State()  # suhbatga chaqirilganlar joylanadigan kanal chat_id
    tech_channel = State()  # yakunlangan texnik ishlar joylanadigan kanal chat_id
    match_threshold = State()  # moslik (tavsiya) foizi
    avans_prompt_day = State()  # avans so'rovi yuboriladigan kun
    avans_pay_day = State()     # avans to'lov sanasi
    avans_amount_add = State()  # avans tugmalariga yangi miqdor qo'shish
    avans_amount_edit = State()  # mavjud avans miqdorini tahrirlash
    avans_prompt_text = State()  # avans so'rovi matnini o'zgartirish
    avans_yes_label = State()    # «Ha» tugmasi matni
    avans_no_label = State()     # «Yo'q» tugmasi matni
    finance_report_days = State()  # moliya oylik hisoboti: oy oxiridan necha kun oldin


class BranchChangeForm(StatesGroup):
    """Admin/HR «🔀 Filial almashtirish» — xodimni ism/username/ID bo'yicha qidirish."""
    query = State()


class ProbationForm(StatesGroup):
    """HR ariza qabul qilganda sinov/o'rganuvchi muddatini belgilaydi."""
    branch = State()       # qaysi filialga chiqadi
    start_date = State()   # muddat qaysi kundan boshlanadi
    shift = State()        # qaysi smenada ishlaydi
    days = State()         # o'rganuvchi uchun — necha kun


class ProbationExtendForm(StatesGroup):
    """HR sinov/o'rganish muddatini uzaytiradi — necha kunga."""
    days = State()


class SalaryNegoForm(StatesGroup):
    """Oylik kelishuvi: HR taklif beradi, nomzod boshqa summa taklif qiladi."""
    hr_amount = State()         # HR taklif/qarshi taklif summasini yozadi
    candidate_amount = State()  # nomzod boshqa summa yozadi


class CandidateMessageForm(StatesGroup):
    """HR nomzodga to'g'ridan-to'g'ri xabar yozadi."""
    text = State()


class ManagerMessageForm(StatesGroup):
    """Filial rahbari HR ga xabar yozadi."""
    text = State()


class AdvanceForm(StatesGroup):
    """Xodim avans (oldindan to'lov) so'raydi — miqdor va karta raqami."""
    amount = State()          # avans miqdorini tanlash (oylikning ulushi)
    custom_amount = State()   # «✏️ Boshqa» — o'zi summa yozadi (oylikdan oshmasin)
    card = State()            # karta raqamini kiritish / tahrirlash


class TerminationForm(StatesGroup):
    """Filial rahbari/direktor xodimni ishdan bo'shatish sababini yozadi."""
    reason = State()


class ITForm(StatesGroup):
    """IT xodim: xodim ism-familiyasini o'zgartiradi."""
    rename = State()


class TerminationRejectForm(StatesGroup):
    """HR ishdan bo'shatish so'rovini rad etadi — sababini yozadi."""
    reason = State()


class SalaryRaiseForm(StatesGroup):
    """Xodim maosh oshirishni so'raydi; HR ⇄ xodim kelishuvi."""
    amount = State()         # xodim so'ramoqchi bo'lgan summani kiritadi/tahrirlaydi
    hr_amount = State()      # HR qarshi taklif summasini kiritadi/tahrirlaydi
    reject_reason = State()  # HR rad etish sababini yozadi


class StaffRegRejectForm(StatesGroup):
    """HR «Gulnora Farm hodimi» so'rovini rad etadi — sababini yozadi."""
    reason = State()


class WorkHoursForm(StatesGroup):
    """Xodim ish vaqtini o'zgartirishni so'raydi; HR tasdiqlaydi/rad etadi."""
    hours = State()          # xodim yangi ish vaqtini yozadi (dan-gacha)
    reject_reason = State()  # HR rad etish sababini yozadi


class HRMessageForm(StatesGroup):
    """Xodim «boshqa masalada» HR ga murojaat yozadi."""
    text = State()


class BranchTransferForm(StatesGroup):
    """Xodim boshqa filialga o'tishni so'raydi; HR tasdiqlaydi/bekor qiladi.

    Filial tugmalar orqali tanlanadi — yozish faqat HR ⇄ xodim yozishmasida."""
    hr_message = State()   # HR xodimga xabar yozadi
    reply_text = State()   # xodim HR xabariga javob yozadi


class DayoffNudgeForm(StatesGroup):
    """HR kunlik dam olishni tasdiqlamagan filial rahbariga xabar yozadi."""
    text = State()      # xabar matni
    confirm = State()   # ko'rib chiqib yuborish / bekor qilish


class FineDecisionForm(StatesGroup):
    """Moliya jarimani bekor qiladi — bekor qilish sababini yozadi."""
    cancel_reason = State()


class ManagerFineForm(StatesGroup):
    """Filial rahbari o'z filiali xodimiga jarima qo'llaydi."""
    amount = State()
    reason = State()


class AIInterview(StatesGroup):
    """🤖 Nomzod HR bo'limining saralash savollariga javob yozmoqda (matn yoki ovoz).
    Yozishma bazada (ai_interviews) — bu holat faqat xabarlarni yo'naltiradi."""
    chat = State()


class FormCfgEdit(StatesGroup):
    """📝 Admin/HR anketa savoli, tugma yoki smena matnini yozmoqda.
    Nima tahrirlanayotgani FSM ma'lumotida (`fc_edit`) — handlers/formcfg.py."""
    text = State()
