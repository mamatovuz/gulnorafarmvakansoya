/* Gulnora Farm Mini App — 📊 Direktor analitikasi (#/director/analytics).
 *   Asosiy xulosalar (oddiy tilda) · ko'rsatkichlar (shu oy ⇄ o'tgan oy) · kadrlar oqimi va
 *   arizalar grafigi · yollash voronkasi · filiallar holati · jarimalar · sinov · so'rovlar · AI.
 * Ma'lumot: GET /director/analytics?months=3|6|12 — server qoidalar bilan sanaydi (AI'siz,
 * token sarflanmaydi). Grafiklar oddiy HTML/CSS: har ustunda izoh (bosilganda), jadval
 * ko'rinishi, ikki seriyada afsona. DOM faqat textContent bilan quriladi.
 * panels.js dan keyin yuklanadi (P.ui yordamchilari). */
(() => {
  "use strict";
  const G = () => window.GF;
  const U = () => window.GFPanels.ui;
  const h = (...a) => G().h(...a);

  const NT = {
    uz: {
      tAn: "📈 Analitika", hAn: "Asosiy raqamlar, tendensiyalar va xulosalar",
      sub: "{0} · o'tgan oy bilan solishtirilgan", scope: "Filial: {0}",
      m3: "3 oy", m6: "6 oy", m12: "12 oy",
      months: ["Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun", "Iyul", "Avgust", "Sentabr", "Oktabr", "Noyabr", "Dekabr"],
      mShort: ["Yan", "Fev", "Mar", "Apr", "May", "Iyn", "Iyl", "Avg", "Sen", "Okt", "Noy", "Dek"],
      insT: "Asosiy xulosalar", insH: "Raqamlar asosida avtomatik — AI ishlatilmaydi",
      ins_net: "Bu oy {0} kishi ishga olindi, {1} kishi ketdi — xodimlar soni {2}.",
      netUp: "{0} taga ko'paydi", netDown: "{0} taga kamaydi", netSame: "o'zgarmadi",
      ins_turnover: "Kadrlar qo'nimsizligi {0}% (ketganlar ÷ xodimlar). 5% dan past — yaxshi, 10% dan yuqori — xavotirli.",
      ins_apps_up: "Arizalar o'tgan oyga nisbatan {2}% ko'p: {0} → {1}.",
      ins_apps_down: "Arizalar o'tgan oyga nisbatan {2}% kam: {0} → {1}. Vakansiya e'lonlarini kuchaytirish mumkin.",
      ins_branch_bad: "«{0}» filialiga e'tibor bering: 3 oyda {1} kishi ketdi, {2} ta jarima. Muammoli filiallar: {3}.",
      ins_fines_up: "Jarimalar summasi o'tgan oydan {1}% oshdi ({0}).",
      ins_fines_down: "Jarimalar summasi o'tgan oydan {1}% kamaydi ({0}). Intizom yaxshilanmoqda.",
      ins_stale: "{0} ta ariza {1} kundan ortiq ko'rilmay turibdi — nomzodlar boshqa joyga ketib qolishi mumkin.",
      ins_probation: "{0} nafar xodimning sinov muddati tugagan — HR qarori kutilmoqda.",
      ins_old_vacancy: "«{0}» ({1}) vakansiyasi {2} kundan beri ochiq, {3} ta ariza tushgan.",
      ins_decision: "Arizaga qaror o'rtacha {0} kunda chiqarilmoqda (3 kungacha — a'lo, 7 kundan ko'p — sekin).",
      ins_ai: "Bu oy AI {0} nomzodni baholadi: o'rtacha ball {1}, kuchlilari {2} ta.",
      ins_all_good: "Jiddiy muammo ko'rinmayapti — hammasi me'yorida.",
      kEmp: "Xodimlar", kEmpH: "bu oy {0}", kHired: "Ishga olindi", kLeft: "Ishdan ketdi",
      kTurn: "Qo'nimsizlik", kTurnH: "ketganlar ÷ xodimlar", kApps: "Arizalar", kFines: "Jarimalar",
      kFinesN: "{0} ta", kVac: "Ochiq vakansiyalar", kVacH: "eng eskisi {0} kun", kDec: "Qaror tezligi",
      kDecH: "arizadan qarorgacha", days: "{0} kun", vsPrev: "o'tgan oy: {0}",
      flowT: "Kadrlar oqimi", flowH: "Har oy nechta odam olindi va ketdi",
      sHired: "Olindi", sLeft: "Ketdi", appsT: "Arizalar", appsH: "Har oy tushgan arizalar soni",
      sApps: "Arizalar", sAcc: "qabul", finesT: "Jarimalar dinamikasi", finesH: "Har oy jarimalar summasi (bekor qilinganlarsiz)",
      sFines: "Summa", table: "📋 Jadval ko'rinishi", month: "Oy",
      funT: "Yollash voronkasi", funH: "{0} davomida: arizadan ishga qabulgacha",
      fApps: "Ariza tushdi", fRev: "Ko'rib chiqildi", fIv: "Suhbatga chaqirildi", fCame: "Suhbatga keldi", fAcc: "Ishga qabul qilindi",
      fConv: "Har 100 arizadan {0} tasi ishga qabul qilinadi", fRest: "Rad etildi: {0} · Ko'rilmagan: {1}",
      fIvLine: "🗓 Suhbatga chaqirildi: {0} · keldi: {1}", fIvRate: " ({0}% keldi)",
      brT: "Filiallar holati", brH: "Oxirgi 3 oy: ketganlar, jarimalar, ochiq vakansiyalar",
      brOk: "Yaxshi", brWarn: "E'tibor", brBad: "Muammo", r_left: "ko'p xodim ketdi", r_fines: "jarimalar ko'p", r_vacancies: "bo'sh o'rinlar ko'p",
      brEmp: "xodim", brHired: "olindi", brLeft: "ketdi", brFines: "jarima", brVac: "vakansiya", noBranch: "Filialsiz",
      fnT: "Jarimalar (shu oy)", fnPend: "Kutilmoqda", fnExec: "Ijro etildi", fnCanc: "Bekor qilindi",
      src_finance: "Moliya", src_hr: "HR", src_director: "Direktor", src_manager: "Filial rahbari",
      prT: "Sinov va o'rganuvchilar", prAwait: "Ishga chiqishi kutilmoqda", prActive: "Sinovda", prFin: "Muddati tugadi (qaror kerak)",
      prPass: "Sinovdan o'tganlar ulushi", prTrial: "Sinov maqomida", prLearner: "O'rganuvchi",
      rqT: "So'rovlar (shu oy)", rqDayoff: "Dam olish so'rovlari", rqAdv: "Avans so'rovlari", rqRaise: "Oylik oshirish so'rovlari",
      rqTrans: "Filial almashtirish", rqMgr: "Filial rahbarlari so'rovlari",
      aiT: "AI yollash yordamchisi (shu oy)", aiEval: "Baholandi", aiAvg: "O'rtacha ball", aiStrong: "Kuchli nomzod",
      posT: "Eng ko'p ariza tushgan lavozimlar", posAcc: "{0} qabul", vacT: "Uzoq ochiq turgan vakansiyalar",
      vacRow: "{0} kun · {1} ariza", pulseT: "Bu oy qisqacha", pulseMore: "To'liq analitika ›",
    },
    ru: {
      tAn: "📈 Аналитика", hAn: "Ключевые цифры, тенденции и выводы",
      sub: "{0} · в сравнении с прошлым месяцем", scope: "Филиал: {0}",
      m3: "3 мес", m6: "6 мес", m12: "12 мес",
      months: ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь", "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"],
      mShort: ["Янв", "Фев", "Мар", "Апр", "Май", "Июн", "Июл", "Авг", "Сен", "Окт", "Ноя", "Дек"],
      insT: "Главные выводы", insH: "Автоматически по цифрам — без AI",
      ins_net: "В этом месяце принято {0}, ушло {1} — штат {2}.",
      netUp: "вырос на {0}", netDown: "сократился на {0}", netSame: "не изменился",
      ins_turnover: "Текучесть кадров {0}% (ушедшие ÷ штат). Ниже 5% — хорошо, выше 10% — тревожно.",
      ins_apps_up: "Анкет на {2}% больше, чем в прошлом месяце: {0} → {1}.",
      ins_apps_down: "Анкет на {2}% меньше, чем в прошлом месяце: {0} → {1}. Стоит усилить объявления о вакансиях.",
      ins_branch_bad: "Обратите внимание на филиал «{0}»: за 3 месяца ушло {1}, штрафов {2}. Проблемных филиалов: {3}.",
      ins_fines_up: "Сумма штрафов выросла на {1}% к прошлому месяцу ({0}).",
      ins_fines_down: "Сумма штрафов снизилась на {1}% к прошлому месяцу ({0}). Дисциплина улучшается.",
      ins_stale: "{0} анкет не рассмотрены дольше {1} дней — кандидаты могут уйти к другим.",
      ins_probation: "У {0} сотрудников закончился испытательный срок — ждут решения HR.",
      ins_old_vacancy: "Вакансия «{0}» ({1}) открыта {2} дней, анкет: {3}.",
      ins_decision: "Решение по анкете принимается в среднем за {0} дн. (до 3 — отлично, больше 7 — медленно).",
      ins_ai: "В этом месяце AI оценил {0} кандидатов: средний балл {1}, сильных — {2}.",
      ins_all_good: "Серьёзных проблем не видно — всё в норме.",
      kEmp: "Сотрудники", kEmpH: "за месяц {0}", kHired: "Принято", kLeft: "Уволилось",
      kTurn: "Текучесть", kTurnH: "ушедшие ÷ штат", kApps: "Анкеты", kFines: "Штрафы",
      kFinesN: "{0} шт.", kVac: "Открытые вакансии", kVacH: "самой старой {0} дн.", kDec: "Скорость решения",
      kDecH: "от анкеты до решения", days: "{0} дн.", vsPrev: "прошлый месяц: {0}",
      flowT: "Движение кадров", flowH: "Сколько людей принято и ушло по месяцам",
      sHired: "Принято", sLeft: "Ушло", appsT: "Анкеты", appsH: "Количество анкет по месяцам",
      sApps: "Анкеты", sAcc: "приняты", finesT: "Динамика штрафов", finesH: "Сумма штрафов по месяцам (без отменённых)",
      sFines: "Сумма", table: "📋 Таблица", month: "Месяц",
      funT: "Воронка найма", funH: "За {0}: от анкеты до приёма",
      fApps: "Поступила анкета", fRev: "Рассмотрена", fIv: "Приглашён на собеседование", fCame: "Пришёл на собеседование", fAcc: "Принят на работу",
      fConv: "Из каждых 100 анкет принимают {0}", fRest: "Отклонено: {0} · Не рассмотрено: {1}",
      fIvLine: "🗓 Приглашено на собеседование: {0} · пришли: {1}", fIvRate: " ({0}% пришли)",
      brT: "Состояние филиалов", brH: "Последние 3 месяца: уходы, штрафы, открытые вакансии",
      brOk: "Хорошо", brWarn: "Внимание", brBad: "Проблема", r_left: "много уходов", r_fines: "много штрафов", r_vacancies: "много вакансий",
      brEmp: "сотр.", brHired: "принято", brLeft: "ушло", brFines: "штраф.", brVac: "ваканс.", noBranch: "Без филиала",
      fnT: "Штрафы (этот месяц)", fnPend: "Ожидают", fnExec: "Исполнены", fnCanc: "Отменены",
      src_finance: "Финансы", src_hr: "HR", src_director: "Директор", src_manager: "Руководитель филиала",
      prT: "Испытательный срок и стажёры", prAwait: "Ожидается выход", prActive: "На испытании", prFin: "Срок истёк (нужно решение)",
      prPass: "Доля прошедших испытание", prTrial: "На испытании (статус)", prLearner: "Стажёры",
      rqT: "Запросы (этот месяц)", rqDayoff: "Запросы выходных", rqAdv: "Запросы аванса", rqRaise: "Запросы повышения зарплаты",
      rqTrans: "Перевод в другой филиал", rqMgr: "Запросы руководителей филиалов",
      aiT: "AI-помощник найма (этот месяц)", aiEval: "Оценено", aiAvg: "Средний балл", aiStrong: "Сильные",
      posT: "Должности с наибольшим числом анкет", posAcc: "принято {0}", vacT: "Давно открытые вакансии",
      vacRow: "{0} дн. · {1} анкет", pulseT: "Коротко за месяц", pulseMore: "Вся аналитика ›",
    },
  };
  const N = (key, ...args) => {
    const L = (G() && G().lang && G().lang()) || "uz";
    let s = (NT[L] && NT[L][key]) !== undefined ? NT[L][key] : NT.uz[key];
    if (s === undefined) return key;
    if (Array.isArray(s)) return s;
    args.forEach((a, i) => { s = s.split(`{${i}}`).join(String(a)); });
    return s;
  };
  const num = (n) => String(Math.round(Number(n) || 0)).replace(/\B(?=(\d{3})+(?!\d))/g, " ");
  const somShort = (n) => {
    n = Number(n) || 0;
    if (n >= 1e6) return `${(n / 1e6).toFixed(1).replace(/\.0$/, "")} mln`;
    if (n >= 1e4) return `${Math.round(n / 1e3)} ming`;
    return num(n);
  };
  const signed = (n) => (n > 0 ? `+${n}` : n < 0 ? `−${-n}` : "0");
  const monthName = (ym) => { const [y, m] = ym.split("-"); return `${N("months")[Number(m) - 1]} ${y}`; };
  const monthShort = (ym) => N("mShort")[Number(ym.split("-")[1]) - 1];
  const STATE = { months: 6 };
  const TONE_IC = { good: "✅", warn: "⚠️", bad: "🔴", info: "💡" };
  const netWord = (n) => (n > 0 ? N("netUp", n) : n < 0 ? N("netDown", -n) : N("netSame"));
  const insText = (i) => N("ins_" + i.k, ...i.p.map((x, n) => {
    if (i.k.startsWith("fines") && n === 0) return `${num(x)} ${U().T("som")}`;
    if (i.k === "net" && n === 2) return netWord(x);
    return x;
  }));

  // ------------------------------------------------------------------ yordamchilar
  /** O'zgarish: ▲/▼ + o'tgan oy qiymati. Yaxshi/yomonligi ko'rsatkich «qutbi»ga bog'liq —
   *  rang + strelka (faqat rang emas). */
  function delta(cur, prev, upIsGood, fmt) {
    if (prev === null || prev === undefined) return null;
    const d = (Number(cur) || 0) - (Number(prev) || 0);
    const txt = N("vsPrev", fmt ? fmt(prev) : prev);
    if (!d) return h("span", { class: "an-d flat" }, "= " + txt);
    const good = (d > 0) === upIsGood;
    return h("span", { class: "an-d " + (good ? "good" : "bad") }, (d > 0 ? "▲ " : "▼ ") + txt);
  }
  function kpi(icon, label, value, extra, hint, tone) {
    return h("div", { class: "an-kpi" + (tone ? " " + tone : "") },
      h("div", { class: "an-kl" }, h("span", { "aria-hidden": "true" }, icon), h("span", null, label)),
      h("div", { class: "an-kv" }, value), extra || null, hint ? h("div", { class: "an-kh" }, hint) : null);
  }
  function section(icon, title, hint, ...body) {
    return U().sec(icon, title, null, hint ? h("div", { class: "an-hint" }, hint) : null, ...body);
  }

  /** Ustunli grafik: bir yoki ikki seriya, oyma-oy. Ko'z tushganda/bosilganda izoh;
   *  joriy oy qiymati ustun ustida; pastda jadval ko'rinishi. */
  function bars(trend, series, fmt, extra) {
    fmt = fmt || num;
    const max = Math.max(1, ...trend.flatMap((t) => series.map((s) => Number(t[s.key]) || 0)));
    const p10 = Math.pow(10, Math.floor(Math.log10(max)));
    const r = max / p10;
    // O'q tepasi «chiroyli» son; o'rta chiziq faqat butun son bo'lsa yoziladi (2.5 → «3» kabi chalg'itmasin)
    const top = (r <= 1 ? 1 : r <= 2 ? 2 : r <= 4 ? 4 : r <= 6 ? 6 : r <= 8 ? 8 : 10) * p10;
    const halfOk = Number.isInteger(top / 2);
    const tip = h("div", { class: "vz-tip", role: "status" });
    tip.hidden = true;
    const cols = h("div", { class: "vz-cols" });
    const plot = h("div", { class: "vz-plot" },
      h("div", { class: "vz-grid", "aria-hidden": "true" },
        h("span", { style: "bottom:100%" }, h("em", null, fmt(top))),
        halfOk ? h("span", { style: "bottom:50%" }, h("em", null, fmt(top / 2))) : null,
        h("span", { class: "base", style: "bottom:0" })),
      cols, tip);
    const last = trend.length - 1;
    const clear = () => cols.querySelectorAll(".vz-col.on").forEach((x) => x.classList.remove("on"));
    trend.forEach((t, i) => {
      const aria = `${monthName(t.month)}: ` + series.map((s) => `${s.label} ${fmt(t[s.key])}`).join(", ");
      const col = h("button", { class: "vz-col" + (i === last ? " cur" : ""), type: "button", "aria-label": aria },
        h("span", { class: "vz-bars" }, ...series.map((s) => {
          const v = Number(t[s.key]) || 0;
          return h("i", { class: "vz-bar " + s.cls + (v ? "" : " zero"), style: `height:${(v / top) * 100}%` },
            i === last && v ? h("b", { class: "vz-val" }, fmt(v)) : null);
        })));
      const show = () => {
        clear();
        col.classList.add("on");
        tip.replaceChildren(h("b", null, monthName(t.month)), ...series.map((s) =>
          h("span", null, h("i", { class: "sw " + s.cls, "aria-hidden": "true" }), `${s.label}: ${fmt(t[s.key])}`)),
          ...(extra ? extra(t) : []).map((x) => h("span", { class: "muted" }, x)));
        tip.hidden = false;
        const pr = plot.getBoundingClientRect();
        const cr = col.getBoundingClientRect();
        const x = cr.left - pr.left + cr.width / 2;
        const half = Math.min(90, pr.width / 2);
        tip.style.left = `${Math.max(half, Math.min(pr.width - half, x))}px`;
      };
      col.addEventListener("pointerenter", show);
      col.addEventListener("focus", show);
      col.addEventListener("click", show);
      cols.append(col);
    });
    plot.addEventListener("pointerleave", () => { tip.hidden = true; clear(); });
    const legend = series.length > 1 ? h("div", { class: "vz-legend" }, ...series.map((s) =>
      h("span", null, h("i", { class: "sw " + s.cls, "aria-hidden": "true" }), s.label))) : null;
    const xaxis = h("div", { class: "vz-x", "aria-hidden": "true" }, ...trend.map((t, i) =>
      h("span", { class: i === last ? "cur" : "" }, monthShort(t.month))));
    const table = h("details", { class: "vz-table" }, h("summary", null, N("table")),
      h("table", null,
        h("thead", null, h("tr", null, h("th", null, N("month")), ...series.map((s) => h("th", null, s.label)))),
        h("tbody", null, ...trend.slice().reverse().map((t) => h("tr", null, h("td", null, monthName(t.month)),
          ...series.map((s) => h("td", null, fmt(t[s.key]))))))));
    return h("div", { class: "vz", role: "figure" }, legend, plot, xaxis, table);
  }

  /** Gorizontal ulush chiziqlari (voronka, lavozimlar). */
  function hbars(rows) {
    return h("div", { class: "an-fun" }, ...rows.map(([label, value, pct]) => h("div", { class: "an-fs" },
      h("div", { class: "an-fr" }, h("span", null, label), h("b", null, value)),
      h("div", { class: "an-fbar" }, h("i", { style: `width:${Math.max(pct > 0 ? 2 : 0, Math.min(100, pct))}%` })))));
  }

  // ------------------------------------------------------------------ sahifa
  async function view(box) {
    const U_ = U();
    const g = G();
    const d = await g.api("GET", `/director/analytics?months=${STATE.months}`);
    const k = d.kpis;

    const head = h("div", { class: "an-head" },
      h("div", { class: "an-sub" }, N("sub", monthName(d.period.month)), d.scope ? h("b", null, " · " + N("scope", d.scope)) : null),
      g.chips([["3", N("m3")], ["6", N("m6")], ["12", N("m12")]], String(STATE.months), (v) => {
        STATE.months = Number(v);
        U_.view(box, () => view(box));
      }));

    // 🧭 Xulosalar — eng muhimi tepada
    const ins = section("🧭", N("insT"), N("insH"),
      h("ul", { class: "an-ins" }, ...d.insights.map((i) => h("li", { class: "an-in " + i.tone },
        h("span", { class: "an-in-ic", "aria-hidden": "true" }, TONE_IC[i.tone] || "•"), h("span", null, insText(i))))));

    // 🔢 Ko'rsatkichlar
    const tv = k.turnover.value;
    const dd = k.decision_days.value;
    const grid = h("div", { class: "an-kpis" },
      kpi("👥", N("kEmp"), num(k.employees.value), null, N("kEmpH", signed(k.employees.net))),
      kpi("✅", N("kHired"), num(k.hired.value), delta(k.hired.value, k.hired.prev, true)),
      kpi("📤", N("kLeft"), num(k.left.value), delta(k.left.value, k.left.prev, false)),
      kpi("🔄", N("kTurn"), `${tv}%`, delta(tv, k.turnover.prev, false, (x) => `${x}%`), N("kTurnH"),
        tv >= 10 ? "bad" : tv >= 5 ? "warn" : "good"),
      kpi("📥", N("kApps"), num(k.apps.value), delta(k.apps.value, k.apps.prev, true)),
      kpi("💸", N("kFines"), somShort(k.fines.value), delta(k.fines.value, k.fines.prev, false, somShort), N("kFinesN", k.fines.count)),
      kpi("📢", N("kVac"), num(k.vacancies.value), null, k.vacancies.oldest_days ? N("kVacH", k.vacancies.oldest_days) : null),
      kpi("⏱", N("kDec"), dd === null ? "—" : N("days", dd), null, N("kDecH"),
        dd === null ? null : dd <= 3 ? "good" : dd > 7 ? "bad" : null));

    // 📈 Grafiklar (bitta o'q — har biri alohida)
    const flow = section("📈", N("flowT"), N("flowH"),
      bars(d.trend, [{ key: "hired", label: N("sHired"), cls: "s1" }, { key: "left", label: N("sLeft"), cls: "s2" }]));
    const appsChart = section("📥", N("appsT"), N("appsH"),
      bars(d.trend, [{ key: "apps", label: N("sApps"), cls: "s1" }], num, (t) => [`✅ ${N("sAcc")}: ${t.accepted}`]));
    const finesChart = d.trend.some((t) => t.fines_sum) ? section("💸", N("finesT"), N("finesH"),
      bars(d.trend, [{ key: "fines_sum", label: N("sFines"), cls: "s1" }], somShort, (t) => [N("kFinesN", t.fines_cnt)])) : null;

    // 🎯 Voronka
    const f = d.funnel;
    const pc = (v) => (f.apps ? Math.round((v / f.apps) * 100) : 0);
    const funnel = section("🎯", N("funT"), N("funH", N("m" + d.period.months)),
      hbars([["fApps", f.apps], ["fRev", f.reviewed], ["fAcc", f.accepted]]
        .map(([key, v]) => [N(key), `${num(v)} · ${pc(v)}%`, pc(v)])),
      f.conversion !== null ? h("div", { class: "an-note" }, "🎯 " + N("fConv", Math.round(f.conversion))) : null,
      h("div", { class: "an-note muted" }, N("fRest", num(f.rejected), num(f.pending))),
      f.interview ? h("div", { class: "an-note muted" }, N("fIvLine", num(f.interview), num(f.came)) +
        N("fIvRate", Math.round((f.came / f.interview) * 100))) : null);

    // 🏢 Filiallar
    const ST = { ok: ["🟢", "brOk"], warn: ["🟡", "brWarn"], bad: ["🔴", "brBad"] };
    const branches = d.branches.length ? section("🏢", N("brT"), N("brH"),
      h("div", { class: "list" }, ...d.branches.map((b) => h("div", { class: "row plain an-brow" },
        h("span", { class: "an-st", "aria-hidden": "true" }, ST[b.status][0]),
        h("span", { class: "body" },
          h("div", { class: "title" }, b.name || N("noBranch"), " ", h("span", { class: "an-tag " + b.status }, N(ST[b.status][1]))),
          h("div", { class: "meta" }, U_.join(`👥 ${b.employees} ${N("brEmp")}`, `✅ ${b.hired} ${N("brHired")}`,
            `📤 ${b.left} ${N("brLeft")}${b.left ? ` (${b.turnover}%)` : ""}`,
            b.fines_cnt ? `💸 ${b.fines_cnt} ${N("brFines")}` : null, b.vacancies ? `📢 ${b.vacancies} ${N("brVac")}` : null)),
          b.reasons.length ? h("div", { class: "meta an-why" }, "⚠️ " + b.reasons.map((r) => N("r_" + r)).join(", ")) : null))))) : null;

    // ⚖️ Jarimalar (shu oy)
    const fn = d.fines;
    const parts = [["pend", "fnPend", fn.pending], ["exec", "fnExec", fn.executed], ["canc", "fnCanc", fn.cancelled]];
    const finesSec = parts.some((p) => p[2]) ? section("📋", N("fnT"), null,
      h("div", { class: "an-big" }, h("b", null, `${num(fn.sum)} ${U_.T("som")}`), delta(fn.sum, fn.prev_sum, false, somShort)),
      h("div", { class: "an-stack", role: "img", "aria-label": parts.map(([, key, v]) => `${N(key)} ${v}`).join(", ") },
        ...parts.filter((p) => p[2]).map(([c, , v]) => h("i", { class: c, style: `flex:${v}` }))),
      h("div", { class: "vz-legend" }, ...parts.map(([c, key, v]) =>
        h("span", null, h("i", { class: "sw " + c, "aria-hidden": "true" }), `${N(key)}: ${v}`))),
      Object.keys(fn.by_source).length ? U_.kv(Object.entries(fn.by_source).map(([s, v]) => {
        const lbl = N("src_" + s);
        return [lbl.startsWith("src_") ? s : lbl, String(v)];
      })) : null) : null;

    // 🧪 Sinov
    const pr = d.probation;
    const prob = section("🧪", N("prT"), null, U_.kv([
      [N("prAwait"), String(pr.awaiting)], [N("prActive"), String(pr.active)], [N("prFin"), String(pr.finished)],
      [N("prTrial"), String(d.people.trial)], [N("prLearner"), String(d.people.learner)],
      [N("prPass"), pr.pass_rate === null ? "—" : `${pr.pass_rate}%`]]));

    // 📨 So'rovlar
    const rq = d.requests;
    const reqs = section("📨", N("rqT"), null, U_.kv([
      [N("rqDayoff"), String(rq.dayoff)],
      [N("rqAdv"), rq.advance ? `${rq.advance} · ${num(rq.advance_sum)} ${U_.T("som")}` : "0"],
      [N("rqRaise"), String(rq.raises)], [N("rqTrans"), String(rq.transfers)], [N("rqMgr"), String(rq.manager)]]));

    // 🤖 AI
    const aiSec = d.ai ? section("🤖", N("aiT"), null, h("div", { class: "an-kpis three" },
      kpi("🧠", N("aiEval"), num(d.ai.evaluated)),
      kpi("🎯", N("aiAvg"), d.ai.avg_score === null ? "—" : String(d.ai.avg_score)),
      kpi("🔥", N("aiStrong"), num(d.ai.strong)))) : null;

    // 💼 Lavozimlar va vakansiyalar
    const pmax = Math.max(1, ...d.positions.map((p) => p.apps));
    const pos = d.positions.length ? section("💼", N("posT"), null,
      hbars(d.positions.map((p) => [p.position, `${num(p.apps)} · ${N("posAcc", p.accepted)}`, (p.apps / pmax) * 100]))) : null;
    const vacs = d.vacancies.length ? section("📢", N("vacT"), null, h("div", { class: "list" }, ...d.vacancies.map((v) =>
      h("div", { class: "row plain" }, h("span", { class: "body" }, h("div", { class: "title" }, v.title),
        h("div", { class: "meta" }, U_.join(v.branch, N("vacRow", v.days, v.apps)))))))) : null;

    U_.fill(box, head, ins, grid, flow, funnel, branches, appsChart, finesChart, finesSec, prob, reqs, aiSec, pos, vacs);
  }

  /** Direktor bosh statistikasi uchun qisqa «puls»: 3 raqam + 2 ta eng muhim xulosa. */
  async function pulse() {
    const g = G();
    try {
      const d = await g.api("GET", "/director/analytics?months=3");
      const k = d.kpis;
      return h("button", { class: "an-pulse", type: "button", onclick: () => g.go("#/director/analytics") },
        h("div", { class: "an-pulse-h" }, h("b", null, "📊 " + N("pulseT")), h("span", null, N("pulseMore"))),
        h("div", { class: "an-pulse-k" },
          h("span", null, h("b", null, num(k.employees.value)), N("kEmp")),
          h("span", null, h("b", null, `+${k.hired.value} / −${k.left.value}`), `${N("sHired")} / ${N("sLeft")}`),
          h("span", null, h("b", null, num(k.apps.value)), N("kApps"))),
        h("ul", { class: "an-ins compact" }, ...d.insights.slice(0, 2).map((i) => h("li", { class: "an-in " + i.tone },
          h("span", { class: "an-in-ic", "aria-hidden": "true" }, TONE_IC[i.tone] || "•"), h("span", null, insText(i))))));
    } catch (_) {
      return null;   // puls ixtiyoriy — statistika sahifasi baribir ochiladi
    }
  }

  window.GFAN = { view, pulse, N };
})();
