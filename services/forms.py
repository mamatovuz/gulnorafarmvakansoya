"""Anketalar ta'rifi — bot va Telegram Mini App uchun YAGONA manba.

Ikki anketa bor:
  * «📝 Ishga ariza» (nomzod) — `APPLY`
  * «🏢 Gulnora Farm hodimi» (xodim ro'yxati) — `STAFF`, ma'lumot yangilash — `STAFF_UPDATE`

Har bir qadam (`Step`) FSM holati nomi bilan bir xil kalitga ega
(`Apply.<key>` / `StaffReg.<key>`) va FSM ma'lumotidagi aniq kalitlarni to'ldiradi.
Shu sababli:
  * bot «❌ Bekor qilish»dan keyin qolgan joyidan davom etadi (`next_step`);
  * Mini App aynan shu qadamlarni ko'rsatadi (`schema`) va javobni shu qoidalar
    bilan tekshiradi (`validate`);
  * anketa botda boshlanib Mini App'da tugatilishi mumkin (va aksincha) — qoralama
    bitta (`form_drafts` jadvali).

Bu modul bazaga yozmaydi (faqat ro'yxatlar uchun chaqiruvchi beradigan `ctx` dan
foydalanadi) — sof funksiyalar, testlash oson.
"""
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Optional

import keyboards as kb
from i18n import (
    CHOICES, all_choice_values, canon, choices as i18n_choices, norm_lang, option_id, t,
)
from services import form_config as fc
from utils import normalize_phone, now_tk

APPLY = "apply"
STAFF = "staff_reg"
STAFF_UPDATE = "staff_update"
FORMS = (APPLY, STAFF, STAFF_UPDATE)

# Qoralamaga yozilmaydigan vaqtinchalik kalitlar (tahrir rejimi va h.k.)
_TRANSIENT_KEYS = {"_edit_key"}
# Fayl kalitlari — Mini App bularni faqat yuklash endpointi orqali o'zgartiradi
FILE_KEYS = {"photo_file_id", "resume_file_id", "resume_type", "passport_files",
             "diploma_file"}

MAX_PASSPORT_FILES = 2


@dataclass(frozen=True)
class Step:
    key: str                         # qadam = FSM holati nomi
    kind: str                        # text|date|phone|choice|branch|position|role|...
    label_uz: str
    label_ru: str
    required: bool = True
    choices: Optional[str] = None    # i18n CHOICES guruhi
    min_len: int = 0
    hint_uz: str = ""
    hint_ru: str = ""
    when: Optional[Callable] = None  # (data) -> bool: qadam umuman so'raladimi
    done: Optional[Callable] = None  # (data) -> bool: javob berilganmi

    def label(self, lang):
        return self.label_ru if norm_lang(lang) == "ru" else self.label_uz

    def hint(self, lang):
        return self.hint_ru if norm_lang(lang) == "ru" else self.hint_uz

    def is_active(self, data):
        return self.when(data) if self.when else True

    def is_done(self, data):
        if self.done:
            return bool(self.done(data))
        value = data.get(self.key)
        return value is not None and str(value).strip() != ""


def _has(key):
    return lambda d: d.get(key) not in (None, "", [])


# ---------------- NOMZOD ARIZASI ----------------
APPLY_STEPS = (
    Step("full_name", "text", "👤 Ism-sharif", "👤 Ф.И.О.", min_len=3,
         hint_uz="Masalan: Ravshanova Robiya", hint_ru="Например: Равшанова Робия"),
    Step("birth_date", "date", "📅 Tug'ilgan sana", "📅 Дата рождения",
         hint_uz="kun.oy.yil — masalan 15.03.1998", hint_ru="дд.мм.гггг — например 15.03.1998"),
    Step("gender", "choice", "🚻 Jinsingiz", "🚻 Пол", choices="gender"),
    Step("city", "city", "🌆 Shahar / viloyat", "🌆 Город / область", min_len=3),
    Step("district", "district", "📍 Tuman", "📍 Район", min_len=3),
    Step("address", "text", "🏠 Aniq manzil", "🏠 Точный адрес", min_len=5,
         hint_uz="Ko'cha, uy raqami", hint_ru="Улица, номер дома"),
    Step("branch", "branch", "🏢 Qaysi filialda ishlamoqchisiz?",
         "🏢 В каком филиале хотите работать?",
         done=lambda d: bool(d.get("_branch_id") or (d.get("_branch_free") and d.get("branch")))),
    Step("position", "position", "💼 Lavozim", "💼 Должность"),
    Step("position_extra", "position_extra", "🧩 Lavozim bo'yicha savol",
         "🧩 Вопрос по должности"),
    Step("shift", "choice", "🕒 Qaysi smenada ishlay olasiz?", "🕒 В какую смену можете работать?",
         choices="shift"),
    Step("education", "choice", "🎓 Ma'lumotingiz", "🎓 Образование", choices="education"),
    Step("exp_years", "choice", "💼 Umumiy ish tajribangiz", "💼 Общий стаж",
         choices="experience"),
    Step("prev_years", "choice", "🏢 Oldingi ish joyingizda necha yil ishlagansiz?",
         "🏢 Сколько лет на прошлом месте работы?", choices="prev_years"),
    Step("criminal", "choice", "⚖️ Sudlanganmisiz?", "⚖️ Есть ли судимость?",
         choices="criminal"),
    Step("marital", "choice", "👨‍👩‍👧 Oilaviy holatingiz", "👨‍👩‍👧 Семейное положение",
         choices="marital"),
    Step("children", "choice", "👶 Farzandlaringiz", "👶 Дети", choices="children"),
    Step("prev_salary", "text", "💰 Oldingi maoshingiz", "💰 Предыдущая зарплата",
         hint_uz="Masalan: 3 000 000", hint_ru="Например: 3 000 000"),
    Step("computer_level", "choice", "💻 Kompyuterda ishlay olasizmi?",
         "💻 Умеете работать на компьютере?", choices="computer"),
    Step("languages", "text", "🌍 Qaysi tillarni bilasiz?", "🌍 Какие языки знаете?",
         hint_uz="Masalan: o'zbek, rus", hint_ru="Например: узбекский, русский"),
    Step("work_intent", "choice", "📅 Bizda qancha muddat ishlamoqchisiz?",
         "📅 Как долго планируете работать?", choices="work_intent"),
    Step("reason", "text", "✍️ Nega aynan Gulnora Farm?", "✍️ Почему именно Gulnora Farm?",
         min_len=2),
    Step("phone", "phone", "📱 Telefon raqamingiz", "📱 Номер телефона",
         hint_uz="+998901234567", hint_ru="+998901234567"),
    Step("photo", "photo", "📸 Rasmingiz (oxirgi 10 kun ichida)",
         "📸 Ваше фото (за последние 10 дней)", done=_has("photo_file_id")),
    Step("resume", "file", "📄 Rezyume (ixtiyoriy)", "📄 Резюме (необязательно)",
         required=False,
         done=lambda d: bool(d.get("resume_file_id") or d.get("_resume_done"))),
)


# ---------------- XODIM RO'YXATI ----------------
def _needs_extra(d):
    from database.db import ROLE_MANAGER, ROLE_DIRECTOR
    return d.get("role") in (ROLE_MANAGER, ROLE_DIRECTOR)


STAFF_STEPS = (
    Step("full_name", "text", "👤 Ism-familiya", "👤 Фамилия и имя", min_len=3,
         hint_uz="Masalan: Ravshanova Robiya", hint_ru="Например: Равшанова Робия"),
    Step("birth_date", "date", "📅 Tug'ilgan sana", "📅 Дата рождения",
         hint_uz="kun.oy.yil — masalan 15.03.1998", hint_ru="дд.мм.гггг — например 15.03.1998"),
    Step("phone", "phone", "📱 Telefon raqamingiz", "📱 Ваш номер телефона",
         hint_uz="+998901234567", hint_ru="+998901234567"),
    Step("parent_phone", "phone", "👪 Ota yoki onangizning telefoni",
         "👪 Телефон отца или матери", hint_uz="+998901234567", hint_ru="+998901234567"),
    Step("role", "role", "💼 Qaysi lavozimda ishlaysiz?", "💼 Ваша должность",
         done=lambda d: bool(d.get("role") and d.get("position"))),
    Step("address", "text", "📍 Yashash manzilingiz", "📍 Адрес проживания", min_len=3),
    Step("branch", "branch", "🏢 Qaysi filialda ishlaysiz?", "🏢 В каком филиале работаете?",
         done=_has("branch_name")),
    Step("shift", "choice", "🕒 Smena", "🕒 Смена"),
    Step("work_hours", "hours", "⏰ Ish vaqtingiz", "⏰ Рабочее время",
         hint_uz="Masalan: 08:00 - 17:00", hint_ru="Например: 08:00 - 17:00"),
    Step("salary", "text", "💰 Oylik maoshingiz", "💰 Ваша зарплата",
         hint_uz="Masalan: 4 000 000", hint_ru="Например: 4 000 000"),
    Step("rest_day", "choice", "🛌 Dam olish kuningiz", "🛌 Выходной день",
         choices="rest_day"),
    Step("uniform", "choice", "👕 Formangiz bormi?", "👕 Есть ли у вас форма?",
         choices="uniform", done=_has("uniform_status")),
    Step("education", "choice", "🎓 Ma'lumotingiz", "🎓 Образование", choices="education"),
    Step("since", "choice", "⏳ Gulnora Farmda qancha vaqtdan beri ishlaysiz?",
         "⏳ Сколько работаете в Gulnora Farm?", choices="since"),
    Step("extra", "text", "🧩 Nechta xodimni / filialni boshqarasiz?",
         "🧩 Сколькими сотрудниками / филиалами руководите?",
         when=_needs_extra, done=_has("extra_info")),
    Step("photo", "photo", "📸 Rasmingiz (oxirgi 10 kun ichida)",
         "📸 Ваше фото (за последние 10 дней)", done=_has("photo_file_id")),
    Step("passport", "files", "🪪 Pasport yoki ID karta (oldi va orqa)",
         "🪪 Паспорт или ID-карта (лицевая и обратная сторона)",
         hint_uz="Faqat HR ko'radi — kanalga chiqmaydi",
         hint_ru="Видит только HR — в канал не публикуется",
         done=lambda d: bool(d.get("passport_files")) and (
             d.get("_passport_done") or len(d.get("passport_files") or []) >= MAX_PASSPORT_FILES)),
    Step("diploma", "file", "🎓 Diplom (bo'lsa)", "🎓 Диплом (если есть)", required=False,
         hint_uz="Faqat HR ko'radi — kanalga chiqmaydi",
         hint_ru="Видит только HR — в канал не публикуется",
         done=lambda d: bool(d.get("diploma_file") or d.get("_diploma_done"))),
)

STEPS = {APPLY: APPLY_STEPS, STAFF: STAFF_STEPS, STAFF_UPDATE: STAFF_STEPS}


# ---------------- BOT SAVOL MATNLARI ----------------
# Botda so'raladigan savol (i18n kaliti). Admin/HR «📝 Anketa savollari»da
# o'zgartirsa — o'sha matn chiqadi (services/form_config), Mini App'da ham.
PROMPT_KEYS = {
    APPLY: {
        "full_name": "apply.name_q", "birth_date": "apply.birth", "gender": "apply.gender",
        "city": "apply.city", "district": "apply.district", "address": "apply.address",
        "branch": "apply.branch", "position": "apply.position", "shift": "apply.shift",
        "education": "apply.education", "exp_years": "apply.exp",
        "prev_years": "apply.prev_years", "criminal": "apply.criminal",
        "marital": "apply.marital", "children": "apply.children",
        "prev_salary": "apply.prev_salary", "computer_level": "apply.computer",
        "languages": "apply.languages", "work_intent": "apply.work_intent",
        "reason": "apply.reason", "phone": "apply.phone", "photo": "apply.photo",
        "resume": "apply.resume",
    },
    STAFF: {
        "full_name": "sreg.name_q", "birth_date": "sreg.birth", "phone": "sreg.phone",
        "parent_phone": "sreg.parent_phone", "role": "sreg.role", "address": "sreg.address",
        "branch": "sreg.branch", "shift": "sreg.shift", "work_hours": "sreg.work_hours",
        "salary": "sreg.salary", "rest_day": "sreg.rest_day", "uniform": "sreg.uniform",
        "education": "sreg.education", "since": "sreg.since", "photo": "sreg.photo_q",
        "passport": "sreg.passport", "diploma": "sreg.diploma",
    },
}
# Savoli lavozim/rolga qarab o'zgaradigan qadamlar (standart matn kodda)
DYNAMIC_PROMPTS = {
    (APPLY, "position_extra"): ("🧩 Lavozimga qarab avtomatik savol (farmatsevt — hujjat holati, "
                                "rahbar — jamoa hajmi va h.k.)",
                                "🧩 Автоматический вопрос по должности"),
    (STAFF, "extra"): ("🧩 Filial rahbari — nechta xodimni boshqaradi; direktor — nechta "
                       "filialni boshqaradi", "🧩 Руководитель / директор — масштаб управления"),
}
_TAG_RE = re.compile(r"<[^>]+>")


def _base_form(form):
    return APPLY if form == APPLY else STAFF


def default_prompt(form, key, lang=None):
    """Standart savol matni — teglarsiz (muharrirda ko'rsatish uchun)."""
    form = _base_form(form)
    dyn = DYNAMIC_PROMPTS.get((form, key))
    if dyn:
        return dyn[1] if norm_lang(lang) == "ru" else dyn[0]
    ikey = PROMPT_KEYS.get(form, {}).get(key)
    if not ikey:
        st = get_step(form, key)
        return st.label(lang) if st else ""
    return _TAG_RE.sub("", t(ikey, lang))


def bot_prompt(form, key, lang=None, default=None):
    """Botda chiqadigan savol (HTML): tahrirlangan bo'lsa — o'sha, aks holda standart."""
    custom = fc.question_html(form, key, lang)
    if custom:
        return custom
    if default is not None:
        return default
    ikey = PROMPT_KEYS.get(_base_form(form), {}).get(key)
    return t(ikey, lang) if ikey else ""


def is_custom_prompt(form, key, lang=None):
    return fc.question(form, key, lang) is not None


def steps(form):
    return STEPS[form]


def get_step(form, key):
    for st in STEPS[form]:
        if st.key == key:
            return st
    return None


def active_steps(form, data):
    return [st for st in STEPS[form] if st.is_active(data)]


def next_step(form, data):
    """Birinchi javob berilmagan qadam kaliti; hammasi tayyor bo'lsa None."""
    for st in active_steps(form, data or {}):
        if not st.is_done(data or {}):
            return st.key
    return None


def has_progress(form, data):
    """Qoralamada davom ettirishga arziydigan javob bormi (birinchi savoldan o'tilgan)."""
    first = STEPS[form][0]
    return bool(data) and first.is_done(data)


def progress(form, data):
    """(javob berilgan qadamlar, jami qadamlar)."""
    act = active_steps(form, data or {})
    return sum(1 for st in act if st.is_done(data or {})), len(act)


def draft_payload(data):
    """FSM ma'lumotidan qoralamaga yoziladigan qism (JSON-xavfsiz)."""
    out = {}
    for k, v in (data or {}).items():
        if k in _TRANSIENT_KEYS:
            continue
        if isinstance(v, (str, int, float, bool)) or v is None:
            out[k] = v
        elif isinstance(v, (list, tuple)):
            out[k] = [x for x in v if isinstance(x, (str, int, float, bool))]
    return out


def form_of(raw_state, data=None):
    """FSM holatidan qoralama turini aniqlaydi (yoki None)."""
    raw_state = raw_state or ""
    if raw_state.startswith("Apply:"):
        return APPLY
    if raw_state.startswith("StaffReg:"):
        return STAFF_UPDATE if (data or {}).get("_update_mode") else STAFF
    return None


# ---------------- QIYMAT YORDAMCHILARI ----------------
def parse_birthdate(text):
    """kun.oy.yil — to'g'ri bo'lsa normal ko'rinish, aks holda None."""
    text = (text or "").strip()
    try:
        dt = datetime.strptime(text, "%d.%m.%Y")
    except ValueError:
        return None
    if not (1940 <= dt.year <= now_tk().year):
        return None
    return dt.strftime("%d.%m.%Y")


def gender_from_text(text):
    # Tugma matni tahrirlangan bo'lsa ham — variant id si bo'yicha (male/female)
    oid = option_id("gender", text)
    if oid in ("male", "female"):
        return oid
    lower = (text or "").lower()
    if "erkak" in lower or "👨" in lower or "муж" in lower:
        return "male"
    if "ayol" in lower or "👩" in lower or "жен" in lower:
        return "female"
    return None


def staff_uniform_status(text):
    oid = option_id("uniform", text)
    if oid in ("yes", "no"):
        return oid
    lower = canon("uniform", text).lower()
    if "yo'q" in lower or "yoq" in lower or "kerak" in lower:
        return "no"
    if "ha" in lower or "bor" in lower:
        return "yes"
    return "unknown"


def clean_since(text):
    value = canon("since", text)
    for emoji in ("🟡", "🟠", "🟢", "🔵"):
        value = value.replace(emoji, "")
    return value.strip()


def position_extra_options(position, lang=None):
    return kb.position_extra_options(position, lang)


def staff_shift_options(lang=None):
    """Xodim smenalari (foydalanuvchi tilida) — admin/HR tahrirlaydi."""
    return fc.staff_shift_labels(lang)


def work_hours_presets(shift):
    """Smena bo'yicha tayyor ish vaqtlari (toza «08:00 - 17:00» ko'rinishida)."""
    return fc.shift_hours(shift)


def _branch_match(value, branches):
    clean = str(value or "").replace("📍", "").strip()
    for br in branches or []:
        if str(br.get("id")) == clean or br["name"].lower() == clean.lower():
            return br
    return None


# ---------------- TEKSHIRUV (Mini App javobi) ----------------
class Invalid(ValueError):
    """Javob qabul qilinmadi — `message` foydalanuvchiga ko'rsatiladi."""


def _msg(lang, uz, ru):
    return ru if norm_lang(lang) == "ru" else uz


def validate(form, key, value, data, ctx, lang=None):
    """Bitta qadam javobini tekshiradi va FSM/qoralamaga yoziladigan kalitlarni
    qaytaradi (dict). Noto'g'ri bo'lsa `Invalid` ko'tariladi.

    ctx: {"branches": [{id,name}], "positions": [nom, ...]}
    Fayl qadamlari (photo/file/files) bu yerda emas — yuklash endpointida."""
    st = get_step(form, key)
    if st is None:
        raise Invalid(_msg(lang, "Noma'lum savol.", "Неизвестный вопрос."))
    if not st.is_active(data):
        raise Invalid(_msg(lang, "Bu savol siz uchun emas.", "Этот вопрос не для вас."))
    text = "" if value is None else str(value).strip()
    pick = _msg(lang, "Ro'yxatdan tanlang.", "Выберите из списка.")

    if st.kind in ("photo", "file", "files"):
        if key == "passport" and text == "reset":
            # Noto'g'ri rasm yuklangan — pasport rasmlarini qaytadan yuklash
            return {"passport_files": [], "_passport_done": False}
        if not st.required and not text:
            flag = {"resume": "_resume_done", "diploma": "_diploma_done"}.get(key)
            return {flag: True} if flag else {}
        if key == "passport" and text == "done":
            if not data.get("passport_files"):
                raise Invalid(_msg(lang, "Avval hujjat rasmini yuklang.",
                                   "Сначала загрузите фото документа."))
            return {"_passport_done": True}
        raise Invalid(_msg(lang, "Faylni yuklang.", "Загрузите файл."))

    if st.required and not text:
        raise Invalid(_msg(lang, "Bu savolga javob bering.", "Ответьте на этот вопрос."))
    if len(text) > 500:
        raise Invalid(_msg(lang, "Javob juda uzun.", "Ответ слишком длинный."))
    if st.min_len and len(text) < st.min_len:
        raise Invalid(_msg(lang, f"Kamida {st.min_len} ta belgi yozing.",
                           f"Минимум {st.min_len} символа."))

    if st.kind == "text":
        if key == "full_name" and not any(c.isalpha() for c in text):
            raise Invalid(_msg(lang, "Ism-familiyani harflar bilan yozing.",
                               "Напишите Ф.И.О. буквами."))
        out_key = "extra_info" if key == "extra" else key
        return {out_key: text}
    if st.kind == "date":
        norm = parse_birthdate(text)
        if not norm:
            raise Invalid(_msg(lang, "Sana noto'g'ri. Masalan: 15.03.1998",
                               "Неверная дата. Например: 15.03.1998"))
        return {key: norm}
    if st.kind == "phone":
        # Bo'sh joy / chiziqcha / qavslarni olib tashlaymiz — qoida o'zgarmaydi:
        # faqat bitta raqam, +998 va 9 ta raqam (ikki raqam yozilsa rad etiladi)
        norm = normalize_phone(re.sub(r"[\s\-()]", "", text))
        if not norm:
            raise Invalid(_msg(lang, "Telefon: +998 bilan, 12 ta raqam. Masalan: +998901234567",
                               "Телефон: +998 и 12 цифр. Например: +998901234567"))
        return {key: norm}
    if st.kind == "city":
        return {"city": text}
    if st.kind == "district":
        return {"district": text}
    if st.kind == "branch":
        br = _branch_match(text, ctx.get("branches"))
        if not br:
            raise Invalid(pick)
        if form == APPLY:
            return {"branch": br["name"], "_branch_id": br["id"]}
        return {"branch_name": br["name"], "branch_id": br["id"]}
    if st.kind == "position":
        if text not in (ctx.get("positions") or []) and text not in kb.POSITIONS:
            raise Invalid(pick)
        return {"position": text}
    if st.kind == "position_extra":
        opts = position_extra_options(data.get("position"), "uz") + \
            position_extra_options(data.get("position"), "ru")
        if text not in opts:
            raise Invalid(pick)
        return {"position_extra": canon("education", text), "uniform_status": "unknown"}
    if st.kind == "role":
        mapping = {label: (role, pos)
                   for label, role, pos in kb.staff_role_options(ctx.get("positions"))}
        if text not in mapping:
            raise Invalid(pick)
        role, pos = mapping[text]
        return {"role": role, "position": pos}
    if st.kind == "hours":
        shift = data.get("shift")
        if not shift:
            raise Invalid(_msg(lang, "Avval smenani tanlang.", "Сначала выберите смену."))
        if len(text) < 5 or not any(c.isdigit() for c in text):
            raise Invalid(_msg(lang, "Vaqtni yozing. Masalan: 08:00 - 17:00",
                               "Укажите время. Например: 08:00 - 17:00"))
        return {"work_hours": f"{shift} · {fc.norm_hours(text) or text}"}
    if st.kind == "choice":
        if form != APPLY and key == "shift":
            shift = fc.staff_shift_canon(text)
            if not shift:
                raise Invalid(pick)
            # Smena o'zgarsa — eski ish vaqti endi mos emas
            out = {"shift": shift}
            if data.get("shift") and data.get("shift") != shift:
                out["work_hours"] = None
            return out
        if st.choices and text not in all_choice_values(st.choices):
            raise Invalid(pick)
        if key == "gender":
            return {"gender": gender_from_text(text)}
        if key == "uniform":
            return {"uniform_status": staff_uniform_status(text)}
        if key == "since":
            return {"since": clean_since(text)}
        value = canon(st.choices, text)
        if key == "computer_level" and value not in kb.COMPUTER_LEVELS:
            raise Invalid(pick)
        return {key: value}
    raise Invalid(_msg(lang, "Noma'lum savol turi.", "Неизвестный тип вопроса."))


# ---------------- MINI APP UCHUN SXEMA ----------------
def _options(st, form, lang, ctx, data):
    if st.kind == "choice":
        if form != APPLY and st.key == "shift":
            return staff_shift_options(lang)
        return i18n_choices(st.choices, lang)
    if st.kind == "city":
        return list(kb.REGION_DISTRICTS.keys())
    if st.kind == "branch":
        return [{"id": b["id"], "name": b["name"]} for b in ctx.get("branches") or []]
    if st.kind == "position":
        return list(ctx.get("positions") or kb.POSITIONS)
    if st.kind == "role":
        return [label for label, _r, _p in kb.staff_role_options(ctx.get("positions"))]
    return None


def schema(form, lang, ctx, data=None):
    """Mini App uchun: qadamlar, nomlari, variantlari (foydalanuvchi tilida)."""
    data = data or {}
    out = []
    for st in STEPS[form]:
        item = {
            "key": st.key, "kind": st.kind,
            # Admin/HR tahrirlagan savol matni — bo'lmasa qisqa standart nom
            "label": fc.question(form, st.key, lang) or st.label(lang), "hint": st.hint(lang),
            "required": st.required, "min_len": st.min_len,
            "active": st.is_active(data), "done": st.is_done(data),
        }
        opts = _options(st, form, lang, ctx, data)
        if opts is not None:
            item["options"] = opts
        if st.kind == "district":
            item["options_by"] = {"city": kb.REGION_DISTRICTS}
        if st.kind == "position_extra":
            names = list(ctx.get("positions") or kb.POSITIONS)
            item["options_by"] = {"position": {
                n: position_extra_options(n, lang) for n in names}}
        if st.kind == "hours":
            # Kalit — bazaga yozilgan smena nomi (uz), shuning uchun tilga bog'liq emas
            item["options_by"] = {"shift": {
                s["uz"]: list(s["hours"]) for s in fc.staff_shifts()}}
        out.append(item)
    return out


def display_value(form, key, data):
    """Javobni qisqa ko'rinishda (Mini App xulosa ekrani uchun)."""
    if key == "branch":
        return data.get("branch") if form == APPLY else data.get("branch_name")
    if key == "gender":
        return {"male": "👨", "female": "👩"}.get(data.get("gender"), "")
    if key == "uniform":
        return {"yes": "✅", "no": "❌"}.get(data.get("uniform_status"), "")
    if key == "role":
        return data.get("position")
    if key == "extra":
        return data.get("extra_info")
    if key == "photo":
        return "✅" if data.get("photo_file_id") else ""
    if key == "resume":
        return "✅" if data.get("resume_file_id") else ("—" if data.get("_resume_done") else "")
    if key == "passport":
        n = len(data.get("passport_files") or [])
        return f"✅ {n}" if n else ""
    if key == "diploma":
        return "✅" if data.get("diploma_file") else ("—" if data.get("_diploma_done") else "")
    value = data.get(key)
    return "" if value is None else str(value)


def known_choice_groups():
    return set(CHOICES)
