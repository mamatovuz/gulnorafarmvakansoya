"""📝 Anketa sozlamalari — admin va HR tahrirlaydigan savol matnlari, tugmalar va
xodim smenalari (ish vaqtlari bilan). Bot va Mini App uchun YAGONA manba.

Saqlanishi: `settings` jadvali, `form_config` kaliti (JSON):

    {
      "questions":    {"apply.shift": {"uz": "...", "ru": "..."}, ...},
      "choices":      {"education": [{"id": "d0", "uz": "...", "ru": "..."}, ...]},
      "staff_shifts": [{"id": "day", "uz": "...", "ru": "...", "hours": ["08:00 - 17:00"]}]
    }

Yo'q bo'lim — koddagi standart ishlatiladi; «↩️ Standart» bo'limni o'chiradi.

Savollar ikki anketa uchun: `apply` (ishga ariza) va `staff_reg` (xodim ro'yxati —
«ma'lumotlarni yangilash» ham shu savollar). Tugmalar guruh bo'yicha (i18n CHOICES):
bir guruh ikkala anketada ishlatilsa, tahrir ikkalasiga ham ta'sir qiladi.

Bot va API alohida jarayonlar — xotiradagi nusxa qisqa muddat (TTL) saqlanadi va
`refresh()` bilan yangilanadi (bot — middleware, API — anketa endpointlari).
Saqlagan jarayon nusxasini darrov yangilaydi. Yozishdan oldin har doim bazadan
qayta o'qiladi — ikki kishi bir vaqtda turli savolni tahrirlasa, biri yo'qolmaydi.
"""
import html
import json
import logging
import re
import secrets
import time

import i18n

logger = logging.getLogger("hrbot.form_config")

SETTING_KEY = "form_config"
TTL = 5.0

APPLY = "apply"
STAFF = "staff_reg"
FORM_KEYS = (APPLY, STAFF)

MAX_QUESTION = 1000
MAX_LABEL = 60
MAX_OPTIONS = 20
MAX_SHIFTS = 8
MAX_HOURS = 6

# Xodim smenalari: id, nomi (uz/ru), shu smenaga tayyor ish vaqtlari
DEFAULT_STAFF_SHIFTS = (
    {"id": "day", "uz": "☀️ Kunduzgi smena", "ru": "☀️ Дневная смена",
     "hours": ["08:00 - 17:00"]},
    {"id": "night", "uz": "🌙 Kechki smena", "ru": "🌙 Вечерняя смена",
     "hours": ["14:00 - 00:00"]},
    {"id": "double", "uz": "🔄 Qo'sh smenali", "ru": "🔄 Двойная смена",
     "hours": ["08:00 - 17:00", "14:00 - 00:00"]},
)

# Tugma guruhlari nomi (muharrirda ko'rsatiladi)
GROUP_TITLES = {
    "gender": ("🚻 Jins", "🚻 Пол"),
    "shift": ("🕒 Smena (ariza)", "🕒 Смена (заявка)"),
    "education": ("🎓 Ma'lumot", "🎓 Образование"),
    "criminal": ("⚖️ Sudlanganlik", "⚖️ Судимость"),
    "marital": ("👨‍👩‍👧 Oilaviy holat", "👨‍👩‍👧 Семейное положение"),
    "children": ("👶 Farzandlar", "👶 Дети"),
    "computer": ("💻 Kompyuter", "💻 Компьютер"),
    "experience": ("💼 Tajriba", "💼 Опыт"),
    "prev_years": ("🏢 Oldingi ish joyi", "🏢 Прошлое место работы"),
    "work_intent": ("📅 Ishlash muddati", "📅 Срок работы"),
    "uniform": ("👕 Forma", "👕 Форма"),
    "since": ("⏳ Gulnora Farmda", "⏳ В Gulnora Farm"),
    "rest_day": ("🛌 Dam olish kuni", "🛌 Выходной"),
}

_state = {"cfg": {}, "at": 0.0}


class Invalid(ValueError):
    """Tahrir qabul qilinmadi — `str(e)` foydalanuvchiga ko'rsatiladi."""


# ================= KESH =================
def _parse(raw):
    if not raw:
        return {}
    try:
        cfg = json.loads(raw)
    except (TypeError, ValueError):
        logger.warning("form_config JSON buzilgan — standart sozlamalar ishlatiladi")
        return {}
    return cfg if isinstance(cfg, dict) else {}


def _apply(cfg):
    _state["cfg"] = cfg or {}
    _state["at"] = time.monotonic()
    i18n.set_choice_overrides(_state["cfg"].get("choices") or {})


def reset_cache():
    """Testlar uchun: xotiradagi sozlamani tozalaydi (standartga qaytadi)."""
    _state["cfg"] = {}
    _state["at"] = 0.0
    i18n.set_choice_overrides({})


async def _read_db():
    from database import queries as q
    return _parse(await q.get_setting(SETTING_KEY))


async def refresh(force=False):
    """Bazadagi sozlamani o'qiydi (TTL ichida — keshdan). Xato anketani to'xtatmaydi."""
    if not force and _state["at"] and time.monotonic() - _state["at"] < TTL:
        return _state["cfg"]
    try:
        _apply(await _read_db())
    except Exception:
        logger.exception("form_config ni o'qib bo'lmadi — oldingi nusxa ishlatiladi")
        _state["at"] = time.monotonic()
    return _state["cfg"]


def current():
    return _state["cfg"]


async def _save(cfg, actor=None, action=""):
    from database import queries as q
    clean = {k: v for k, v in cfg.items() if v}
    await q.set_setting(SETTING_KEY, json.dumps(clean, ensure_ascii=False))
    _apply(clean)
    if actor and action:
        try:
            await q.add_log(actor.get("tg_id"), actor.get("name") or "", "form_config", action)
        except Exception:
            logger.warning("Audit logga yozib bo'lmadi", exc_info=True)


# ================= YORDAMCHILAR =================
def form_key(form):
    """`staff_update` ham xodim ro'yxati savollarini ishlatadi."""
    return APPLY if form == APPLY else STAFF


def _clean_line(text, limit, what):
    value = " ".join(str(text or "").split())
    if len(value) > limit:
        raise Invalid(f"{what}: {limit} belgidan oshmasin.")
    return value


def _reserved_texts():
    """Tugma matni bo'la olmaydigan matnlar — bekor qilish va menyu tugmalari
    (aks holda anketa javobi o'rniga menyu/bekor qilish ishlab ketadi)."""
    import keyboards as kb
    out = set(kb.CANCEL_BUTTONS) | set(kb.MENU_ESCAPE_BUTTONS)
    for key, entry in i18n.TEXTS.items():
        if key.startswith("btn."):
            out |= {v for v in entry.values() if v}
    return out


def _check_labels(items, what):
    """Takror va taqiqlangan matnlarni tekshiradi (uz va ru birga)."""
    reserved = _reserved_texts()
    seen = set()
    for it in items:
        for lang in ("uz", "ru"):
            label = it.get(lang)
            if not label:
                continue
            if label in reserved:
                raise Invalid(f"«{label}» — bu bot tugmasi nomi, boshqa matn yozing.")
            if lang == "ru" and label == it.get("uz"):
                continue   # ruscha yozilmagan — o'zbekchasi ishlatiladi
            if label in seen:
                raise Invalid(f"«{label}» {what} ichida ikki marta uchraydi.")
            seen.add(label)


def _new_id(prefix, taken):
    while True:
        oid = prefix + secrets.token_hex(3)
        if oid not in taken:
            return oid


# ================= SAVOLLAR =================
def question(form, key, lang):
    """Tahrirlangan savol matni (oddiy matn) yoki None — standart ishlatiladi."""
    qs = _state["cfg"].get("questions") or {}
    entry = qs.get(f"{form_key(form)}.{key}") or {}
    text = (entry.get(i18n.norm_lang(lang)) or "").strip()
    return text or None


def question_html(form, key, lang):
    """Bot uchun (HTML rejim) xavfsiz ko'rinish yoki None."""
    text = question(form, key, lang)
    return html.escape(text, quote=False) if text else None


async def set_question(form, key, uz, ru, actor=None):
    """Savol matnini yozadi. Bo'sh til — o'sha tilda standart matn."""
    from services import forms
    fk = form_key(form)
    if forms.get_step(fk, key) is None:
        raise Invalid("Bunday savol yo'q.")
    entry = {}
    for lang, text in (("uz", uz), ("ru", ru)):
        value = (text or "").strip()
        if len(value) > MAX_QUESTION:
            raise Invalid(f"Savol matni {MAX_QUESTION} belgidan oshmasin.")
        if value:
            entry[lang] = value
    cfg = await _read_db()
    qs = dict(cfg.get("questions") or {})
    if entry:
        qs[f"{fk}.{key}"] = entry
    else:
        qs.pop(f"{fk}.{key}", None)
    cfg["questions"] = qs
    await _save(cfg, actor, f"savol {fk}.{key}: " + ("tahrirlandi" if entry else "standart"))


# ================= TUGMALAR (i18n CHOICES guruhlari) =================
def groups():
    return list(i18n.CHOICES.keys())


def group_title(group, lang="uz"):
    uz, ru = GROUP_TITLES.get(group, (group, group))
    return ru if i18n.norm_lang(lang) == "ru" else uz


def is_custom_group(group):
    return bool((_state["cfg"].get("choices") or {}).get(group))


async def set_options(group, options, actor=None):
    """Guruh tugmalarini to'liq almashtiradi: [{id?, uz, ru?}, ...] (tartib ham).

    Qulflangan guruhda faqat matn o'zgaradi: id to'plami standartdagidek qolishi
    shart (qo'shish/o'chirish yo'q). Boshqa guruhda yangi tugma id siz keladi."""
    if group not in i18n.CHOICES:
        raise Invalid("Bunday tugmalar guruhi yo'q.")
    if not isinstance(options, (list, tuple)) or not options:
        raise Invalid("Kamida bitta tugma bo'lishi kerak.")
    if len(options) > MAX_OPTIONS:
        raise Invalid(f"Tugmalar soni {MAX_OPTIONS} tadan oshmasin.")
    defaults = i18n.default_options(group)
    default_ids = [d["id"] for d in defaults]
    known = set(default_ids) | {o["id"] for o in i18n.options(group)}
    locked = group in i18n.LOCKED_CHOICE_GROUPS
    out, ids = [], set()
    for raw in options:
        raw = raw or {}
        uz = _clean_line(raw.get("uz"), MAX_LABEL, "Tugma matni")
        ru = _clean_line(raw.get("ru"), MAX_LABEL, "Tugma matni") or uz
        if not uz:
            raise Invalid("Tugma matni bo'sh bo'lmasin.")
        oid = str(raw.get("id") or "").strip()
        if locked:
            if oid not in default_ids:
                raise Invalid("Bu guruhga tugma qo'shib bo'lmaydi — faqat matnini o'zgartirish mumkin.")
        elif not oid or oid not in known:
            oid = _new_id("n", known | ids)
        if oid in ids:
            raise Invalid("Bir tugma ikki marta berilgan.")
        ids.add(oid)
        out.append({"id": oid, "uz": uz, "ru": ru})
    if locked and ids != set(default_ids):
        raise Invalid("Bu guruhdagi tugmalarni o'chirib bo'lmaydi — faqat matnini o'zgartirish mumkin.")
    _check_labels(out, "tugmalar")
    cfg = await _read_db()
    choices = dict(cfg.get("choices") or {})
    if out == defaults:
        choices.pop(group, None)
    else:
        choices[group] = out
    cfg["choices"] = choices
    await _save(cfg, actor, f"tugmalar {group}: {len(out)} ta")
    return out


async def reset_options(group, actor=None):
    if group not in i18n.CHOICES:
        raise Invalid("Bunday tugmalar guruhi yo'q.")
    cfg = await _read_db()
    choices = dict(cfg.get("choices") or {})
    choices.pop(group, None)
    cfg["choices"] = choices
    await _save(cfg, actor, f"tugmalar {group}: standart")


# ================= XODIM SMENALARI VA ISH VAQTI =================
_HOURS_RE = re.compile(
    r"^\s*(\d{1,2})(?:\s*[:.]\s*(\d{2}))?\s*(?:-|–|—|dan)\s*(\d{1,2})(?:\s*[:.]\s*(\d{2}))?"
    r"\s*(?:gacha)?\s*$",
    re.IGNORECASE)


def norm_hours(text):
    """«8-17», «08.00 – 17.00», «8:00-17:00» → «08:00 - 17:00». Noto'g'ri — None."""
    m = _HOURS_RE.match(str(text or ""))
    if not m:
        return None
    h1, m1, h2, m2 = (int(m.group(1)), int(m.group(2) or 0),
                      int(m.group(3)), int(m.group(4) or 0))
    if h1 == 24 and m1 == 0:
        h1 = 0
    if h2 == 24 and m2 == 0:
        h2 = 0
    if not (0 <= h1 <= 23 and 0 <= h2 <= 23 and 0 <= m1 <= 59 and 0 <= m2 <= 59):
        return None
    start, end = f"{h1:02d}:{m1:02d}", f"{h2:02d}:{m2:02d}"
    if start == end:
        return None
    return f"{start} - {end}"


def staff_shifts():
    """Hozirgi xodim smenalari (nusxa): [{id, uz, ru, hours}, ...]."""
    items = _state["cfg"].get("staff_shifts") or DEFAULT_STAFF_SHIFTS
    return [{**s, "hours": list(s.get("hours") or [])} for s in items]


def staff_shifts_custom():
    return bool(_state["cfg"].get("staff_shifts"))


def staff_shift_labels(lang=None):
    lang = i18n.norm_lang(lang)
    return [s.get(lang) or s["uz"] for s in staff_shifts()]


def _find_shift(text):
    value = (text or "").strip()
    if not value:
        return None
    current = staff_shifts()
    for s in current:
        if value in (s.get("uz"), s.get("ru")):
            return s
    # Tahrirdan oldingi (standart) nom — id orqali
    by_id = {s["id"]: s for s in current}
    for d in DEFAULT_STAFF_SHIFTS:
        if value in (d["uz"], d["ru"]) and d["id"] in by_id:
            return by_id[d["id"]]
    return None


def staff_shift_canon(text):
    """Tugma matni (uz/ru, eski nom ham) → bazaga yoziladigan nom (uz) yoki None."""
    s = _find_shift(text)
    return s["uz"] if s else None


def shift_hours(shift):
    """Smena uchun tayyor ish vaqtlari. Noma'lum smena — barcha smenalar vaqtlari."""
    s = _find_shift(shift)
    if s:
        return list(s.get("hours") or [])
    out = []
    for item in staff_shifts():
        for hrs in item.get("hours") or []:
            if hrs not in out:
                out.append(hrs)
    return out


def shift_lines(lang=None):
    """Bot savoli ostidagi izoh: «☀️ Kunduzgi smena — 08:00 - 17:00»."""
    lang = i18n.norm_lang(lang)
    return "\n".join(f"{s.get(lang) or s['uz']} — {' / '.join(s.get('hours') or []) or '—'}"
                     for s in staff_shifts())


async def set_shifts(shifts, actor=None):
    """Xodim smenalarini to'liq almashtiradi: [{id?, uz, ru?, hours: [...]}, ...].

    Smena nomi yoki ish vaqti o'zgarsa — shu smenadagi xodimlarning ish vaqti ham
    yangilanadi. {"shifts": [...], "updated": ish vaqti yangilangan xodimlar soni}."""
    if not isinstance(shifts, (list, tuple)) or not shifts:
        raise Invalid("Kamida bitta smena bo'lishi kerak.")
    if len(shifts) > MAX_SHIFTS:
        raise Invalid(f"Smenalar soni {MAX_SHIFTS} tadan oshmasin.")
    known = {s["id"] for s in DEFAULT_STAFF_SHIFTS} | {s["id"] for s in staff_shifts()}
    out, ids = [], set()
    for raw in shifts:
        raw = raw or {}
        uz = _clean_line(raw.get("uz"), MAX_LABEL, "Smena nomi")
        ru = _clean_line(raw.get("ru"), MAX_LABEL, "Smena nomi") or uz
        if not uz:
            raise Invalid("Smena nomi bo'sh bo'lmasin.")
        if "·" in uz or "·" in ru:
            raise Invalid("Smena nomida «·» belgisi bo'lmasin.")
        hours_raw = raw.get("hours") or []
        if isinstance(hours_raw, str):
            hours_raw = re.split(r"[,;\n]+", hours_raw)
        hours = []
        for h in hours_raw:
            if not str(h or "").strip():
                continue
            norm = norm_hours(h)
            if not norm:
                raise Invalid(f"«{str(h).strip()}» — vaqt noto'g'ri. Masalan: 08:00 - 17:00")
            if norm not in hours:
                hours.append(norm)
        if not hours:
            raise Invalid(f"«{uz}» smenasiga kamida bitta ish vaqti yozing (masalan 08:00 - 17:00).")
        if len(hours) > MAX_HOURS:
            raise Invalid(f"Bitta smenaga {MAX_HOURS} tadan ko'p vaqt qo'shilmasin.")
        oid = str(raw.get("id") or "").strip()
        if not oid or oid not in known or oid in ids:
            oid = _new_id("s", known | ids)
        ids.add(oid)
        out.append({"id": oid, "uz": uz, "ru": ru, "hours": hours})
    _check_labels(out, "smenalar")
    cfg = await _read_db()
    old = [dict(s) for s in (cfg.get("staff_shifts") or DEFAULT_STAFF_SHIFTS)]
    cfg["staff_shifts"] = None if out == [dict(s) for s in DEFAULT_STAFF_SHIFTS] else out
    await _save(cfg, actor, f"smenalar: {len(out)} ta")
    updated = await _sync_employee_hours(old, out)
    return {"shifts": out, "updated": updated}


async def reset_shifts(actor=None):
    """Standart smenalarga qaytaradi; xodimlar ish vaqti ham shunga moslanadi.
    Ish vaqti yangilangan xodimlar soni qaytadi."""
    cfg = await _read_db()
    old = [dict(s) for s in (cfg.get("staff_shifts") or DEFAULT_STAFF_SHIFTS)]
    cfg.pop("staff_shifts", None)
    await _save(cfg, actor, "smenalar: standart")
    return await _sync_employee_hours(old, [dict(s) for s in DEFAULT_STAFF_SHIFTS])


# ---------- smena o'zgarsa — xodimlar ish vaqti ham o'zgaradi ----------
def _hours_map(old_hours, new_hours):
    """Bitta smenaning eski → yangi vaqtlari. O'chirilgan vaqt yangi qo'shilgan
    vaqtga tartib bo'yicha mos keladi (1-o'chirilgan → 1-qo'shilgan). Qo'shilgan
    vaqt yo'q, lekin smenada bitta vaqt qolgan bo'lsa — o'shanga."""
    out = {h: h for h in old_hours if h in new_hours}
    removed = [h for h in old_hours if h not in new_hours]
    added = [h for h in new_hours if h not in old_hours]
    for k, h in enumerate(removed):
        if added:
            out[h] = added[min(k, len(added) - 1)]
        elif len(new_hours) == 1:
            out[h] = new_hours[0]
    return out


def shift_remap(old_items, new_items):
    """Eski va yangi smenalardan xodim ish vaqtini o'zgartiruvchi funksiya yasaydi.

    Xodim ish vaqti bazada «{smena} · HH:MM - HH:MM» yoki faqat «HH:MM - HH:MM».
    Smenalar id bo'yicha taqqoslanadi: nomi o'zgarsa — yangi nom, vaqti o'zgarsa —
    yangi vaqt. Smena nomisiz yozilgan vaqt faqat bir ma'noli bo'lsa (shu vaqt bor
    barcha smenalarda bir xil o'zgargan bo'lsa) yangilanadi. Funksiya
    `remap(work_hours, shift)` → yangi qiymat yoki None (o'zgarmaydi)."""
    def hours_of(item):
        return [norm_hours(h) or str(h) for h in (item.get("hours") or [])]

    defaults = {d["id"]: d for d in DEFAULT_STAFF_SHIFTS}
    new_by_id = {s.get("id"): s for s in new_items}
    rules, late, plain = {}, [], {}
    for o in old_items:
        old_hours = hours_of(o)
        n = new_by_id.get(o.get("id"))
        if not n:  # smena o'chirildi — uning vaqtlari noaniq bo'lib qoladi
            for h in old_hours:
                plain.setdefault(h, set()).add(None)
            continue
        hmap = _hours_map(old_hours, hours_of(n))
        for h in old_hours:
            plain.setdefault(h, set()).add(hmap.get(h))
        rule = (n["uz"], hmap, n["uz"] != o.get("uz"))
        for name in (o.get("uz"), o.get("ru")):
            if name:
                rules.setdefault(name, rule)
        d = defaults.get(o.get("id"))
        if d:  # tahrirdan oldingi standart nom bilan yozilganlar ham topilsin
            late += [(d["uz"], rule), (d["ru"], rule)]
    for name, rule in late:
        rules.setdefault(name, rule)
    plain_map = {}
    for h, targets in plain.items():
        if len(targets) == 1:
            (target,) = targets
            if target and target != h:
                plain_map[h] = target

    def remap(work_hours, shift=None):
        wh = str(work_hours or "").strip()
        if not wh:
            return None
        if " · " in wh:
            name, hrs = (p.strip() for p in wh.rsplit(" · ", 1))
        else:
            name, hrs = "", wh
        nh = norm_hours(hrs)
        rule = rules.get(name) if name else rules.get(str(shift or "").strip())
        if rule:
            new_name, hmap, renamed = rule
            mapped = hmap.get(nh) if nh else None
            new_hrs = mapped if mapped and mapped != nh else hrs
            if not name:
                new = new_hrs
            elif renamed or new_hrs != hrs:
                new = f"{new_name} · {new_hrs}"
            else:  # smena o'zgarmagan — eski (masalan ruscha) yozuvga tegilmaydi
                return None
        elif not name and nh in plain_map:
            new = plain_map[nh]
        else:
            return None
        return new if new != wh else None

    return remap


async def _sync_employee_hours(old_items, new_items):
    """Smenalar saqlangandan keyin xodimlar ish vaqtini moslaydi (soni qaytadi)."""
    from database import queries as q
    if [dict(s) for s in old_items] == [dict(s) for s in new_items]:
        return 0
    try:
        return await q.remap_work_hours(shift_remap(old_items, new_items))
    except Exception:
        logger.exception("Smena o'zgargandan keyin xodimlar ish vaqtini yangilab bo'lmadi")
        return 0


# ================= MUHARRIR MODELI (bot + Mini App) =================
def step_group(form, step):
    """Savol ostidagi tugmalar qayerdan: i18n guruhi, smena ro'yxati yoki None."""
    if form_key(form) == STAFF and step.key == "shift":
        return "staff_shifts"
    if form_key(form) == STAFF and step.key == "work_hours":
        return "staff_hours"
    if step.kind == "choice" and step.choices:
        return step.choices
    return None


# Tugmalari boshqa joydan keladigan savollar (muharrirda izoh)
_DYNAMIC_NOTES = {
    "branch": ("Filiallar ro'yxatidan (🏢 Filiallar)", "Из списка филиалов"),
    "position": ("Lavozimlar ro'yxatidan (🏷 Lavozimlar)", "Из списка должностей"),
    "role": ("Lavozimlar ro'yxatidan (🏷 Lavozimlar)", "Из списка должностей"),
    "city": ("Viloyatlar ro'yxati", "Список областей"),
    "district": ("Tanlangan viloyat tumanlari", "Районы выбранной области"),
    "position_extra": ("Lavozimga qarab avtomatik", "Автоматически по должности"),
}


def _used_in():
    from services import forms
    out = {}
    for form in FORM_KEYS:
        for st in forms.steps(form):
            g = step_group(form, st)
            if g and g in i18n.CHOICES and form not in out.setdefault(g, []):
                out[g].append(form)
    return out


def editor_model(lang="uz"):
    """Muharrir uchun to'liq holat: savollar, tugma guruhlari, smenalar."""
    from services import forms
    lang = i18n.norm_lang(lang)
    used = _used_in()
    out = {"forms": {}, "groups": {}, "shifts": staff_shifts(),
           "shifts_custom": staff_shifts_custom(),
           "default_shifts": [dict(s) for s in DEFAULT_STAFF_SHIFTS]}
    for form in FORM_KEYS:
        items = []
        for num, st in enumerate(forms.steps(form), 1):
            group = step_group(form, st)
            note = _DYNAMIC_NOTES.get(st.kind) or _DYNAMIC_NOTES.get(st.key)
            q_uz, q_ru = question(form, st.key, "uz"), question(form, st.key, "ru")
            items.append({
                "key": st.key, "num": num, "kind": st.kind,
                "label": st.label(lang),
                "question": {"uz": q_uz or "", "ru": q_ru or ""},
                "default": {"uz": forms.default_prompt(form, st.key, "uz"),
                            "ru": forms.default_prompt(form, st.key, "ru")},
                "custom": bool(q_uz or q_ru),
                "group": group,
                "options_note": (note[1] if lang == "ru" else note[0])
                if note and not group else None,
            })
        out["forms"][form] = items
    for g in groups():
        out["groups"][g] = {
            "title": group_title(g, lang),
            "options": i18n.options(g),
            "default": i18n.default_options(g),
            "locked": g in i18n.LOCKED_CHOICE_GROUPS,
            "custom": is_custom_group(g),
            "used_in": used.get(g, []),
        }
    return out
