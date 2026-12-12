/* Gulnora Farm Mini App — 7-bosqich.
 *   #/employee/advance     — 💵 xodim: shu oy avans so'roviga javob (miqdor + karta)
 *   #/hr/advance           — 💵 HR: ro'yxat, Excel, moliyaga yuborish, boshidan, sozlamalar
 *   #/hr/vacancies[/id]    — 💼 HR: vakansiyalar (yaratish, tahrir, yopish/ochish, o'chirish)
 *   #/birthdays            — 🎂 tug'ilgan kunlar + 🎉 tabriklash (rahbar — o'z filiali)
 *   bosh sahifa            — 🔍 umumiy qidiruv (HR/admin/direktor)
 * panels.js va ai.js dan keyin, app.js dan oldin yuklanadi. DOM faqat textContent
 * orqali quriladi (innerHTML yo'q); karta raqami serverdan faqat yashirin keladi. */
(() => {
  "use strict";
  const P = (window.GFPanels = window.GFPanels || { meta: {}, routes: {} });
  const G = () => window.GF;
  const U = () => P.ui;

  const XT = {
    uz: {
      som: "so'm", save: "💾 Saqlash", saved: "Saqlandi ✅", sent: "Yuborildi ✅",
      // 💵 avans — xodim
      advTitle: "Avans", advSub: "To'lov sanasi: {0}",
      advNotStarted: "Avans so'rovi hali boshlanmagan", advNotStartedH: "Har oy {0}-sanada ochiladi — bot orqali xabar keladi.",
      advDisabled: "Avans so'rovi o'chirilgan", advDisabledH: "Savollar bo'lsa, HR bo'limiga murojaat qiling.",
      advLocked: "Ro'yxat moliya bo'limiga yuborilgan — endi o'zgartirib bo'lmaydi. Kerak bo'lsa HR bo'limiga murojaat qiling.",
      advIn: "Siz avans ro'yxatidasiz", advOut: "Bu oy avans olmaysiz", advNone: "Bu oy javob bermagansiz",
      advChange: "✏️ Javobni o'zgartirish", advAmount: "Qancha avans kerak?", advOther: "✏️ Boshqa summa",
      advOtherPh: "Masalan: 2 000 000", advOtherH: "Oyligingiz: {0} — undan oshmasin.",
      advCard: "Qaysi kartaga o'tkazilsin?", advSaved: "💳 {0} · {1}", advNewCard: "➕ Boshqa karta",
      advCardPh: "8600 0000 0000 0000", advCardH: "Faqat Uzcard (8600…), Humo (9860…) yoki Ipak Yo'li Bank kartasi.",
      advCardBad: "Bu karta qabul qilinmaydi", advCardShort: "16 ta raqam kiriting",
      advSubmit: "✅ Avans olaman", advDecline: "Bu oy kerak emas", advDeclineQ: "Bu oy avans olmaysizmi?",
      advPickAmount: "Avans miqdorini tanlang.", advDone: "Avans so'rovingiz qabul qilindi ✅", advDeclined: "Tushunarli — bu oy avanssiz.",
      advSummasiz: "Summa so'ralmaydi — karta raqamingiz bilan ro'yxatga qo'shilasiz.",
      // 💵 avans — HR
      tAdvance: "💵 Avans", hAdvance: "Ro'yxat, Excel, moliyaga yuborish, sozlamalar",
      kIn: "Ro'yxatda", kOut: "Kerak emas", kWait: "Javobsiz", kSum: "Jami summa",
      hrReleased: "📤 Ro'yxat moliya bo'limiga yuborilgan — xodimlar javobi qulflangan.",
      hrNotSent: "Bu oy so'rov hali yuborilmagan (har oy {0}-sanada avtomatik).",
      hrXlsx: "📨 Excel'ni chatga", hrRelease: "📤 Moliyaga yuborish", hrReleaseQ: "{0} kishilik ro'yxat moliya bo'limiga yuborilsinmi? Shundan keyin javoblar qulflanadi.",
      hrRestart: "🔄 Boshidan yuborish", hrRestartQ: "Shu oydagi BARCHA javoblar o'chiriladi va so'rov barcha xodimlarga qayta yuboriladi. Davom etilsinmi?",
      hrRestartOk: "O'chirildi: {0} · so'rov {1} xodimga yuborilmoqda", hrReleaseOk: "Moliyaga yuborildi: {0} kishi",
      hrList: "Avans oluvchilar ({0})", hrEmpty: "Hali hech kim avans so'ramagan",
      setTitle: "Sozlamalar", setOn: "Avans so'rovi", setOnH: "Har oy xodimlarga avtomatik yuboriladi",
      setSum: "Summa so'ralsin", setSumH: "O'chiq bo'lsa — xodim faqat karta raqamini yuboradi",
      setPrompt: "So'rov kuni (1–28)", setPay: "To'lov kuni (1–28)", setAmounts: "Avans miqdorlari",
      setAmountsH: "Vergul bilan: 1 320 000, 2 640 000", setAmountsPh: "1 320 000, 2 640 000, 3 520 000",
      // 💼 vakansiyalar
      tVac: "💼 Vakansiyalar", hVac: "Yaratish, tahrirlash, yopish va qayta ochish",
      vActive: "Faol", vClosed: "Yopilgan", vNew: "➕ Yangi vakansiya", vNewT: "Yangi vakansiya",
      vEmpty: "Bu ro'yxat bo'sh", vEmptyH: "«Yangi vakansiya» tugmasi bilan e'lon yarating.",
      vApps: "📥 {0} ta ariza", vAppsNew: "{0} yangi", vOpen: "ochiq", vShut: "yopilgan", vFromMgr: "rahbar so'rovi",
      vEdit: "✏️ Tahrirlash", vClose: "❌ Yopish", vCloseQ: "«{0}» yopilsinmi? Nomzodlar uni ko'rmaydi.", vReopen: "♻️ Qayta ochish",
      vDel: "🗑 O'chirish", vDelQ: "«{0}» butunlay o'chirilsinmi? Qaytarib bo'lmaydi.", vDeleted: "O'chirildi",
      vClosedOk: "Yopildi", vOpenedOk: "Qayta ochildi ✅", vCreated: "Vakansiya e'lon qilindi ✅", vCreatedOff: "Vakansiya saqlandi (yopiq)",
      vPublish: "Darhol e'lon qilinsin", vPublishH: "O'chiq bo'lsa — yopiq holda saqlanadi",
      vBranch: "Filial", vNoBranch: "— Filialsiz (umumiy) —", vAnyBranch: "Filialsiz", vOwn: "Yoki o'zingiz yozing…",
      f_title: "Lavozim", f_job_type: "Ish turi", f_shift: "Smena", f_salary: "Oylik", f_work_time: "Ish vaqti",
      f_staff_count: "Nechta xodim", f_experience: "Tajriba", f_requirements: "Talablar",
      f_responsibilities: "Mas'uliyatlar", f_conditions: "Ish sharoiti",
      ph_salary: "Masalan: 5 000 000 so'm", ph_staff_count: "Masalan: 2", ph_experience: "Masalan: 1 yildan",
      vTitleReq: "Lavozim nomini kiriting.",
      // 🎂 tug'ilgan kunlar
      bdTitle: "Tug'ilgan kunlar", bdHint: "Xodimlarni tabriklang — xabar botdan boradi",
      bdToday: "🎉 Bugun", bdRecent: "Yaqinda o'tgan", bdWeek: "Shu hafta", bdLater: "Keyinroq",
      bdAge: "{0} yosh", bdIn: "{0} kundan keyin", bdAgo: "{0} kun oldin", bdTomorrow: "ertaga",
      bdGreet: "🎉 Tabriklash", bdGreetSend: "🎉 Yuborish", bdGreeted: "✅ Tabrikladingiz", bdOthers: "{0} kishi tabrikladi",
      bdNoTg: "botga ulanmagan", bdEmpty: "Yaqin kunlarda tug'ilgan kun yo'q", bdEmptyH: "Sana xodim profilidagi «Tug'ilgan sana»dan olinadi.",
      bdSent: "Tabrik yuborildi 🎉", bd30: "30 kun", bd90: "90 kun",
      // 🔍 qidiruv
      sPh: "Xodim, nomzod, telefon, vakansiya…", sEmp: "Xodimlar", sApps: "Arizalar", sVac: "Vakansiyalar",
      sNone: "Hech narsa topilmadi", sMin: "Kamida 2 ta belgi yozing",
    },
    ru: {
      som: "сум", save: "💾 Сохранить", saved: "Сохранено ✅", sent: "Отправлено ✅",
      advTitle: "Аванс", advSub: "Дата выплаты: {0}",
      advNotStarted: "Сбор заявок на аванс ещё не начался", advNotStartedH: "Открывается {0}-го числа каждого месяца — бот пришлёт уведомление.",
      advDisabled: "Заявки на аванс отключены", advDisabledH: "По вопросам обращайтесь в отдел кадров.",
      advLocked: "Список передан в финансовый отдел — изменить уже нельзя. При необходимости обратитесь в отдел кадров.",
      advIn: "Вы в списке на аванс", advOut: "В этом месяце без аванса", advNone: "Вы ещё не ответили",
      advChange: "✏️ Изменить ответ", advAmount: "Какой аванс нужен?", advOther: "✏️ Другая сумма",
      advOtherPh: "Например: 2 000 000", advOtherH: "Ваш оклад: {0} — не больше него.",
      advCard: "На какую карту перевести?", advSaved: "💳 {0} · {1}", advNewCard: "➕ Другая карта",
      advCardPh: "8600 0000 0000 0000", advCardH: "Только Uzcard (8600…), Humo (9860…) или Ipak Yo'li Bank.",
      advCardBad: "Эта карта не принимается", advCardShort: "Введите 16 цифр",
      advSubmit: "✅ Получу аванс", advDecline: "В этом месяце не нужно", advDeclineQ: "В этом месяце аванс не нужен?",
      advPickAmount: "Выберите сумму аванса.", advDone: "Заявка на аванс принята ✅", advDeclined: "Понятно — в этом месяце без аванса.",
      advSummasiz: "Сумма не запрашивается — вы будете добавлены в список с номером карты.",
      tAdvance: "💵 Аванс", hAdvance: "Список, Excel, передача в финансы, настройки",
      kIn: "В списке", kOut: "Не нужно", kWait: "Без ответа", kSum: "Итого",
      hrReleased: "📤 Список передан в финансовый отдел — ответы заблокированы.",
      hrNotSent: "В этом месяце запрос ещё не отправлен (автоматически {0}-го числа).",
      hrXlsx: "📨 Excel в чат", hrRelease: "📤 Передать в финансы", hrReleaseQ: "Передать список ({0} чел.) в финансовый отдел? После этого ответы блокируются.",
      hrRestart: "🔄 Начать заново", hrRestartQ: "ВСЕ ответы за этот месяц будут удалены, запрос уйдёт всем сотрудникам заново. Продолжить?",
      hrRestartOk: "Удалено: {0} · запрос отправляется {1} сотрудникам", hrReleaseOk: "Передано в финансы: {0} чел.",
      hrList: "Получают аванс ({0})", hrEmpty: "Пока никто не запросил аванс",
      setTitle: "Настройки", setOn: "Запрос аванса", setOnH: "Ежемесячно рассылается сотрудникам",
      setSum: "Запрашивать сумму", setSumH: "Если выключено — сотрудник присылает только номер карты",
      setPrompt: "День запроса (1–28)", setPay: "День выплаты (1–28)", setAmounts: "Суммы аванса",
      setAmountsH: "Через запятую: 1 320 000, 2 640 000", setAmountsPh: "1 320 000, 2 640 000, 3 520 000",
      tVac: "💼 Вакансии", hVac: "Создание, правка, закрытие и повторное открытие",
      vActive: "Активные", vClosed: "Закрытые", vNew: "➕ Новая вакансия", vNewT: "Новая вакансия",
      vEmpty: "Список пуст", vEmptyH: "Создайте объявление кнопкой «Новая вакансия».",
      vApps: "📥 Анкет: {0}", vAppsNew: "новых {0}", vOpen: "открыта", vShut: "закрыта", vFromMgr: "запрос руководителя",
      vEdit: "✏️ Изменить", vClose: "❌ Закрыть", vCloseQ: "Закрыть «{0}»? Кандидаты её не увидят.", vReopen: "♻️ Открыть снова",
      vDel: "🗑 Удалить", vDelQ: "Удалить «{0}» навсегда? Отменить нельзя.", vDeleted: "Удалено",
      vClosedOk: "Закрыта", vOpenedOk: "Снова открыта ✅", vCreated: "Вакансия опубликована ✅", vCreatedOff: "Вакансия сохранена (закрыта)",
      vPublish: "Опубликовать сразу", vPublishH: "Если выключено — сохранится закрытой",
      vBranch: "Филиал", vNoBranch: "— Без филиала (общая) —", vAnyBranch: "Без филиала", vOwn: "Или напишите свой вариант…",
      f_title: "Должность", f_job_type: "Тип занятости", f_shift: "Смена", f_salary: "Зарплата", f_work_time: "Время работы",
      f_staff_count: "Сколько человек", f_experience: "Опыт", f_requirements: "Требования",
      f_responsibilities: "Обязанности", f_conditions: "Условия работы",
      ph_salary: "Например: 5 000 000 сум", ph_staff_count: "Например: 2", ph_experience: "Например: от 1 года",
      vTitleReq: "Укажите должность.",
      bdTitle: "Дни рождения", bdHint: "Поздравьте сотрудников — сообщение придёт от бота",
      bdToday: "🎉 Сегодня", bdRecent: "Недавно", bdWeek: "На этой неделе", bdLater: "Позже",
      bdAge: "{0} лет", bdIn: "через {0} дн.", bdAgo: "{0} дн. назад", bdTomorrow: "завтра",
      bdGreet: "🎉 Поздравить", bdGreetSend: "🎉 Отправить", bdGreeted: "✅ Вы поздравили", bdOthers: "Поздравили: {0}",
      bdNoTg: "не подключён к боту", bdEmpty: "В ближайшие дни дней рождения нет", bdEmptyH: "Дата берётся из профиля сотрудника.",
      bdSent: "Поздравление отправлено 🎉", bd30: "30 дней", bd90: "90 дней",
      sPh: "Сотрудник, кандидат, телефон, вакансия…", sEmp: "Сотрудники", sApps: "Анкеты", sVac: "Вакансии",
      sNone: "Ничего не найдено", sMin: "Введите минимум 2 символа",
    },
  };
  const X = (key, ...args) => {
    const L = (G() && G().lang()) || "uz";
    let s = (XT[L] && XT[L][key]) || XT.uz[key];
    if (s === undefined) return key;
    args.forEach((a, i) => { s = s.replace(`{${i}}`, a); });
    return s;
  };
  const h = (...a) => G().h(...a);
  const api = (...a) => G().api(...a);
  const fmtNum = (n) => String(Math.round(Number(n) || 0)).replace(/\B(?=(\d{3})+(?!\d))/g, " ");
  const money = (n) => `${fmtNum(n)} ${X("som")}`;
  const digits = (s) => String(s || "").replace(/\D/g, "");
  const join = (...parts) => parts.filter((x) => x !== null && x !== undefined && x !== "").join(" · ");
  const field = (props) => h("input", Object.assign({ class: "field" }, props));

  /** Karta turi (server bilan bir xil qoida — faqat ko'rsatish uchun). */
  function cardType(d) {
    if (d.length !== 16) return "";
    if (d.startsWith("8600") || d.startsWith("5614")) return "Uzcard";
    if (d.startsWith("9860")) return "Humo";
    return "";
  }
  /** Karta raqami maydoni: 4 tadan guruhlaydi, turini ko'rsatadi. get() → raqamlar. */
  function cardInput() {
    const input = field({ type: "text", inputmode: "numeric", autocomplete: "cc-number", maxlength: 19,
                          placeholder: X("advCardPh") });
    const tag = h("div", { class: "card-tag", "aria-live": "polite" });
    const paint = () => {
      const d = digits(input.value).slice(0, 16);
      const pretty = d.replace(/(\d{4})(?=\d)/g, "$1 ");
      if (input.value !== pretty) input.value = pretty;
      const type = cardType(d);
      tag.className = "card-tag" + (type ? " ok" : d.length === 16 ? " bad" : "");
      tag.textContent = type ? `✓ ${type}` : d.length === 16 ? X("advCardBad") : "";
    };
    input.addEventListener("input", paint);
    return { el: h("div", { class: "card-in" }, input, tag), get: () => digits(input.value), focus: () => input.focus() };
  }
  /** Tayyor variant chiplari + o'zi yozadigan maydon. get() → tanlangan yoki yozilgan qiymat. */
  function pickOrType(options, value, max) {
    let picked = options.includes(value) ? value : null;
    const own = field({ type: "text", maxlength: max || 120, placeholder: X("vOwn"), value: picked ? "" : (value || "") });
    const ch = options.length ? G().chips(options.map((o) => [o, o]), picked, (v) => { picked = v; own.value = ""; }) : null;
    own.addEventListener("input", () => {
      if (own.value && ch) {
        picked = null;
        ch.querySelectorAll(".chip-opt.selected").forEach((b) => { b.classList.remove("selected"); b.setAttribute("aria-checked", "false"); });
      }
    });
    return { el: h("div", { class: "pick-col" }, ch, own), get: () => (own.value.trim() || picked || "") };
  }

  // =====================================================================
  //                      💵 AVANS — XODIM (#/employee/advance)
  // =====================================================================
  async function employeeAdvance(box) {
    const g = G();
    const s = await api("GET", "/employee/advance");
    const again = () => employeeAdvance(box).catch((e) => g.toast(e.message, true));
    g.hideMain();
    const head = h("div", { class: "adv-head" },
      h("span", { class: "adv-ic", "aria-hidden": "true" }, "💵"),
      h("div", { class: "adv-tx" }, h("div", { class: "adv-t" }, `${X("advTitle")} · ${s.period}`),
        h("div", { class: "meta" }, X("advSub", s.pay_date))));
    if (s.state === "not_started" || s.state === "disabled") {
      return box.replaceChildren(head, s.state === "disabled"
        ? g.emptyState("🔒", X("advDisabled"), X("advDisabledH"))
        : g.emptyState("📅", X("advNotStarted"), X("advNotStartedH", s.prompt_day)));
    }
    const mine = s.mine;
    const status = mine ? h("div", { class: "adv-status " + (mine.status === "confirmed" ? "in" : "out") },
      h("span", { class: "adv-st-ic", "aria-hidden": "true" }, mine.status === "confirmed" ? "✅" : "❌"),
      h("div", null,
        h("div", { class: "adv-st-t" }, mine.status === "confirmed" ? X("advIn") : X("advOut")),
        mine.status === "confirmed" ? h("div", { class: "meta" },
          join(mine.amount ? money(mine.amount) : null, mine.card ? `💳 ${mine.card}${mine.card_type ? " · " + mine.card_type : ""}` : null)) : null))
      : null;
    if (s.state === "locked") {
      return box.replaceChildren(head, status || h("div", { class: "adv-status" }, h("div", { class: "adv-st-t" }, X("advNone"))),
        h("div", { class: "notice" }, X("advLocked")));
    }
    const form = h("div", { class: "adv-form" });
    box.replaceChildren(...[head, status, form].filter(Boolean));
    if (mine) {
      form.append(h("div", { class: "stack" }, h("button", { class: "btn secondary", type: "button",
        onclick: () => { form.replaceChildren(); buildAdvanceForm(form, s, again); } }, X("advChange"))));
    } else {
      buildAdvanceForm(form, s, again);
    }
  }

  function buildAdvanceForm(form, s, again) {
    const g = G();
    let amount = null;
    let custom = false;
    const parts = [];
    if (!s.summasiz) {
      const own = field({ type: "text", inputmode: "numeric", maxlength: 14, placeholder: X("advOtherPh") });
      own.hidden = true;
      own.addEventListener("input", () => {
        const d = digits(own.value);
        own.value = d ? fmtNum(d) : "";
        amount = d ? Number(d) : null;
      });
      const opts = s.amounts.map((a) => [String(a), fmtNum(a)]);
      if (s.allow_custom) opts.push(["other", X("advOther")]);
      const ch = g.chips(opts, null, (v) => {
        custom = v === "other";
        own.hidden = !custom;
        amount = custom ? (Number(digits(own.value)) || null) : Number(v);
        if (custom) setTimeout(() => own.focus(), 30);
      });
      parts.push(g.group(X("advAmount"), ch, own,
        s.allow_custom ? h("div", { class: "hint" }, X("advOtherH", money(s.salary))) : null));
    } else {
      parts.push(g.hintBox(X("advSummasiz"), "💡"));
    }
    const ci = cardInput();
    let useSaved = !!s.saved_card;
    if (s.saved_card) {
      ci.el.hidden = true;
      const ch = g.chips([["saved", X("advSaved", s.saved_card, s.saved_card_type || "")], ["new", X("advNewCard")]], "saved", (v) => {
        useSaved = v === "saved";
        ci.el.hidden = useSaved;
        if (!useSaved) setTimeout(ci.focus, 30);
      });
      parts.push(g.group(X("advCard"), ch, ci.el, h("div", { class: "hint" }, X("advCardH"))));
    } else {
      parts.push(g.group(X("advCard"), ci.el, h("div", { class: "hint" }, X("advCardH"))));
    }
    const decline = h("button", { class: "btn plain-danger", type: "button", onclick: async (ev) => {
      const el = ev.currentTarget;
      if (!(await g.ask(X("advDeclineQ")))) return;
      el.disabled = true;
      try { await api("POST", "/employee/advance/decline"); g.toast(X("advDeclined")); await again(); }
      catch (e) { g.toast(e.message, true); el.disabled = false; }
    } }, X("advDecline"));
    form.append(...parts, h("div", { class: "stack" }, decline));
    g.setMain(X("advSubmit"), async () => {
      if (!s.summasiz && !amount) return g.toast(X("advPickAmount"), true);
      const card = useSaved ? "saved" : ci.get();
      if (!useSaved && !cardType(card)) return g.toast(card.length === 16 ? X("advCardBad") : X("advCardShort"), true);
      try {
        await api("POST", "/employee/advance", { amount: s.summasiz ? null : amount, custom, card });
        g.toast(X("advDone"));
        await again();
      } catch (e) { g.toast(e.message, true); }
    });
  }

  // =====================================================================
  //                           💵 AVANS — HR (#/hr/advance)
  // =====================================================================
  async function hrAdvance(box) {
    const g = G();
    const u = U();
    const d = await api("GET", "/hr/advance");
    const again = () => u.view(box, () => hrAdvance(box));
    const c = d.counts;
    const items = d.items || [];
    u.fill(box,
      u.kpis([[X("kIn"), c.confirmed], [X("kOut"), c.declined], [X("kWait"), c.no_answer, null, c.no_answer ? "warn" : null]], "three"),
      d.total ? h("div", { class: "adv-total" }, h("span", null, X("kSum")), h("b", null, money(d.total))) : null,
      d.released ? u.notice(X("hrReleased"), true) : !d.prompt_sent ? u.notice(X("hrNotSent", d.settings.prompt_day)) : null,
      h("div", { class: "card-actions wrap" },
        items.length ? u.act(X("hrXlsx"), "secondary", () => api("POST", "/hr/advance/xlsx"), { ok: X("sent") }) : null,
        items.length && !d.released ? u.act(X("hrRelease"), "", () => api("POST", "/hr/advance/release"),
          { confirm: X("hrReleaseQ", items.length), ok: (r) => X("hrReleaseOk", r.count), after: again, refresh: again }) : null,
        u.act(X("hrRestart"), "danger", () => api("POST", "/hr/advance/restart"),
          { confirm: X("hrRestartQ"), ok: (r) => X("hrRestartOk", r.deleted, r.recipients), after: again })),
      h("h2", null, X("hrList", items.length)),
      items.length ? h("div", { class: "list" }, ...items.map((i) => h("div", { class: "row plain" },
        h("span", { class: "ico", "aria-hidden": "true" }, "👤"),
        h("span", { class: "body" }, h("div", { class: "title" }, i.full_name || "—"),
          h("div", { class: "meta" }, join(i.branch, i.position, i.card ? `💳 ${i.card}` : null))),
        i.amount ? h("span", { class: "num" }, fmtNum(i.amount)) : null)))
        : g.emptyState("💵", X("hrEmpty")),
      advanceSettings(d.settings, again));
  }

  function advanceSettings(st, again) {
    const g = G();
    const on = g.toggleSwitch(X("setOn"), X("setOnH"), st.enabled);
    const sum = g.toggleSwitch(X("setSum"), X("setSumH"), !st.summasiz);
    const day = (v) => field({ type: "number", min: 1, max: 28, inputmode: "numeric", value: String(v) });
    const prompt = day(st.prompt_day);
    const pay = day(st.pay_day);
    const amounts = field({ type: "text", inputmode: "numeric", placeholder: X("setAmountsPh"),
                            value: (st.amounts || []).map(fmtNum).join(", ") });
    const amountsGrp = g.group(X("setAmounts"), amounts, h("div", { class: "hint" }, X("setAmountsH")));
    amountsGrp.hidden = st.summasiz;
    sum.input.addEventListener("change", () => { amountsGrp.hidden = !sum.input.checked; });
    return U().sec("⚙️", X("setTitle"), null,
      h("div", { class: "list" }, on.el, sum.el),
      h("div", { class: "two-col" }, g.group(X("setPrompt"), prompt), g.group(X("setPay"), pay)),
      amountsGrp,
      h("div", { class: "card-actions" }, U().act(X("save"), "", () => {
        const body = { enabled: on.input.checked, summasiz: !sum.input.checked,
                       prompt_day: Number(prompt.value), pay_day: Number(pay.value) };
        if (sum.input.checked) {
          body.amounts = amounts.value.split(/[,;\n]+/).map((x) => Number(digits(x))).filter((x) => x > 0);
        }
        return api("PUT", "/hr/advance/settings", body);
      }, { ok: X("saved"), after: again })));
  }

  // =====================================================================
  //                     💼 VAKANSIYALAR (#/hr/vacancies[/id|new])
  // =====================================================================
  const VAC = { status: "active", opts: null };
  async function vacOptions() {
    return VAC.opts || (VAC.opts = await api("GET", "/hr/vacancies/options"));
  }

  async function hrVacancies(box) {
    const g = G();
    const u = U();
    const d = await api("GET", `/hr/vacancies${u.qs({ status: VAC.status })}`);
    const refresh = () => u.view(box, () => hrVacancies(box));
    u.fill(box,
      h("div", { class: "stack top" }, h("button", { class: "btn", type: "button", onclick: () => g.go("#/hr/vacancies/new") }, X("vNew"))),
      u.subTabs([["active", X("vActive"), d.totals.active], ["closed", X("vClosed"), d.totals.closed]], VAC.status,
        (k) => { VAC.status = k; refresh(); }));
    if (!d.items.length) return u.add(box, g.emptyState("💼", X("vEmpty"), X("vEmptyH")));
    u.add(box, h("div", { class: "list" }, ...d.items.map((v) => h("button", { class: "row", type: "button",
      onclick: () => g.go(`#/hr/vacancies/${v.id}`) },
      h("span", { class: "ico", "aria-hidden": "true" }, "💼"),
      h("span", { class: "body" }, h("div", { class: "title" }, v.title || "—"),
        h("div", { class: "meta" }, join(v.branch || X("vAnyBranch"), v.salary, v.from_manager ? X("vFromMgr") : null)),
        v.apps ? h("div", { class: "meta" }, join(X("vApps", v.apps), v.apps_new ? X("vAppsNew", v.apps_new) : null)) : null),
      v.apps_new ? h("span", { class: "count" }, String(v.apps_new)) : null,
      g.chev()))));
  }

  async function hrVacancyPage(id) {
    const u = U();
    if (id === "new") {
      const box = u.page("#/hr/vacancies", "➕ " + X("vNewT"), X("tVac"));
      return u.view(box, () => vacancyForm(box, null));
    }
    const box = u.page("#/hr/vacancies", "💼 " + X("tVac"), null);
    await u.view(box, () => vacancyDetail(box, Number(id)));
  }

  async function vacancyDetail(box, vid) {
    const g = G();
    const u = U();
    const v = await api("GET", `/hr/vacancies/${vid}`);
    const again = () => u.view(box, () => vacancyDetail(box, vid));
    g.hideMain();
    const rows = ["job_type", "shift", "salary", "work_time", "staff_count", "experience"].map((k) => [X("f_" + k), v[k]]);
    u.fill(box,
      h("div", { class: "req" },
        h("div", { class: "req-head" },
          h("div", null, h("div", { class: "title" }, v.title || "—"),
            h("div", { class: "meta" }, join(v.branch || X("vAnyBranch"), `#${v.id}`, v.from_manager ? X("vFromMgr") : null))),
          u.badge(v.is_active ? X("vOpen") : X("vShut"), v.is_active ? "" : "off")),
        u.kv(rows),
        ...["requirements", "responsibilities", "conditions"].filter((k) => v[k]).map((k) =>
          h("div", { class: "vac-block" }, h("div", { class: "grp-label" }, X("f_" + k)), h("div", { class: "note-text" }, v[k]))),
        v.apps ? h("div", { class: "meta" }, join(X("vApps", v.apps), v.apps_new ? X("vAppsNew", v.apps_new) : null)) : null),
      h("div", { class: "card-actions wrap" },
        h("button", { class: "btn secondary", type: "button", onclick: () => u.view(box, () => vacancyForm(box, v)) }, X("vEdit")),
        v.is_active
          ? u.act(X("vClose"), "danger", () => api("POST", `/hr/vacancies/${vid}/active`, { active: false }),
            { confirm: X("vCloseQ", v.title), ok: X("vClosedOk"), after: again, refresh: again })
          : u.act(X("vReopen"), "", () => api("POST", `/hr/vacancies/${vid}/active`, { active: true }),
            { ok: X("vOpenedOk"), after: again, refresh: again }),
        !v.apps ? u.act(X("vDel"), "plain-danger", () => api("DELETE", `/hr/vacancies/${vid}`),
          { confirm: X("vDelQ", v.title), ok: X("vDeleted"), after: () => g.go("#/hr/vacancies") }) : null));
  }

  async function vacancyForm(box, v) {
    const g = G();
    const u = U();
    const o = await vacOptions();
    const val = (k) => (v ? v[k] || "" : "");
    const title = pickOrType(o.positions.slice(0, 12), val("title"), 120);
    const branch = g.select([["", X("vNoBranch")], ...o.branches.map((b) => [String(b.id), b.name])],
      v && v.branch_id ? String(v.branch_id) : "");
    const jobType = pickOrType(o.job_types, val("job_type"));
    const shift = pickOrType(o.shifts, val("shift"));
    const workTime = pickOrType(o.work_times, val("work_time"));
    const input = (k, max) => field({ type: "text", maxlength: max, placeholder: X("ph_" + k), value: val(k) });
    const salary = input("salary", 120);
    const staff = input("staff_count", 20);
    const exp = input("experience", 300);
    const area = (k) => { const ta = h("textarea", { class: "field", maxlength: 1500 }); ta.value = val(k); return ta; };
    const req = area("requirements");
    const resp = area("responsibilities");
    const cond = area("conditions");
    const publish = v ? null : g.toggleSwitch(X("vPublish"), X("vPublishH"), true);
    u.fill(box,
      g.group(X("f_title"), title.el), g.group(X("vBranch"), branch),
      g.group(X("f_job_type"), jobType.el), g.group(X("f_shift"), shift.el), g.group(X("f_work_time"), workTime.el),
      g.group(X("f_salary"), salary),
      h("div", { class: "two-col" }, g.group(X("f_staff_count"), staff), g.group(X("f_experience"), exp)),
      g.group(X("f_requirements"), req), g.group(X("f_responsibilities"), resp), g.group(X("f_conditions"), cond),
      publish ? h("div", { class: "list" }, publish.el) : null);
    g.setMain(X("save"), async () => {
      const body = {
        title: title.get(), branch_id: branch.value ? Number(branch.value) : null,
        job_type: jobType.get(), shift: shift.get(), work_time: workTime.get(), salary: salary.value.trim(),
        staff_count: staff.value.trim(), experience: exp.value.trim(),
        requirements: req.value.trim(), responsibilities: resp.value.trim(), conditions: cond.value.trim(),
      };
      if (!body.title) return g.toast(X("vTitleReq"), true);
      try {
        if (v) {
          await api("PUT", `/hr/vacancies/${v.id}`, body);
          g.toast(X("saved"));
          await u.view(box, () => vacancyDetail(box, v.id));
        } else {
          body.active = publish.input.checked;
          const res = await api("POST", "/hr/vacancies", body);
          g.toast(body.active ? X("vCreated") : X("vCreatedOff"));
          g.hideMain();
          g.go(`#/hr/vacancies/${res.id}`);
        }
      } catch (e) { g.toast(e.message, true); }
    });
  }

  // =====================================================================
  //                           🎂 TUG'ILGAN KUNLAR (#/birthdays)
  // =====================================================================
  P.meta.birthdays = { icon: "🎂", title: { uz: "Tug'ilgan kunlar", ru: "Дни рождения" },
                       hint: { uz: "Bugun va yaqin kunlarda · tabriklash", ru: "Сегодня и скоро · поздравить" } };
  const BD = { days: 30 };
  P.routes.birthdays = async () => {
    const g = G();
    const box = h("div");
    g.mount(g.pageHead("#/", "🎂", X("bdTitle"), X("bdHint")), box);
    await U().view(box, () => birthdays(box));
  };

  const initials = (name) => (name || "?").split(/\s+/).filter(Boolean).slice(0, 2)
    .map((w) => Array.from(w)[0]).join("").toUpperCase();

  async function birthdays(box) {
    const g = G();
    const u = U();
    const d = await api("GET", `/birthdays?days=${BD.days}`);
    const refresh = () => u.view(box, () => birthdays(box));
    u.fill(box, h("div", { class: "order-row" }, g.chips([[30, X("bd30")], [90, X("bd90")]], BD.days,
      (k) => { BD.days = Number(k); refresh(); })));
    const groups = [["bdToday", d.today, true], ["bdRecent", d.recent, true], ["bdWeek", d.week], ["bdLater", d.later]];
    if (!groups.some(([, list]) => list.length)) return u.add(box, g.emptyState("🎂", X("bdEmpty"), X("bdEmptyH")));
    for (const [key, list, hero] of groups) {
      if (!list.length) continue;
      u.add(box, h("h2", null, X(key)), h("div", { class: hero ? "bd-list" : "list" },
        ...list.map((p) => bdRow(p, d.default_text, hero))));
    }
  }

  function bdWhen(p) {
    if (p.days_left === 0) return X("bdAge", p.age);
    if (p.days_left < 0) return X("bdAgo", -p.days_left);
    if (p.days_left === 1) return X("bdTomorrow");
    return X("bdIn", p.days_left);
  }

  function bdRow(p, defText, hero) {
    const holder = h("div");
    const state = p.greeted_by_me ? h("div", { class: "meta my-state" }, X("bdGreeted"))
      : p.greetings ? h("div", { class: "meta" }, X("bdOthers", p.greetings)) : null;
    const greetBtn = p.can_greet && !p.greeted_by_me ? h("button", { class: "btn" + (p.days_left === 0 ? "" : " secondary"), type: "button",
      onclick: (ev) => { ev.currentTarget.parentElement.hidden = true; openGreet(holder, p, defText); } }, X("bdGreet")) : null;
    return h("div", { class: hero ? "bd-card" : "row plain bd-row" },
      h("div", { class: "bd-main" },
        h("span", { class: "bd-av", "aria-hidden": "true" }, initials(p.full_name)),
        h("span", { class: "body" }, h("div", { class: "title" }, p.full_name || "—"),
          h("div", { class: "meta" }, join(p.position, p.branch, p.has_tg ? null : X("bdNoTg"))), state),
        h("span", { class: "bd-when" }, h("b", null, p.date), h("span", null, bdWhen(p)))),
      greetBtn ? h("div", { class: "card-actions" }, greetBtn) : null,
      holder);
  }

  function openGreet(holder, p, defText) {
    const ta = h("textarea", { class: "field", maxlength: 1000, rows: 4 });
    ta.value = defText;
    holder.replaceChildren(h("div", { class: "bd-greet" }, ta,
      U().act(X("bdGreetSend"), "", () => api("POST", `/birthdays/${p.user_id}/greet`, { text: ta.value }),
        { ok: X("bdSent"), after: () => holder.replaceChildren(h("div", { class: "meta my-state" }, X("bdGreeted"))) })));
    setTimeout(() => ta.focus(), 30);
  }

  // =====================================================================
  //                       🔍 UMUMIY QIDIRUV (bosh sahifa)
  // =====================================================================
  function homeSearch() {
    const g = G();
    const input = h("input", { class: "field", type: "search", maxlength: 100, placeholder: X("sPh"),
                               enterkeyhint: "search", "aria-label": X("sPh"), autocomplete: "off" });
    const out = h("div", { class: "search-out" });
    out.hidden = true;
    let timer = null;
    let seq = 0;
    const section = (title, rows) => (rows.length ? [h("div", { class: "grp-label" }, title),
      h("div", { class: "list" }, ...rows)] : []);
    const row = (icon, title, meta, href, badge) => h("button", { class: "row", type: "button", onclick: () => g.go(href) },
      h("span", { class: "ico", "aria-hidden": "true" }, icon),
      h("span", { class: "body" }, h("div", { class: "title" }, title || "—"), meta ? h("div", { class: "meta" }, meta) : null),
      badge || null, g.chev());
    const show = (...nodes) => { out.hidden = false; out.replaceChildren(...nodes); };
    const run = async () => {
      const text = input.value.trim();
      const my = ++seq;
      if (!text) { out.hidden = true; out.replaceChildren(); return; }
      if (text.length < 2) return show(h("div", { class: "hint" }, X("sMin")));
      try {
        const r = await api("GET", `/search?q=${encodeURIComponent(text)}`);
        if (my !== seq) return;           // eskirgan javob — yangisi kutilmoqda
        const parts = [
          ...section(X("sEmp"), r.employees.map((e) => row("👤", e.full_name, join(e.position, e.branch, e.phone), e.href))),
          ...section(X("sApps"), r.applications.map((a) => row("📄", a.full_name, join(a.position, a.branch, a.phone), a.href,
            U().badge(a.status_label || a.status, a.status === "rejected" ? "off" : "")))),
          ...section(X("sVac"), r.vacancies.map((v) => row("💼", v.title, join(v.branch, v.is_active ? X("vOpen") : X("vShut")), v.href))),
        ];
        show(...(parts.length ? parts : [h("div", { class: "hint" }, X("sNone"))]));
      } catch (e) {
        if (my === seq) show(h("div", { class: "hint" }, e.message));
      }
    };
    input.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(run, 320); });
    input.addEventListener("keydown", (e) => { if (e.key === "Enter") { clearTimeout(timer); run(); input.blur(); } });
    return h("div", { class: "home-search" }, h("div", { class: "search-field" },
      h("span", { class: "s-ic", "aria-hidden": "true" }, "🔍"), input), out);
  }

  window.GFX = { employeeAdvance, hrAdvance, hrVacancies, hrVacancyPage, homeSearch, X };
})();
