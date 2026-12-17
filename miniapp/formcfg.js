/* Gulnora Farm Mini App — 📝 anketa savollari, tugmalari va smenalar muharriri.
 *   #/hr/forms                       — ro'yxat: 📝 Ishga ariza / 🏢 Xodim ro'yxati / 🕒 Smenalar
 *   #/hr/forms/q/{form}/{key}        — bitta savol: matni (uz/ru) + ostidagi tugmalar
 *   #/admin/forms[...]               — xuddi shu (administrator paneli ichida)
 * Serverda: /api/v1/app/form-config (admin + HR). Botdagi «📝 Anketa savollari»
 * bilan bitta sozlama. panels.js dan keyin, app.js dan oldin yuklanadi.
 * DOM faqat textContent orqali quriladi (innerHTML yo'q). */
(() => {
  "use strict";
  const G = () => window.GF;
  const U = () => window.GFPanels.ui;

  const FT = {
    uz: {
      tForms: "📝 Anketa savollari", hForms: "Savollar, tugmalar, smenalar va ish vaqti",
      apply: "📝 Ishga ariza", staff_reg: "🏢 Xodim ro'yxati", shifts: "🕒 Smenalar",
      intro: "Nomzod ishga ariza topshirganda va xodim ro'yxatdan o'tganda chiqadigan savollar, tugmalar va smenalarni o'zgartiring. O'zgarish botda ham, ilovada ham darrov ishlaydi.",
      changed: "✏️ o'zgartirilgan", btnsChanged: "🔘 tugmalar o'zgargan", nBtns: "{0} ta tugma",
      qUz: "Savol matni — o'zbekcha", qRu: "Savol matni — ruscha",
      qHint: "Bo'sh qoldirsangiz — standart matn ishlatiladi.", stdIs: "Standart: {0}",
      saveQ: "💾 Savolni saqlash", resetQ: "↩️ Standart matn", resetQq: "Savol standart matnga qaytarilsinmi?",
      saved: "Saqlandi ✅", resetOk: "Standart holat tiklandi",
      btns: "🔘 Savol ostidagi tugmalar", optUz: "O'zbekcha", optRu: "Ruscha (ixtiyoriy)",
      addOpt: "➕ Tugma qo'shish", saveOpts: "💾 Tugmalarni saqlash", resetOpts: "↩️ Standart tugmalar",
      resetOptsQ: "Tugmalar standart holatga qaytarilsinmi?", delQ: "«{0}» tugmasi o'chirilsinmi?",
      locked: "🔒 Bu javob tizimda ishlatiladi — faqat matnini o'zgartirish mumkin.",
      shared: "ℹ️ Bu tugmalar ikkala anketada umumiy (ariza va xodim ro'yxati).",
      shiftHint: "💡 Ish vaqtini tugmaning o'ziga yozsangiz bo'ladi: «🌞 Ertalabki smena (08:00 - 17:00)».",
      noBtns: "Bu savolda tahrirlanadigan tugma yo'q.",
      shTitle: "🕒 Smenalar va ish vaqti", shIntro: "Xodim avval smenani, keyin shu smenaning ish vaqtini tanlaydi (yoki o'zi yozadi). Har smenaga bir yoki bir nechta tayyor vaqt qo'shing.",
      shName: "Smena nomi — o'zbekcha", shNameRu: "Ruscha (ixtiyoriy)", shHours: "⏰ Ish vaqtlari (nechidan nechigacha)",
      shHoursPh: "08:00 - 17:00", shAddHour: "Qo'shish", shAdd: "➕ Smena qo'shish", shSave: "💾 Smenalarni saqlash",
      shReset: "↩️ Standart smenalar", shResetQ: "Smenalar standart holatga qaytarilsinmi?",
      shDelQ: "«{0}» smenasi o'chirilsinmi?", shNeedHour: "Har smenaga kamida bitta ish vaqti kiriting.",
      shNew: "Yangi smena", hourBad: "Vaqtni «08:00 - 17:00» ko'rinishida yozing.",
      shFrom: "🕗 Boshlanishi (dan)", shTo: "🕔 Tugashi (gacha)", shUpdHour: "✔️ O'zgartirish",
      shCancel: "Bekor qilish", hourPick: "Boshlanish va tugash vaqtini tanlang.",
      hourSame: "Boshlanish va tugash vaqti bir xil bo'lmasin.",
      shTimeHint: "Vaqtni bosing — soat tanlagich ochiladi (masalan 12:00). Tayyor vaqtni o'zgartirish uchun ustiga bosing.",
      shSyncNote: "💡 Saqlaganingizdan keyin shu smenada ishlaydigan barcha xodimlarning ish vaqti ham avtomatik yangilanadi.",
      savedSync: "Saqlandi ✅ · {0} ta xodimning ish vaqti yangilandi",
      up: "Yuqoriga", down: "Pastga", del: "O'chirish", needUz: "O'zbekcha matnni kiriting.",
    },
    ru: {
      tForms: "📝 Вопросы анкет", hForms: "Вопросы, кнопки, смены и время работы",
      apply: "📝 Анкета на работу", staff_reg: "🏢 Регистрация сотрудника", shifts: "🕒 Смены",
      intro: "Меняйте вопросы, кнопки и смены, которые видят кандидаты и сотрудники при заполнении анкеты. Изменения сразу работают и в боте, и в приложении.",
      changed: "✏️ изменён", btnsChanged: "🔘 кнопки изменены", nBtns: "Кнопок: {0}",
      qUz: "Текст вопроса — узбекский", qRu: "Текст вопроса — русский",
      qHint: "Если оставить пустым — используется стандартный текст.", stdIs: "Стандартный: {0}",
      saveQ: "💾 Сохранить вопрос", resetQ: "↩️ Стандартный текст", resetQq: "Вернуть стандартный текст вопроса?",
      saved: "Сохранено ✅", resetOk: "Стандартные значения восстановлены",
      btns: "🔘 Кнопки под вопросом", optUz: "Узбекский", optRu: "Русский (необязательно)",
      addOpt: "➕ Добавить кнопку", saveOpts: "💾 Сохранить кнопки", resetOpts: "↩️ Стандартные кнопки",
      resetOptsQ: "Вернуть стандартные кнопки?", delQ: "Удалить кнопку «{0}»?",
      locked: "🔒 Этот ответ используется системой — можно менять только текст.",
      shared: "ℹ️ Эти кнопки общие для обеих анкет (заявка и регистрация).",
      shiftHint: "💡 Время работы можно указать прямо в кнопке: «🌞 Утренняя смена (08:00 - 17:00)».",
      noBtns: "У этого вопроса нет редактируемых кнопок.",
      shTitle: "🕒 Смены и время работы", shIntro: "Сотрудник сначала выбирает смену, затем время работы этой смены (или пишет сам). Добавьте каждой смене один или несколько вариантов времени.",
      shName: "Название смены — узбекский", shNameRu: "Русский (необязательно)", shHours: "⏰ Время работы (с — до)",
      shHoursPh: "08:00 - 17:00", shAddHour: "Добавить", shAdd: "➕ Добавить смену", shSave: "💾 Сохранить смены",
      shReset: "↩️ Стандартные смены", shResetQ: "Вернуть стандартные смены?",
      shDelQ: "Удалить смену «{0}»?", shNeedHour: "Укажите хотя бы одно время для каждой смены.",
      shNew: "Новая смена", hourBad: "Укажите время в виде «08:00 - 17:00».",
      shFrom: "🕗 Начало (с)", shTo: "🕔 Конец (до)", shUpdHour: "✔️ Изменить",
      shCancel: "Отмена", hourPick: "Выберите время начала и конца.",
      hourSame: "Время начала и конца не должно совпадать.",
      shTimeHint: "Нажмите на время — откроется выбор часов (например 12:00). Чтобы изменить готовое время, нажмите на него.",
      shSyncNote: "💡 После сохранения время работы всех сотрудников этой смены обновится автоматически.",
      savedSync: "Сохранено ✅ · обновлено время работы у {0} сотрудников",
      up: "Выше", down: "Ниже", del: "Удалить", needUz: "Введите текст на узбекском.",
    },
  };
  const F = (key, ...args) => {
    const L = (G() && G().lang()) || "uz";
    let s = (FT[L] && FT[L][key]) || FT.uz[key];
    if (s === undefined) return key;
    args.forEach((a, i) => { s = s.replace(`{${i}}`, a); });
    return s;
  };
  const h = (...a) => G().h(...a);
  const api = (...a) => G().api(...a);
  const FORMS = ["apply", "staff_reg"];
  const SHIFT_GROUPS = ["staff_shifts", "staff_hours"];
  const ST = { tab: "apply" };
  const firstLine = (s) => String(s || "").split("\n").find((x) => x.trim()) || "";
  // «8-17», «08:00-17:00», «8:00 – 17:00» → tekshiruv serverda (norm_hours); bu yerda faqat qo'pol filtr
  // «8:00» / «08:00» → «08:00» (type=time qiymati); noto'g'ri — ""
  const hhmm = (v) => {
    const m = /^\s*(\d{1,2})[:.](\d{2})/.exec(String(v || ""));
    if (!m || +m[1] > 23 || +m[2] > 59) return "";
    return `${m[1].padStart(2, "0")}:${m[2]}`;
  };

  async function load() { return api("GET", "/form-config"); }

  // =====================================================================
  //                       RO'YXAT (#/hr/forms, #/admin/forms)
  // =====================================================================
  async function list(box, base) {
    const g = G();
    const u = U();
    const m = await load();
    const again = () => u.view(box, () => list(box, base));
    u.fill(box, g.hintBox(F("intro"), "📝"),
      u.subTabs([["apply", F("apply")], ["staff_reg", F("staff_reg")], ["shifts", F("shifts")]], ST.tab,
        (k) => { ST.tab = k; again(); }));
    if (ST.tab === "shifts") return u.add(box, shiftsEditor(m, again));
    const rows = m.forms[ST.tab].map((q) => {
      const grp = q.group && m.groups[q.group];
      const btnInfo = grp ? (grp.custom ? F("btnsChanged") : F("nBtns", grp.options.length))
        : (SHIFT_GROUPS.includes(q.group) ? (m.shifts_custom ? F("btnsChanged") : F("shifts")) : null);
      const shown = firstLine((q.question[g.lang()] || q.question.uz) || q.default[g.lang()] || q.default.uz);
      return h("button", { class: "row", type: "button", onclick: () => g.go(`${base}/q/${ST.tab}/${q.key}`) },
        h("span", { class: "ico", "aria-hidden": "true" }, String(q.num)),
        h("span", { class: "body" }, h("div", { class: "title" }, q.label),
          h("div", { class: "meta" }, shown),
          (q.custom || btnInfo) ? h("div", { class: "tags" },
            q.custom ? u.badge(F("changed"), "warn") : null,
            btnInfo ? u.badge(btnInfo, grp && grp.custom || (!grp && m.shifts_custom) ? "warn" : "muted") : null) : null),
        g.chev());
    });
    u.add(box, h("div", { class: "list" }, ...rows));
  }

  // =====================================================================
  //                 BITTA SAVOL (#/.../forms/q/{form}/{key})
  // =====================================================================
  async function questionPage(base, form, key) {
    const u = U();
    const box = u.page(base, F("tForms"), F(form) || "");
    await u.view(box, () => question(box, base, form, key));
  }

  async function question(box, base, form, key) {
    const g = G();
    const u = U();
    const m = await load();
    const again = () => u.view(box, () => question(box, base, form, key));
    const q = (m.forms[form] || []).find((x) => x.key === key);
    if (!q) return u.fill(box, u.emptyEl());
    const area = (lang) => {
      const ta = h("textarea", { class: "field", maxlength: 1000, rows: 4, placeholder: q.default[lang] });
      ta.value = q.question[lang] || q.default[lang] || "";
      return ta;
    };
    const uz = area("uz");
    const ru = area("ru");
    // Standart matn bilan bir xil qoldirilsa — «o'zgartirilmagan» deb saqlanadi
    const val = (ta, lang) => { const v = ta.value.trim(); return v === (q.default[lang] || "").trim() ? "" : v; };
    u.fill(box,
      h("div", { class: "req" },
        h("div", { class: "req-head" }, h("div", { class: "title" }, `${q.num}. ${q.label}`),
          q.custom ? u.badge(F("changed"), "warn") : null),
        g.group(F("qUz"), uz), g.group(F("qRu"), ru),
        h("div", { class: "hint" }, F("qHint")),
        h("div", { class: "card-actions wrap" },
          u.act(F("saveQ"), "", () => api("PUT", `/form-config/questions/${form}/${key}`,
            { uz: val(uz, "uz"), ru: val(ru, "ru") }), { ok: F("saved"), after: again }),
          q.custom ? u.act(F("resetQ"), "secondary", () => api("PUT", `/form-config/questions/${form}/${key}`,
            { uz: "", ru: "" }), { confirm: F("resetQq"), ok: F("resetOk"), after: again }) : null)));
    if (q.group && m.groups[q.group]) return u.add(box, optionsEditor(m, q.group, again));
    if (SHIFT_GROUPS.includes(q.group)) return u.add(box, shiftsEditor(m, again));
    u.add(box, q.options_note ? g.hintBox(q.options_note, "🔘") : null);
  }

  // ---------------- tugmalar ----------------
  function moveBtns(arr, i, redraw, onDelete) {
    const g = G();
    const btn = (label, glyph, fn, disabled, cls) => h("button", {
      class: "icon-btn" + (cls ? " " + cls : ""), type: "button", "aria-label": label, title: label, disabled: disabled || null,
      onclick: () => { g.haptic("light"); fn(); } }, glyph);
    return h("div", { class: "fc-move" },
      btn(F("up"), "↑", () => { [arr[i - 1], arr[i]] = [arr[i], arr[i - 1]]; redraw(); }, i === 0),
      btn(F("down"), "↓", () => { [arr[i + 1], arr[i]] = [arr[i], arr[i + 1]]; redraw(); }, i === arr.length - 1),
      onDelete ? btn(F("del"), g.icon("trash"), onDelete, arr.length <= 1, "off") : null);
  }

  function optionsEditor(m, group, again) {
    const g = G();
    const u = U();
    const grp = m.groups[group];
    const opts = grp.options.map((o) => ({ ...o }));
    const wrap = h("div");
    const rowsBox = h("div", { class: "fc-items" });
    const input = (o, lang, ph) => {
      const el = h("input", { class: "field", type: "text", maxlength: 60, placeholder: ph || "" });
      el.value = o[lang] || "";
      el.addEventListener("input", () => { o[lang] = el.value; });
      return el;
    };
    const redraw = () => {
      u.fill(rowsBox, ...opts.map((o, i) => h("div", { class: "fc-item" },
        h("div", { class: "fc-num" }, String(i + 1)),
        h("div", { class: "fc-fields" }, input(o, "uz", F("optUz")), input(o, "ru", F("optRu"))),
        moveBtns(opts, i, redraw, grp.locked ? null : async () => {
          if (!(await g.ask(F("delQ", o.uz || "…")))) return;
          opts.splice(i, 1); redraw();
        }))));
    };
    redraw();
    const notes = [
      grp.locked ? F("locked") : null,
      grp.used_in.length > 1 ? F("shared") : null,
      group === "shift" ? F("shiftHint") : null,
    ].filter(Boolean);
    u.fill(wrap, h("h2", null, F("btns")),
      ...notes.map((n) => h("div", { class: "hint" }, n)),
      h("div", { class: "req" }, h("div", { class: "grp-label" }, grp.title), rowsBox,
        !grp.locked ? h("button", { class: "btn ghost sm", type: "button", onclick: () => {
          if (opts.length >= 20) return;
          opts.push({ uz: "", ru: "" }); redraw();
          const last = rowsBox.lastElementChild && rowsBox.lastElementChild.querySelector("input");
          if (last) last.focus();
        } }, F("addOpt")) : null,
        h("div", { class: "card-actions wrap" },
          u.act(F("saveOpts"), "", () => {
            if (opts.some((o) => !String(o.uz || "").trim())) throw new Error(F("needUz"));
            return api("PUT", `/form-config/choices/${group}`, { options: opts });
          }, { ok: F("saved"), after: again }),
          grp.custom ? u.act(F("resetOpts"), "secondary", () => api("DELETE", `/form-config/choices/${group}`),
            { confirm: F("resetOptsQ"), ok: F("resetOk"), after: again }) : null)));
    return wrap;
  }

  // ---------------- smenalar va ish vaqti ----------------
  function shiftsEditor(m, again) {
    const g = G();
    const u = U();
    const shifts = m.shifts.map((s) => ({ ...s, hours: [...s.hours] }));
    const wrap = h("div");
    const itemsBox = h("div");
    const nameInput = (s, lang, ph) => {
      const el = h("input", { class: "field", type: "text", maxlength: 60, placeholder: ph });
      el.value = s[lang] || "";
      el.addEventListener("input", () => { s[lang] = el.value; });
      return el;
    };
    // «dan — gacha» soat tanlagichi (type=time): telefonda faqat raqamli klaviatura
    // chiqib, «:» yozib bo'lmasligi muammosi yo'q — 12:00 ni bevosita tanlaydi.
    const timeIn = (label, val) => h("input", { class: "field", type: "time", step: 60,
                                                value: hhmm(val), "aria-label": label });
    const hoursBox = (s) => {
      const box = h("div", { class: "fc-hours" });
      let editing = -1;  // ustiga bosilgan (tahrirlanayotgan) vaqt
      const draw = () => {
        const cur = editing >= 0 ? String(s.hours[editing] || "").split(/\s*[-–—]\s*/) : [];
        const from = timeIn(F("shFrom"), cur[0]);
        const to = timeIn(F("shTo"), cur[1]);
        const push = () => {
          const a = hhmm(from.value), b = hhmm(to.value);
          if (!a || !b) return g.toast(F("hourPick"), true);
          if (a === b) return g.toast(F("hourSame"), true);
          const v = `${a} - ${b}`;
          const dup = s.hours.indexOf(v);
          if (editing >= 0) {
            if (dup >= 0 && dup !== editing) s.hours.splice(editing, 1);
            else s.hours[editing] = v;
          } else if (dup < 0) s.hours.push(v);
          editing = -1;
          draw();
        };
        u.fill(box,
          h("div", { class: "fc-chips" }, ...s.hours.map((hr, i) => h("span", { class: "fc-chip" + (i === editing ? " on" : "") },
            h("button", { class: "fc-chip-t", type: "button", "aria-label": `${F("shUpdHour")}: ${hr}`,
                          onclick: () => { editing = i; draw(); } }, `⏰ ${hr}`),
            h("button", { class: "fc-chip-x", type: "button", "aria-label": F("del"),
                          onclick: () => { s.hours.splice(i, 1); if (editing === i) editing = -1; draw(); } }, "×")))),
          h("div", { class: "fc-time" },
            h("label", { class: "fc-time-f" }, h("span", null, F("shFrom")), from),
            h("span", { class: "fc-time-sep", "aria-hidden": "true" }, "—"),
            h("label", { class: "fc-time-f" }, h("span", null, F("shTo")), to)),
          h("div", { class: "fc-add" },
            h("button", { class: "btn secondary sm", type: "button", onclick: push },
              editing >= 0 ? F("shUpdHour") : F("shAddHour")),
            editing >= 0 ? h("button", { class: "btn ghost sm", type: "button",
                                         onclick: () => { editing = -1; draw(); } }, F("shCancel")) : null),
          h("div", { class: "hint" }, F("shTimeHint")));
      };
      draw();
      return box;
    };
    const redraw = () => {
      u.fill(itemsBox, ...shifts.map((s, i) => h("div", { class: "req" },
        h("div", { class: "req-head" }, h("div", { class: "title" }, `${i + 1}. ${s.uz || F("shNew")}`),
          moveBtns(shifts, i, redraw, async () => {
            if (!(await g.ask(F("shDelQ", s.uz || "…")))) return;
            shifts.splice(i, 1); redraw();
          })),
        h("div", { class: "two-col" }, g.group(F("shName"), nameInput(s, "uz", "☀️ Kunduzgi smena")),
          g.group(F("shNameRu"), nameInput(s, "ru", "☀️ Дневная смена"))),
        g.group(F("shHours"), hoursBox(s)))));
    };
    redraw();
    const synced = (d) => (d && d.employees_updated ? F("savedSync", d.employees_updated) : F("saved"));
    u.fill(wrap, h("h2", null, F("shTitle")), h("div", { class: "hint" }, F("shIntro")),
      h("div", { class: "notice ok" }, F("shSyncNote")), itemsBox,
      shifts.length < 8 ? h("button", { class: "btn ghost sm", type: "button", onclick: () => {
        if (shifts.length >= 8) return;
        shifts.push({ uz: "", ru: "", hours: [] }); redraw();
      } }, F("shAdd")) : null,
      h("div", { class: "card-actions wrap" },
        u.act(F("shSave"), "", () => {
          if (shifts.some((s) => !String(s.uz || "").trim())) throw new Error(F("needUz"));
          if (shifts.some((s) => !s.hours.length)) throw new Error(F("shNeedHour"));
          return api("PUT", "/form-config/shifts", { shifts });
        }, { ok: synced, after: again }),
        m.shifts_custom ? u.act(F("shReset"), "secondary", () => api("DELETE", "/form-config/shifts"),
          { confirm: F("shResetQ"), ok: (d) => (d && d.employees_updated ? F("savedSync", d.employees_updated)
                                                                       : F("resetOk")), after: again }) : null));
    return wrap;
  }

  /** panels.js dan: HR va admin qobig'idagi «📝 Anketa savollari» bo'limi. */
  function route(base, parts) {
    // parts: ["q", form, key]
    if (parts[0] === "q" && FORMS.includes(parts[1]) && parts[2]) return questionPage(base, parts[1], parts[2]);
    return G().go(base);
  }

  window.GFForms = { list, route, F };
})();
