/* Gulnora Farm Mini App — rol panellari (3-bosqich: HR, Moliya, Direktor, Admin,
 * IT, Texnik). app.js dan OLDIN yuklanadi va bo'limlarni ro'yxatdan o'tkazadi:
 *   GFPanels.meta[name]   — bosh sahifadagi qator: {icon, title:{uz,ru}, hint:{uz,ru}}
 *   GFPanels.routes[name] — async (parts) => {...}; #/name/... ochilganda chaqiriladi
 * Yordamchilar (api, h, mount, setMain, ...) — window.GF (app.js beradi).
 *
 * Hamma amal server tomonda rol/filial bo'yicha tekshiriladi; bot bilan bir xil
 * servis ishlatiladi. Bir so'rovni ikki kishi (yoki bot + ilova) bir vaqtda hal
 * qilsa — ikkinchisiga «allaqachon ko'rib chiqilgan» (409) qaytadi va ro'yxat
 * yangilanadi. DOM faqat textContent orqali quriladi (innerHTML yo'q).
 */
(() => {
  "use strict";
  const P = (window.GFPanels = window.GFPanels || { meta: {}, routes: {} });
  const G = () => window.GF;

  // ---------------- MATNLAR (uz / ru) ----------------
  const TX = {
    uz: {
      hrTitle: "HR paneli", financeTitle: "Moliya bo'limi", directorTitle: "Direktor paneli",
      adminTitle: "Administrator", itTitle: "IT xodim paneli", techTitle: "Texnik xodim paneli",
      som: "so'm", total: "Jami", refresh: "Yangilash", search: "Qidirish", searchPh: "Ism, telefon, lavozim…",
      empty: "Hozircha hech narsa yo'q.", nothingFound: "Hech kim topilmadi.", error: "Xatolik yuz berdi",
      approve: "Tasdiqlash", reject: "Rad etish", send: "Yuborish", cancel: "Bekor qilish",
      reasonPh: "Sababini yozing (xodimga yuboriladi)", reasonReq: "Sababini yozing.",
      done: "Bajarildi ✅", approved: "Tasdiqlandi ✅", rejected: "Rad etildi", sent: "Yuborildi ✅",
      saved: "Saqlandi ✅", handledRefresh: "Ro'yxat yangilandi.", allBranches: "Barcha filiallar",
      noBranch: "Filialsiz", branch: "Filial", position: "Lavozim", phone: "Telefon", back: "Orqaga",
      botOnly: "Bu amal botda bajariladi (tugmalar botdagi kartochkada).",
      prev: "‹ Oldingi", next: "Keyingi ›", more: "Yana",
      // HR
      tHome: "📊 Umumiy", tRegs: "🧾 Xodim so'rovlari", tReqs: "📨 So'rovlar", tApps: "📥 Arizalar",
      tProb: "🧪 Sinov", tStaff: "👥 Xodimlar", tDismissed: "🧑‍💼 Bo'shaganlar",
      kApps: "Yangi arizalar", kAppsToday: "Bugungi arizalar", kRegs: "Xodim so'rovlari",
      kReqs: "Ochiq so'rovlar", kProb: "Ishga kelishi kutilmoqda", kProbActive: "Sinov / o'rganuvchi",
      kEmployees: "Xodimlar", kMgrReq: "Rahbar so'rovlari",
      regsNew: "Yangi", regsHandled: "Ko'rib chiqilgan", regsMissing: "Ro'yxatda yo'q",
      approveRegQ: "{0} xodim sifatida tasdiqlansinmi? Unga panel ochiladi.",
      hasDocs: "📎 Pasport/diplom bor — botdagi «🪪 Hujjatlar» tugmasi orqali ko'riladi.",
      reqHours: "🕒 Ish vaqti", reqTransfer: "🏢 Filial almashtirish", reqRaise: "💸 Maosh", reqDayoff: "🔄 Dam olish kuni",
      now: "Hozir", wants: "So'raydi", offerPh: "Taklif summasi (masalan 4 500 000)", offer: "Taklif berish",
      approveRaiseQ: "{0} ga so'ralgan {1} maosh tasdiqlansinmi?",
      waitingEmployee: "HR taklif bergan — xodim javobi kutilmoqda",
      approveTransferQ: "{0} — {1} filialiga o'tkazilsinmi?",
      appsNew: "🆕 Yangi", appsInterview: "📅 Suhbat", appsWaiting: "⏳ Kutuv", appsAccepted: "✅ Qabul", appsRejected: "❌ Rad",
      appRejectHint: "Nomzodga qanday javob yuborilsin?", ownReason: "✍️ O'z sababim", rejectQ: "Ariza rad etilsinmi? Nomzodga javob yuboriladi.",
      appBotNote: "Qabul qilish, suhbat va oylik kelishuvi — botda.",
      probSoon: "⚠️ Yaqinda tugaydi", probActive: "🟢 Sinovda", probAwaiting: "⏳ Ishga kelishi kutilmoqda", probEnded: "🏁 Tugagan",
      permanent: "✅ Doimiy qilish", permanentQ: "{0} doimiy xodim qilinsinmi?", nudge: "🔔 Rahbarga eslatish",
      arrived: "✅ Ishga keldi", notArrived: "❌ Kelmadi", arrivedQ: "{0} ishga keldi deb tasdiqlansinmi? Xodimlar ro'yxatiga qo'shiladi.",
      notArrivedQ: "{0} ishga kelmadi deb belgilansinmi?", extendBot: "Muddatni uzaytirish — botda.",
      manage: "🛠 O'zgartirish", role: "Rol", status: "Maqom", changeRole: "Rolni saqlash", changeStatus: "Maqomni saqlash",
      changeBranch: "Filialni saqlash", roleQ: "Rol «{0}» ga o'zgartirilsinmi?", branchQ: "Xodim «{0}» filialiga ko'chirilsinmi?",
      dismissedAt: "Bo'shatilgan", reason: "Sabab", rehireBot: "Ishga qayta olish — botda.",
      // Moliya
      tControl: "⚖️ Nazorat", tDigest: "🗓 10 kunlik", tSalary: "🧮 Yakuniy oylik", tAdvance: "💵 Avans", tReports: "📑 Hisobotlar",
      curMonth: "Shu oy", allTime: "Barcha davr", stPending: "⏳ Kutilmoqda", stExecuted: "✅ Ijro etilgan", stCancelled: "🚫 Bekor",
      execute: "✅ Ijro etildi", executeQ: "{0} — {1} jarima ijro etildi deb belgilansinmi?", cancelFine: "🚫 Bekor qilish",
      cancelPh: "Bekor qilish sababi (kamida 3 harf)", writtenBy: "Yozgan", olderPending: "Oldingi davrlardan kutilayotgan: {0} ta · {1}",
      executeAll: "✅ Hammasini ijro etish", executeAllQ: "{0} ning shu davrdagi kutilayotgan jarimalari ijro etilsinmi?",
      inProgress: "davom etmoqda", salaryBase: "Asosiy oylik", dFines: "Jarimalar", dAdvance: "Olingan avans",
      dMedicines: "Dorilar", dKpi: "KPI kesish", finalSalary: "Qo'lga tegadigan oylik", noSalary: "Oylik belgilanmagan — botdagi «💰 Oylik belgilash» orqali kiriting.",
      sendToEmp: "📨 Hisobotni xodimga yuborish", sendToEmpQ: "Oylik hisoboti {0} ga yuborilsinmi?",
      advNone: "HR bo'limi hali avans ro'yxatini yubormagan.", payDate: "To'lov sanasi", sendXlsx: "📨 Excel'ni chatga yuborish",
      cardHidden: "Karta raqami to'liq — Excel faylda (botga yuboriladi).",
      // Hisobotlar
      period: "Davr", m1: "1 oylik", m2: "2 oylik", m3: "3 oylik", byDates: "🗓 Sana bo'yicha", from: "Dan", to: "Gacha",
      download: "⬇️ Yuklab olish", toChat: "📨 Chatga yuborish", allReports: "📦 Barcha hisobotlar (chatga)",
      dlHint: "Telegram ichida fayl ochilmasa — «Chatga yuborish» ni bosing: fayl bot chatiga keladi.",
      preparing: "Tayyorlanmoqda…", downloaded: "Fayl tayyor ✅",
      // Direktor
      tStats: "📊 Statistika", tBranches: "🏢 Filiallar", tFines: "📋 Jarimalar", tFine: "💸 Jarima qo'llash",
      kAppsTotal: "Arizalar (jami)", kWeek: "Shu hafta", kMonth: "Shu oy (30 kun)", kAccepted: "Qabul qilingan",
      kVacancies: "Faol vakansiyalar", kUniformNo: "Formasi yo'q", kUsers: "Foydalanuvchilar", kBranches: "Filiallar",
      weekCmp: "Hafta: {0} / {1} (qabul {2} / {3})", monthCmp: "Oy: {0} / {1} (qabul {2} / {3})",
      ranking: "🏆 Reyting (arizalar)", employeesByBranch: "👥 Xodimlar (filiallar kesimi)",
      fineTarget: "Bo'lim", fineWho: "Xodim", amount: "Summa (so'm)", fineQ: "{0} ga {1} so'm jarima yozilsinmi?",
      fineSent: "Jarima yozildi va moliyaga yuborildi ✅", pick: "Tanlang", readOnly: "Faqat ko'rish — ijro/bekor moliya bo'limida.",
      // Admin
      tUpdate: "🔄 Ma'lumot yangilash", inReport: "✅ Dam olish hisobotida", notInReport: "🚫 Hisobotga kirmaydi",
      toggleReport: "Hisobotga kiritish / chiqarish", employees: "xodim", noLocation: "📍 koordinata yo'q",
      updScope: "Kimdan so'raladi?", updAll: "👥 Barcha xodimlardan", updBranch: "🏢 Filial bo'yicha", updOne: "👤 Bitta xodimdan",
      updHr: "🧑‍💼 HR xodimlaridan", updQ: "{0} — {1} ta xodimdan ma'lumot yangilash so'ralsinmi? Ular yangilamaguncha botdan foydalana olmaydi.",
      updSent: "So'rov yuborilmoqda: {0} ta xodim ✅", updProgress: "Yangiladi: {0} · Kutilmoqda: {1}",
      topHr: "⭐ Eng faol HR", pickEmployee: "Xodimni qidiring",
      // IT
      tReport: "📊 Hisobot", tNames: "✏️ Ism o'zgarishlari", curPeriod: "Joriy davr", prevPeriod: "O'tgan davr",
      hired: "🟢 Ishga kirdi", left: "🔴 Ishdan ketdi", transferred: "🔄 Filial almashdi", nameChanged: "✏️ Ism o'zgardi",
      trial: "🧪 Sinovda (hozir)", learner: "🎓 O'rganuvchi (hozir)", rename: "✏️ Ismni o'zgartirish", newName: "Yangi ism-familiya",
      renameQ: "Ism «{0}» ga o'zgartirilsinmi?", moveBranch: "🔄 Ko'chirish",
      // Texnik
      tNew: "🆕 Yangi", tActive: "🔧 Jarayonda", tDone: "✅ Bajarilgan", tCancelled: "🚫 Bekor",
      accept: "🤝 Qabul qilish", tomorrow: "🕗 Ertaga", start: "▶️ Boshladim", finish: "✅ Tugatdim",
      costPh: "Xarajat, so'm (ixtiyoriy)", finishQ: "Topshiriq #{0} bajarildi deb belgilansinmi? Rahbarga baholash so'rovi boradi.",
      mediaBot: "📎 Rasm/video — botdagi kartochkada.", resultBot: "Natija rasmi — botda yuboriladi (ixtiyoriy).",
      rate: "⭐ Baholash", reviewPh: "Otziv (ixtiyoriy)", rateQ: "{0} yulduz bilan baholansinmi?", deadline: "Muddat",
      urgent: "🚨 Shoshilinch", manager: "Rahbar", tech: "Texnik", cost: "Xarajat",
    },
    ru: {
      hrTitle: "Панель HR", financeTitle: "Финансовый отдел", directorTitle: "Панель директора",
      adminTitle: "Администратор", itTitle: "Панель IT", techTitle: "Панель техника",
      som: "сум", total: "Всего", refresh: "Обновить", search: "Найти", searchPh: "Имя, телефон, должность…",
      empty: "Пока ничего нет.", nothingFound: "Никого не найдено.", error: "Произошла ошибка",
      approve: "Подтвердить", reject: "Отклонить", send: "Отправить", cancel: "Отменить",
      reasonPh: "Укажите причину (будет отправлена сотруднику)", reasonReq: "Укажите причину.",
      done: "Готово ✅", approved: "Подтверждено ✅", rejected: "Отклонено", sent: "Отправлено ✅",
      saved: "Сохранено ✅", handledRefresh: "Список обновлён.", allBranches: "Все филиалы",
      noBranch: "Без филиала", branch: "Филиал", position: "Должность", phone: "Телефон", back: "Назад",
      botOnly: "Это действие выполняется в боте (кнопки в карточке бота).",
      prev: "‹ Назад", next: "Далее ›", more: "Ещё",
      tHome: "📊 Обзор", tRegs: "🧾 Заявки сотрудников", tReqs: "📨 Запросы", tApps: "📥 Анкеты",
      tProb: "🧪 Испытательный", tStaff: "👥 Сотрудники", tDismissed: "🧑‍💼 Уволенные",
      kApps: "Новые анкеты", kAppsToday: "Анкеты сегодня", kRegs: "Заявки сотрудников",
      kReqs: "Открытые запросы", kProb: "Ожидают выхода", kProbActive: "Испытательный / обучение",
      kEmployees: "Сотрудники", kMgrReq: "Запросы руководителей",
      regsNew: "Новые", regsHandled: "Рассмотренные", regsMissing: "Нет в списке",
      approveRegQ: "Подтвердить {0} как сотрудника? Ему откроется панель.",
      hasDocs: "📎 Есть паспорт/диплом — смотрите кнопкой «🪪 Hujjatlar» в боте.",
      reqHours: "🕒 Рабочее время", reqTransfer: "🏢 Смена филиала", reqRaise: "💸 Зарплата", reqDayoff: "🔄 Выходной",
      now: "Сейчас", wants: "Просит", offerPh: "Сумма предложения (например 4 500 000)", offer: "Предложить",
      approveRaiseQ: "Утвердить {0} запрошенную зарплату {1}?",
      waitingEmployee: "HR сделал предложение — ждём ответа сотрудника",
      approveTransferQ: "{0} — перевести в филиал {1}?",
      appsNew: "🆕 Новые", appsInterview: "📅 Собеседование", appsWaiting: "⏳ Резерв", appsAccepted: "✅ Приняты", appsRejected: "❌ Отказ",
      appRejectHint: "Какой ответ отправить кандидату?", ownReason: "✍️ Своя причина", rejectQ: "Отклонить анкету? Кандидату будет отправлен ответ.",
      appBotNote: "Приём, собеседование и согласование зарплаты — в боте.",
      probSoon: "⚠️ Скоро заканчивается", probActive: "🟢 На испытании", probAwaiting: "⏳ Ожидают выхода", probEnded: "🏁 Завершён",
      permanent: "✅ Сделать постоянным", permanentQ: "Сделать {0} постоянным сотрудником?", nudge: "🔔 Напомнить руководителю",
      arrived: "✅ Вышел", notArrived: "❌ Не вышел", arrivedQ: "Подтвердить выход {0}? Сотрудник будет добавлен в список.",
      notArrivedQ: "Отметить, что {0} не вышел?", extendBot: "Продление срока — в боте.",
      manage: "🛠 Изменить", role: "Роль", status: "Статус", changeRole: "Сохранить роль", changeStatus: "Сохранить статус",
      changeBranch: "Сохранить филиал", roleQ: "Изменить роль на «{0}»?", branchQ: "Перевести сотрудника в филиал «{0}»?",
      dismissedAt: "Уволен", reason: "Причина", rehireBot: "Повторный приём — в боте.",
      tControl: "⚖️ Контроль", tDigest: "🗓 10 дней", tSalary: "🧮 Итоговая зарплата", tAdvance: "💵 Аванс", tReports: "📑 Отчёты",
      curMonth: "Этот месяц", allTime: "Весь период", stPending: "⏳ Ожидают", stExecuted: "✅ Исполнены", stCancelled: "🚫 Отменены",
      execute: "✅ Исполнено", executeQ: "Отметить штраф {0} — {1} как исполненный?", cancelFine: "🚫 Отменить",
      cancelPh: "Причина отмены (минимум 3 буквы)", writtenBy: "Выписал", olderPending: "Ожидают с прошлых периодов: {0} · {1}",
      executeAll: "✅ Исполнить все", executeAllQ: "Исполнить все ожидающие штрафы {0} за этот период?",
      inProgress: "идёт сейчас", salaryBase: "Оклад", dFines: "Штрафы", dAdvance: "Аванс",
      dMedicines: "Лекарства", dKpi: "KPI удержание", finalSalary: "К выплате", noSalary: "Оклад не указан — укажите через «💰 Oylik belgilash» в боте.",
      sendToEmp: "📨 Отправить расчёт сотруднику", sendToEmpQ: "Отправить расчёт зарплаты {0}?",
      advNone: "HR ещё не отправил список аванса.", payDate: "Дата выплаты", sendXlsx: "📨 Excel в чат",
      cardHidden: "Полный номер карты — в Excel файле (придёт в бот).",
      period: "Период", m1: "1 месяц", m2: "2 месяца", m3: "3 месяца", byDates: "🗓 По датам", from: "С", to: "По",
      download: "⬇️ Скачать", toChat: "📨 Отправить в чат", allReports: "📦 Все отчёты (в чат)",
      dlHint: "Если файл не открывается в Telegram — нажмите «Отправить в чат»: файл придёт в бот.",
      preparing: "Готовится…", downloaded: "Файл готов ✅",
      tStats: "📊 Статистика", tBranches: "🏢 Филиалы", tFines: "📋 Штрафы", tFine: "💸 Штраф",
      kAppsTotal: "Анкеты (всего)", kWeek: "За неделю", kMonth: "За месяц (30 дней)", kAccepted: "Принято",
      kVacancies: "Активные вакансии", kUniformNo: "Без формы", kUsers: "Пользователи", kBranches: "Филиалы",
      weekCmp: "Неделя: {0} / {1} (приём {2} / {3})", monthCmp: "Месяц: {0} / {1} (приём {2} / {3})",
      ranking: "🏆 Рейтинг (анкеты)", employeesByBranch: "👥 Сотрудники по филиалам",
      fineTarget: "Отдел", fineWho: "Сотрудник", amount: "Сумма (сум)", fineQ: "Оштрафовать {0} на {1} сум?",
      fineSent: "Штраф записан и отправлен в финансы ✅", pick: "Выберите", readOnly: "Только просмотр — исполнение/отмена в финансовом отделе.",
      tUpdate: "🔄 Обновление данных", inReport: "✅ В отчёте выходных", notInReport: "🚫 Не в отчёте",
      toggleReport: "Включить / исключить из отчёта", employees: "сотр.", noLocation: "📍 нет координат",
      updScope: "У кого запросить?", updAll: "👥 У всех сотрудников", updBranch: "🏢 По филиалу", updOne: "👤 У одного сотрудника",
      updHr: "🧑‍💼 У сотрудников HR", updQ: "{0} — запросить обновление данных у {1} сотрудников? До обновления бот будет им недоступен.",
      updSent: "Запрос отправляется: {0} сотрудников ✅", updProgress: "Обновили: {0} · Ожидается: {1}",
      topHr: "⭐ Самые активные HR", pickEmployee: "Найдите сотрудника",
      tReport: "📊 Отчёт", tNames: "✏️ Смена имён", curPeriod: "Текущий период", prevPeriod: "Прошлый период",
      hired: "🟢 Принято", left: "🔴 Уволилось", transferred: "🔄 Сменили филиал", nameChanged: "✏️ Смена имени",
      trial: "🧪 На испытании (сейчас)", learner: "🎓 Обучаются (сейчас)", rename: "✏️ Изменить имя", newName: "Новое имя и фамилия",
      renameQ: "Изменить имя на «{0}»?", moveBranch: "🔄 Перевести",
      tNew: "🆕 Новые", tActive: "🔧 В работе", tDone: "✅ Выполнены", tCancelled: "🚫 Отменены",
      accept: "🤝 Принять", tomorrow: "🕗 Завтра", start: "▶️ Начал", finish: "✅ Завершил",
      costPh: "Расходы, сум (необязательно)", finishQ: "Отметить задачу #{0} выполненной? Руководителю придёт запрос на оценку.",
      mediaBot: "📎 Фото/видео — в карточке бота.", resultBot: "Фото результата — можно отправить в боте.",
      rate: "⭐ Оценить", reviewPh: "Отзыв (необязательно)", rateQ: "Поставить {0} звёзд?", deadline: "Срок",
      urgent: "🚨 Срочно", manager: "Руководитель", tech: "Техник", cost: "Расходы",
    },
  };
  const T = (key, ...args) => {
    const L = (G() && G().lang()) || "uz";
    let s = (TX[L] && TX[L][key]) || TX.uz[key] || key;
    args.forEach((a, i) => { s = s.replace(`{${i}}`, a); });
    return s;
  };

  // ---------------- UMUMIY YORDAMCHILAR ----------------
  const h = (...a) => G().h(...a);
  const api = (...a) => G().api(...a);
  const money = (n) => `${(Number(n) || 0).toLocaleString("ru-RU").replace(/\s/g, " ")} ${T("som")}`;
  const dt = (s) => (s ? String(s).slice(0, 16) : "");
  const join = (...parts) => parts.filter((x) => x !== null && x !== undefined && x !== "").join(" · ");
  const qs = (obj) => {
    const p = Object.entries(obj).filter(([, v]) => v !== null && v !== undefined && v !== "");
    return p.length ? "?" + p.map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join("&") : "";
  };
  const STATE = { ret: null, finScope: "cur", finStatus: "pending", dirScope: "cur" };
  const ROLES = {
    uz: { admin: "👑 Administrator", hr: "🧑‍💼 HR", director: "👔 Direktor", accountant: "🧮 Moliya",
          it: "🖥 IT", tech: "🔧 Texnik", manager: "🏢 Filial rahbari", pharmacist: "💊 Farmatsevt",
          employee: "👷 Xodim", candidate: "🧑 Nomzod" },
    ru: { admin: "👑 Администратор", hr: "🧑‍💼 HR", director: "👔 Директор", accountant: "🧮 Финансы",
          it: "🖥 IT", tech: "🔧 Техник", manager: "🏢 Руководитель", pharmacist: "💊 Фармацевт",
          employee: "👷 Сотрудник", candidate: "🧑 Кандидат" },
  };
  const roleName = (r) => ((ROLES[G().lang()] || ROLES.uz)[r] || r || "—");

  /** Panel sarlavhasi + tablar. Kontent qutisini qaytaradi. */
  function shell(name, icon, tabs, active) {
    const g = G();
    g.setBack("#/");
    const me = g.me() || {};
    const content = h("div");
    g.mount(
      h("div", { class: "top" }, h("div", { class: "mark", "aria-hidden": "true" }, icon),
        h("div", null, h("h1", null, T(name + "Title")),
          h("div", { class: "sub" }, join(me.name, me.role_title)))),
      h("div", { class: "tabs", role: "tablist" }, ...tabs.map(([key, label, n]) =>
        h("button", { class: "tab" + (key === active ? " active" : ""), type: "button", role: "tab",
                      "aria-selected": key === active ? "true" : "false",
                      onclick: () => g.go(`#/${name}/${key}`) },
          label, n ? h("span", { class: "n" }, String(n)) : null))),
      content);
    // Faol tab ko'rinmay qolmasin (tablar ko'p — gorizontal aylantiriladi)
    const activeTab = document.querySelector(".tabs .tab.active");
    if (activeTab && activeTab.scrollIntoView) activeTab.scrollIntoView({ block: "nearest", inline: "center" });
    window.scrollTo(0, 0);
    return content;
  }
  /** Ichki (tafsilot) sahifa — tablar o'rniga sarlavha va «orqaga». */
  function page(back, title, sub) {
    const g = G();
    g.setBack(back);
    const content = h("div");
    g.mount(h("div", { class: "top" },
      h("button", { class: "mark", type: "button", "aria-label": T("back"), onclick: () => g.go(back) }, "‹"),
      h("div", null, h("h1", null, title || ""), sub ? h("div", { class: "sub" }, sub) : null)), content);
    return content;
  }
  function skeleton(box, n = 3) {
    fill(box, ...Array.from({ length: n }, () => h("div", { class: "skeleton" })));
  }
  const clean = (nodes) => nodes.filter((n) => n !== null && n !== undefined && n !== false);
  const fill = (el, ...nodes) => el.replaceChildren(...clean(nodes));
  const add = (el, ...nodes) => el.append(...clean(nodes));
  const emptyEl = (text) => h("div", { class: "empty" }, text || T("empty"));
  const notice = (text, ok) => h("div", { class: "notice" + (ok ? " ok" : "") }, text);
  /** Ko'rinishni xavfsiz chizish: yuklanish → natija yoki xato (qayta urinish bilan). */
  async function view(box, fn) {
    skeleton(box);
    try { await fn(); } catch (e) {
      if (e && (e.status === 401 || e.status === 403)) return G().renderError(e);
      fill(box, notice(e.message || T("error")),
        h("button", { class: "btn secondary", type: "button", onclick: () => view(box, fn) }, T("refresh")));
    }
  }
  function card(title, metas, actions, ...extras) {
    return h("div", { class: "req" }, h("div", { class: "title" }, title),
      ...(metas || []).filter(Boolean).map((m) => h("div", { class: "meta" }, m)),
      actions && actions.length ? h("div", { class: "card-actions wrap" }, ...actions) : null,
      ...extras.filter(Boolean));
  }
  /** Amal tugmasi: (tasdiq so'rash) → bajarish → toast; 404/409 da ro'yxat yangilanadi. */
  function act(label, cls, fn, opts = {}) {
    return h("button", { class: "btn " + (cls || ""), type: "button", onclick: async (ev) => {
      const el = ev.currentTarget;
      if (opts.confirm && !(await G().ask(opts.confirm))) return;
      el.disabled = true;
      try {
        const res = await fn();
        G().haptic("success");
        if (opts.ok) G().toast(typeof opts.ok === "function" ? opts.ok(res) : opts.ok);
        if (opts.after) await opts.after(res);
      } catch (e) {
        G().toast(e.message || T("error"), true);
        if ((e.status === 409 || e.status === 404) && opts.refresh) await opts.refresh();
      } finally { el.disabled = false; }
    } }, label);
  }
  /** Sabab bilan amal: tugma bosilganda kartochka ichida matn maydoni ochiladi. */
  function withReason(label, cls, placeholder, sendLabel, fn, opts = {}) {
    const ta = h("textarea", { class: "field", maxlength: 1000, placeholder });
    const form = h("div", { class: "inline-form", hidden: true }, ta,
      act(sendLabel, opts.sendCls || "danger", async () => {
        const v = ta.value.trim();
        if ((opts.min || 1) > v.length) throw new Error(opts.minMsg || T("reasonReq"));
        return fn(v);
      }, opts));
    const toggle = h("button", { class: "btn " + (cls || ""), type: "button",
      onclick: () => { form.hidden = !form.hidden; if (!form.hidden) setTimeout(() => ta.focus(), 30); } }, label);
    return [toggle, form];
  }
  function kpis(items) {
    return h("div", { class: "kpis" }, ...items.filter(Boolean).map(([label, value, go, tone]) => {
      const props = { class: "kpi" + (tone ? " " + tone : "") };
      if (go) { props.type = "button"; props.onclick = () => G().go(go); }
      return h(go ? "button" : "div", props, h("b", null, String(value ?? 0)), h("span", null, label));
    }));
  }
  function kv(rows) {
    return h("div", { class: "kv" }, ...rows.filter(([, v]) => v !== null && v !== undefined && v !== "")
      .flatMap(([k, v]) => [h("div", { class: "k" }, k), h("div", { class: "v" }, String(v))]));
  }
  function searchBar(value, onSearch, extra) {
    const input = h("input", { class: "field", type: "search", maxlength: 100, value: value || "",
                               placeholder: T("searchPh"), enterkeyhint: "search" });
    const run = () => onSearch(input.value.trim());
    input.addEventListener("keydown", (e) => { if (e.key === "Enter") run(); });
    return h("div", { class: "search" }, input, extra || null,
      h("button", { class: "btn secondary", type: "button", onclick: run }, "🔍"));
  }
  function branchSelect(branches, current, withAll = true, withNone = false) {
    const opts = [];
    if (withAll) opts.push(["", T("allBranches")]);
    if (withNone) opts.push(["0", T("noBranch")]);
    branches.forEach((b) => opts.push([String(b.id), b.name]));
    return G().select(opts, current === undefined || current === null ? "" : String(current));
  }
  function subTabs(items, active, onPick) {
    return h("div", { class: "tabs sub", role: "tablist" }, ...items.map(([key, label, n]) =>
      h("button", { class: "tab sm" + (key === active ? " active" : ""), type: "button",
                    onclick: () => onPick(key) }, label, n ? h("span", { class: "n" }, String(n)) : null)));
  }
  function empRow(e, onClick) {
    return h("button", { class: "row", type: "button", onclick: onClick },
      h("span", { class: "ico", "aria-hidden": "true" }, "👤"),
      h("span", { class: "body" }, h("div", { class: "title" }, e.full_name || "—"),
        h("div", { class: "meta" }, join(e.position, e.branch || T("noBranch"), e.emp_status !== "regular" ? e.emp_status_label : null))),
      h("span", { class: "chev", "aria-hidden": "true" }, "›"));
  }
  function empList(box, list, onClick) {
    if (!list.length) return add(box, emptyEl(T("nothingFound")));
    add(box, h("div", { class: "list" }, ...list.map((e) => empRow(e, () => onClick(e)))));
  }

  // ---------------- EXCEL HISOBOTLAR (direktor + moliya) ----------------
  async function download(path, fallbackName) {
    const tg = window.Telegram && window.Telegram.WebApp;
    let res;
    try {
      res = await fetch("/api/v1/app" + path, { headers: { Authorization: "tma " + (tg ? tg.initData : "") } });
    } catch (_) { throw new Error(T("error")); }
    if (!res.ok) {
      let msg = T("error");
      try { const j = await res.json(); msg = (j.error && j.error.message) || msg; } catch (_) { /* fayl emas */ }
      const err = new Error(msg); err.status = res.status; throw err;
    }
    const blob = await res.blob();
    const cd = res.headers.get("Content-Disposition") || "";
    const m = /filename\*=UTF-8''([^;]+)/i.exec(cd) || /filename="([^"]+)"/i.exec(cd);
    const name = m ? decodeURIComponent(m[1]) : fallbackName;
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = name; a.rel = "noopener";
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  }
  async function reportsView(box, base) {
    const kinds = await api("GET", `/${base}/reports`);
    fill(box);
    const kindSel = G().select(kinds.map((k) => [k.kind, k.title]));
    const periodSel = G().select([["1", T("m1")], ["2", T("m2")], ["3", T("m3")], ["dates", T("byDates")]], "1");
    const today = new Date(Date.now() + 5 * 3600 * 1000).toISOString().slice(0, 10);
    const from = h("input", { class: "field", type: "date", max: today, value: today.slice(0, 8) + "01" });
    const to = h("input", { class: "field", type: "date", max: today, value: today });
    const dates = h("div", { class: "inline-form", hidden: true }, G().labeled(T("from"), from), G().labeled(T("to"), to));
    const sync = () => {
      const k = kinds.find((x) => x.kind === kindSel.value);
      periodSel.disabled = !(k && k.needs_period);
      dates.hidden = periodSel.disabled || periodSel.value !== "dates";
    };
    kindSel.addEventListener("change", sync);
    periodSel.addEventListener("change", sync);
    const range = () => (periodSel.value === "dates" ? { date_from: from.value, date_to: to.value }
      : { months: Number(periodSel.value) });
    const query = () => {
      const r = range();
      return r.months ? qs({ months: r.months }) : qs({ from: r.date_from, to: r.date_to });
    };
    add(box, G().labeled(T("tReports"), kindSel), G().labeled(T("period"), periodSel), dates,
      h("div", { class: "stack" },
        act(T("download"), "", async () => {
          G().toast(T("preparing"));
          await download(`/${base}/reports/${kindSel.value}/file${query()}`, `${kindSel.value}.xlsx`);
        }, { ok: T("downloaded") }),
        act(T("toChat"), "secondary", () => api("POST", `/${base}/reports/${kindSel.value}/send`, range()),
          { ok: T("sent") }),
        base === "director" ? act(T("allReports"), "secondary", () => api("POST", "/director/reports/all/send", range()),
          { ok: T("sent") }) : null),
      h("p", { class: "hint", style: "margin-top:12px" }, T("dlHint")));
    sync();
  }

  // ---------------- JARIMA KARTOCHKASI (moliya + direktor) ----------------
  function fineCard(f, opts = {}) {
    const metas = [
      join(f.branch, f.position),
      `💰 ${f.amount || "—"} · ${dt(f.created_at)}`,
      `✍️ ${f.reason || "—"}`,
      `🧑‍💼 ${T("writtenBy")}: ${join(f.created_by, f.source)}`,
      f.status === "executed" ? `✅ ${join(f.executed_by, dt(f.executed_at))}` : null,
      f.status === "cancelled" ? `🚫 ${join(f.cancelled_by, dt(f.cancelled_at))} — ${f.cancel_reason || ""}` : null,
    ];
    const actions = [];
    let extra = null;
    if (opts.manage && f.status !== "cancelled") {
      if (f.status === "pending") {
        actions.push(act(T("execute"), "", () => api("POST", `/finance/fines/${f.id}/execute`),
          { confirm: T("executeQ", f.employee_name || "", f.amount || ""), ok: T("done"), after: opts.refresh, refresh: opts.refresh }));
      }
      const [toggle, form] = withReason(T("cancelFine"), "danger", T("cancelPh"), T("cancelFine"),
        (reason) => api("POST", `/finance/fines/${f.id}/cancel`, { reason }),
        { min: 3, ok: T("done"), after: opts.refresh, refresh: opts.refresh });
      actions.push(toggle);
      extra = form;
    }
    const badgeCls = f.status === "cancelled" ? "badge off" : f.status === "pending" ? "badge warn" : "badge";
    return card(`#${f.id} · ${f.employee_name || "—"}`, metas, actions,
      h("div", { class: "tags" }, h("span", { class: badgeCls }, f.status_label)), extra);
  }
  async function finesControl(box, base, manage) {
    const scopeKey = manage ? "finScope" : "dirScope";
    const scope = STATE[scopeKey];
    const status = STATE.finStatus;
    const ov = await api("GET", base === "finance" ? `/finance${qs({ scope })}` : `/director/fines${qs({ scope })}`);
    const c = ov.counts;
    const draw = async (pageNo) => {
      const listPath = base === "finance" ? "/finance/fines" : "/director/fines/list";
      const data = await api("GET", listPath + qs({ status, scope, page: pageNo }));
      fill(box, 
        subTabs([["cur", T("curMonth")], ["all", T("allTime")]], scope, (k) => { STATE[scopeKey] = k; view(box, () => finesControl(box, base, manage)); }),
        kpis([[`${T("stPending")} · ${money(c.pending.sum)}`, c.pending.count, null, "warn"],
              [`${T("stExecuted")} · ${money(c.executed.sum)}`, c.executed.count],
              [`${T("stCancelled")} · ${money(c.cancelled.sum)}`, c.cancelled.count, null, "off"]]),
        subTabs([["pending", T("stPending"), c.pending.count], ["executed", T("stExecuted")], ["cancelled", T("stCancelled")]],
          status, (k) => { STATE.finStatus = k; view(box, () => finesControl(box, base, manage)); }),
        manage ? null : notice(T("readOnly")));
      if (!data.items.length) return add(box, emptyEl());
      const refresh = () => view(box, () => finesControl(box, base, manage));
      data.items.forEach((f) => add(box, fineCard(f, { manage, refresh })));
      if (pageNo > 0 || data.has_next) {
        add(box, h("div", { class: "pager" },
          h("button", { class: "btn secondary", type: "button", disabled: pageNo === 0, onclick: () => draw(pageNo - 1).catch((e) => G().toast(e.message, true)) }, T("prev")),
          h("button", { class: "btn secondary", type: "button", disabled: !data.has_next, onclick: () => draw(pageNo + 1).catch((e) => G().toast(e.message, true)) }, T("next"))));
      }
    };
    await draw(0);
  }

  // =====================================================================
  //                                HR
  // =====================================================================
  P.meta.hr = { icon: "👨‍💼", title: { uz: "HR paneli", ru: "Панель HR" },
                hint: { uz: "Arizalar, so'rovlar, sinov, xodimlar", ru: "Анкеты, запросы, испытательный срок, сотрудники" } };
  const HR = { home: null, branches: [] };

  P.routes.hr = async (parts) => {
    const tab = parts[0] || "home";
    if (tab === "emp" && parts[1]) return hrEmployee(Number(parts[1]));
    if (tab === "app" && parts[1]) return hrApplication(Number(parts[1]));
    if (tab === "reg" && parts[1]) return hrStaffReg(Number(parts[1]));
    STATE.ret = `#/hr/${tab}`;
    const home = HR.home || (HR.home = await api("GET", "/hr"));
    HR.branches = home.branches;
    const c = home.counts;
    const reqs = c.work_hours + c.transfers + c.raises + c.dayoff;
    const box = shell("hr", "👨‍💼", [["home", T("tHome")], ["regs", T("tRegs"), c.staff_regs], ["requests", T("tReqs"), reqs],
      ["apps", T("tApps"), c.apps_new], ["probation", T("tProb"), c.prob_awaiting], ["staff", T("tStaff")],
      ["dismissed", T("tDismissed")]], tab);
    HR.home = null;   // keyingi ochilishda yangi raqamlar
    const views = { home: hrHome, regs: hrRegs, requests: hrRequests, apps: hrApps, probation: hrProbation,
                    staff: hrStaff, dismissed: hrDismissed };
    await view(box, () => (views[tab] || hrHome)(box, home));
  };

  async function hrHome(box, home) {
    const c = home.counts;
    fill(box, kpis([
      [T("kApps"), c.apps_new, "#/hr/apps", c.apps_new ? "warn" : null], [T("kAppsToday"), c.apps_today],
      [T("kRegs"), c.staff_regs, "#/hr/regs", c.staff_regs ? "warn" : null],
      [T("kReqs"), c.work_hours + c.transfers + c.raises + c.dayoff, "#/hr/requests"],
      [T("kProb"), c.prob_awaiting, "#/hr/probation"], [T("kProbActive"), c.prob_active, "#/hr/probation"],
      [T("kEmployees"), c.employees, "#/hr/staff"], [T("kMgrReq"), c.manager_requests],
    ]), h("p", { class: "hint", style: "margin-top:12px" }, T("appBotNote")));
  }

  async function hrRegs(box) {
    const kind = STATE.regsKind || "new";
    const list = await api("GET", `/hr/staff-regs${qs({ kind })}`);
    fill(box, subTabs([["new", T("regsNew")], ["handled", T("regsHandled")], ["missing", T("regsMissing")]], kind,
      (k) => { STATE.regsKind = k; view(box, () => hrRegs(box)); }));
    if (!list.length) return add(box, emptyEl());
    add(box, h("div", { class: "list" }, ...list.map((r) => h("button", { class: "row", type: "button",
      onclick: () => G().go(`#/hr/reg/${r.id}`) },
      h("span", { class: "ico", "aria-hidden": "true" }, "🧾"),
      h("span", { class: "body" }, h("div", { class: "title" }, `#${r.id} · ${r.full_name || "—"}`),
        h("div", { class: "meta" }, join(r.position, r.branch, dt(r.created_at)))),
      h("span", { class: "badge" + (r.status === "new" ? " warn" : r.status === "rejected" ? " off" : "") }, r.status_label)))));
  }

  async function hrStaffReg(rid) {
    const box = page("#/hr/regs", `🧾 #${rid}`);
    await view(box, async () => {
      const r = await api("GET", `/hr/staff-regs/${rid}`);
      const back = () => G().go("#/hr/regs");
      fill(box, kv([
        ["👤", r.full_name], ["📅", r.birth_date], ["📱", r.phone], ["👪", r.parent_phone], ["💼", r.position],
        ["🏢", r.branch], ["📍", r.address], ["🕒", r.work_hours], ["💰", r.salary], ["🛌", r.rest_day],
        ["🎓", r.education], ["⏳", r.since], ["🧩", r.extra_info], ["📌", r.status_label],
        ["👔", r.handled_by], ["✍️", r.reject_reason], ["🗓", dt(r.created_at)],
      ]), r.has_documents ? h("p", { class: "hint", style: "margin-top:10px" }, T("hasDocs")) : null);
      if (r.status !== "new") return;
      const [toggle, form] = withReason("❌ " + T("reject"), "danger", T("reasonPh"), "❌ " + T("reject"),
        (reason) => api("POST", `/hr/staff-regs/${rid}/reject`, { reason }), { ok: T("rejected"), after: back, refresh: back });
      add(box, h("div", { class: "card-actions wrap" },
        act("✅ " + T("approve"), "", () => api("POST", `/hr/staff-regs/${rid}/approve`),
          { confirm: T("approveRegQ", r.full_name || ""), ok: T("approved"), after: back, refresh: back }), toggle), form);
    });
  }

  async function hrRequests(box) {
    const r = await api("GET", "/hr/requests");
    const refresh = () => view(box, () => hrRequests(box));
    fill(box);
    const any = r.work_hours.length + r.transfers.length + r.raises.length + r.dayoff.length;
    if (!any) return add(box, emptyEl());
    const decide = (path, body) => api("POST", path, body);
    const common = { refresh, after: refresh };
    if (r.work_hours.length) add(box, h("h2", null, T("reqHours")));
    r.work_hours.forEach((x) => {
      const [toggle, form] = withReason("❌ " + T("reject"), "danger", T("reasonPh"), "❌ " + T("reject"),
        (reason) => decide(`/hr/work-hours/${x.id}`, { approve: false, reason }), { ...common, ok: T("rejected") });
      add(box, card(x.full_name || "—", [join(x.branch, x.position), `${T("now")}: ${x.current || "—"}`, `${T("wants")}: ${x.requested}`],
        [act("✅ " + T("approve"), "", () => decide(`/hr/work-hours/${x.id}`, { approve: true }), { ...common, ok: T("approved") }), toggle], form));
    });
    if (r.transfers.length) add(box, h("h2", null, T("reqTransfer")));
    r.transfers.forEach((x) => add(box, card(x.full_name || "—", [x.position, `${x.from_branch || "—"} → ${x.to_branch || "—"}`], [
      act("✅ " + T("approve"), "", () => decide(`/hr/transfers/${x.id}`, { approve: true }),
        { ...common, ok: T("approved"), confirm: T("approveTransferQ", x.full_name || "", x.to_branch || "") }),
      act("❌ " + T("reject"), "danger", () => decide(`/hr/transfers/${x.id}`, { approve: false }), { ...common, ok: T("rejected") }),
    ])));
    if (r.raises.length) add(box, h("h2", null, T("reqRaise")));
    r.raises.forEach((x) => {
      const [rejT, rejF] = withReason("❌ " + T("reject"), "danger", T("reasonPh"), "❌ " + T("reject"),
        (value) => decide(`/hr/raises/${x.id}`, { action: "reject", value }), { ...common, ok: T("rejected") });
      const lines = [join(x.branch, x.position), `${T("now")}: ${x.current || "—"}`,
        `${T("wants")}: ${x.requested || "—"}${x.offered ? ` · HR: ${x.offered}` : ""}`];
      // HR taklif bergan — navbat xodimda: faqat rad etish (eskirgan so'rovni yopish)
      if (x.last_offer_by === "hr") {
        add(box, card(x.full_name || "—", [...lines, "⏳ " + T("waitingEmployee")], [rejT], rejF));
        return;
      }
      const [offT, offF] = withReason("💬 " + T("offer"), "secondary", T("offerPh"), "💬 " + T("offer"),
        (value) => decide(`/hr/raises/${x.id}`, { action: "offer", value }), { ...common, ok: T("sent"), sendCls: "primary" });
      add(box, card(x.full_name || "—", lines, [
        act("✅ " + T("approve"), "", () => decide(`/hr/raises/${x.id}`, { action: "approve" }),
          { ...common, ok: T("approved"), confirm: T("approveRaiseQ", x.full_name || "", x.requested || "") }),
        offT, rejT], offF, rejF));
    });
    if (r.dayoff.length) add(box, h("h2", null, T("reqDayoff")));
    r.dayoff.forEach((x) => add(box, card(x.full_name || "—", [x.branch, `${x.from_day || "—"} → ${x.to_day || "—"}`, x.reason], [
      act("✅ " + T("approve"), "", () => decide(`/hr/dayoff/${x.id}`, { approve: true }), { ...common, ok: T("approved") }),
      act("❌ " + T("reject"), "danger", () => decide(`/hr/dayoff/${x.id}`, { approve: false }), { ...common, ok: T("rejected") }),
    ])));
  }

  async function hrApps(box) {
    const status = STATE.appStatus || "new";
    const list = await api("GET", `/hr/applications${qs({ status })}`);
    fill(box, subTabs([["new", T("appsNew")], ["interview", T("appsInterview")], ["waiting", T("appsWaiting")],
      ["accepted", T("appsAccepted")], ["rejected", T("appsRejected")]], status, (k) => { STATE.appStatus = k; view(box, () => hrApps(box)); }));
    if (!list.length) return add(box, emptyEl());
    add(box, h("div", { class: "list" }, ...list.map((a) => h("button", { class: "row", type: "button",
      onclick: () => G().go(`#/hr/app/${a.id}`) },
      h("span", { class: "ico", "aria-hidden": "true" }, "📄"),
      h("span", { class: "body" }, h("div", { class: "title" }, `#${a.id} · ${a.full_name || "—"}`),
        h("div", { class: "meta" }, join(a.position, a.branch, dt(a.created_at)))),
      h("span", { class: "chev", "aria-hidden": "true" }, "›")))));
  }

  async function hrApplication(aid) {
    const box = page("#/hr/apps", `📄 #${aid}`);
    await view(box, async () => {
      const a = await api("GET", `/hr/applications/${aid}`);
      const back = () => G().go("#/hr/apps");
      fill(box, kv([
        ["👤", a.full_name], ["💼", a.position], ["🏢", a.branch], ["📱", a.phone], ["📅", a.birth_date],
        ["🌆", join(a.city, a.district)], ["📍", a.address], ["🕒", a.shift], ["🎓", a.education],
        ["💼", a.exp_years], ["💰", a.expected_salary || a.prev_salary], ["🌍", a.languages],
        ["💻", a.computer_level], ["✍️", a.reason], ["📌", a.status_label], ["👔", a.handled_by],
        ["🗒", a.hr_comment], ["🗓", dt(a.created_at)],
      ]), notice(T("appBotNote")));
      if (!a.can_reject) return;
      const reject = (body) => api("POST", `/hr/applications/${aid}/reject`, body);
      add(box, h("h2", null, T("appRejectHint")), h("div", { class: "options" },
        ...a.reject_templates.map((tpl) => act(tpl.label, "secondary", () => reject({ template: tpl.key }),
          { confirm: T("rejectQ"), ok: T("rejected"), after: back, refresh: back }))));
      const [toggle, form] = withReason(T("ownReason"), "secondary", T("reasonPh"), "❌ " + T("reject"),
        (reason) => reject({ reason }), { ok: T("rejected"), after: back, refresh: back });
      add(box, h("div", { class: "stack" }, toggle, form));
    });
  }

  async function hrProbation(box) {
    const bid = STATE.probBranch || "";
    const d = await api("GET", `/hr/probations${qs({ branch_id: bid })}`);
    const refresh = () => view(box, () => hrProbation(box));
    const sel = branchSelect(HR.branches, bid);
    sel.addEventListener("change", () => { STATE.probBranch = sel.value; refresh(); });
    fill(box, sel, kpis([[T("probSoon"), d.counts.soon, null, d.counts.soon ? "warn" : null],
      [T("probActive"), d.counts.active], [T("probAwaiting"), d.counts.awaiting], [T("probEnded"), d.counts.ended, null, d.counts.ended ? "off" : null]]));
    const groups = [["soon", T("probSoon")], ["ended", T("probEnded")], ["awaiting", T("probAwaiting")], ["active", T("probActive")]];
    let any = false;
    for (const [key, title] of groups) {
      if (!d[key].length) continue;
      any = true;
      add(box, h("h2", null, title));
      d[key].forEach((p) => {
        const name = p.full_name || "—";
        const actions = key === "awaiting" ? [
          act(T("arrived"), "", () => api("POST", `/hr/probations/${p.id}/arrival`, { arrived: true }),
            { confirm: T("arrivedQ", name), ok: T("done"), after: refresh, refresh }),
          act(T("notArrived"), "danger", () => api("POST", `/hr/probations/${p.id}/arrival`, { arrived: false }),
            { confirm: T("notArrivedQ", name), ok: T("done"), after: refresh, refresh }),
          act(T("nudge"), "secondary", () => api("POST", `/hr/probations/${p.id}/nudge`), { ok: T("sent"), refresh }),
        ] : [act(T("permanent"), "", () => api("POST", `/hr/probations/${p.id}/permanent`),
          { confirm: T("permanentQ", name), ok: T("done"), after: refresh, refresh })];
        add(box, card(name, [join(p.position, p.branch), p.state, `${p.start_date} → ${p.end_date}`, key !== "awaiting" ? T("extendBot") : null], actions));
      });
    }
    if (!any) add(box, emptyEl());
  }

  async function hrStaff(box, _home, opts = {}) {
    const ret = opts.ret || "#/hr/staff";
    const st = STATE.staff || (STATE.staff = { q: "", branch: "" });
    const sel = branchSelect(HR.branches.length ? HR.branches : (await api("GET", "/hr/employee-options")).branches, st.branch);
    const results = h("div");
    const run = async () => {
      st.branch = sel.value;
      skeleton(results, 2);
      try {
        const list = await api("GET", `/hr/employees${qs({ q: st.q, branch_id: st.branch })}`);
        fill(results);
        empList(results, list, (e) => { STATE.ret = ret; G().go(`#/hr/emp/${e.user_id}`); });
      } catch (e) { fill(results, notice(e.message)); }
    };
    sel.addEventListener("change", run);
    fill(box, searchBar(st.q, (v) => { st.q = v; run(); }), sel, h("div", { style: "height:10px" }), results);
    await run();
  }

  async function hrEmployee(uid) {
    const back = STATE.ret && STATE.ret.includes("staff") ? STATE.ret : "#/hr/staff";
    const box = page(back, "👤");
    await view(box, async () => {
      const [p, opt] = await Promise.all([api("GET", `/hr/employees/${uid}`), api("GET", "/hr/employee-options")]);
      const refresh = () => hrEmployee(uid);
      G().mount(h("div", { class: "top" },
        h("button", { class: "mark", type: "button", "aria-label": T("back"), onclick: () => G().go(back) }, "‹"),
        h("div", null, h("h1", null, p.full_name || "—"), h("div", { class: "sub" }, join(p.position, p.branch_name)))), box);
      fill(box, kv([
        ["💼", p.position], ["🏢", p.branch_name || T("noBranch")], ["🏷", p.emp_status_label], ["📱", p.phone],
        ["👪", p.parent_phone], ["📅", p.birth_date], ["📍", p.address], ["🕒", p.work_hours], ["🛌", p.rest_day],
        ["🎓", p.education], ["💰", p.monthly_salary], ["⏳", p.since], ["🧩", p.extra_info],
      ]), p.has_documents ? h("p", { class: "hint", style: "margin-top:10px" }, T("hasDocs")) : null, h("h2", null, T("manage")));
      const roleSel = G().select(opt.roles.map((r) => [r.value, r.label]), p.role);
      const stSel = G().select(opt.statuses.map((s) => [s.value, s.label]), p.emp_status);
      const brSel = G().select(opt.branches.map((b) => [String(b.id), b.name]), p.branch_id || "");
      const label = (sel) => sel.options[sel.selectedIndex] ? sel.options[sel.selectedIndex].text : "";
      add(box, 
        G().labeled(T("role"), roleSel), h("div", { class: "stack" }, act(T("changeRole"), "secondary",
          () => api("POST", `/hr/employees/${uid}/role`, { role: roleSel.value }), { confirm: T("roleQ", label(roleSel)), ok: T("saved"), after: refresh })),
        G().labeled(T("status"), stSel), h("div", { class: "stack" }, act(T("changeStatus"), "secondary",
          () => api("POST", `/hr/employees/${uid}/status`, { status: stSel.value }), { ok: T("saved"), after: refresh })),
        G().labeled(T("branch"), brSel), h("div", { class: "stack" }, act(T("changeBranch"), "secondary",
          () => api("POST", `/hr/employees/${uid}/branch`, { branch_id: Number(brSel.value) }), { confirm: T("branchQ", label(brSel)), ok: T("saved"), after: refresh })));
    });
  }

  async function hrDismissed(box) {
    const st = STATE.dis || (STATE.dis = { q: "", branch: "" });
    const sel = branchSelect(HR.branches, st.branch);
    const results = h("div");
    const run = async () => {
      st.branch = sel.value;
      skeleton(results, 2);
      try {
        const list = await api("GET", `/hr/dismissed${qs({ q: st.q, branch_id: st.branch })}`);
        fill(results, ...(list.length ? list.map((d) => card(d.full_name || "—",
          [join(d.position, d.branch), d.phone, `${T("dismissedAt")}: ${dt(d.dismissed_at)}`, d.reason ? `${T("reason")}: ${d.reason}` : null]))
          : [emptyEl(T("nothingFound"))]), h("p", { class: "hint" }, T("rehireBot")));
      } catch (e) { fill(results, notice(e.message)); }
    };
    sel.addEventListener("change", run);
    fill(box, searchBar(st.q, (v) => { st.q = v; run(); }), sel, h("div", { style: "height:10px" }), results);
    await run();
  }

  // =====================================================================
  //                             MOLIYA
  // =====================================================================
  P.meta.finance = { icon: "🧮", title: { uz: "Moliya bo'limi", ru: "Финансовый отдел" },
                     hint: { uz: "Jarimalar, 10 kunlik, yakuniy oylik, avans", ru: "Штрафы, 10 дней, итоговая зарплата, аванс" } };

  P.routes.finance = async (parts) => {
    const tab = parts[0] || "control";
    const box = shell("finance", "🧮", [["control", T("tControl")], ["digest", T("tDigest")], ["salary", T("tSalary")],
      ["advance", T("tAdvance")], ["reports", T("tReports")]], tab);
    const views = { control: (b) => finesControl(b, "finance", true), digest: finDigest, salary: finSalary,
                    advance: finAdvance, reports: (b) => reportsView(b, "finance") };
    await view(box, () => (views[tab] || views.control)(box));
  };

  async function finDigest(box, start) {
    const d = await api("GET", `/finance/digest${qs({ start: start || STATE.digest })}`);
    STATE.digest = d.start;
    const go = (s) => { STATE.digest = s; view(box, () => finDigest(box, s)); };
    const t = d.totals;
    fill(box, 
      h("div", { class: "plan-head" }, h("b", null, d.label), d.in_progress ? h("span", { class: "badge warn" }, T("inProgress")) : null),
      kpis([[`${T("stPending")} · ${money(t.pending.sum)}`, t.pending.count, null, t.pending.count ? "warn" : null],
            [`${T("stExecuted")} · ${money(t.executed.sum)}`, t.executed.count],
            [`${T("stCancelled")} · ${money(t.cancelled.sum)}`, t.cancelled.count, null, "off"]]),
      d.older_pending.count ? notice(T("olderPending", d.older_pending.count, money(d.older_pending.sum))) : null,
      h("div", { class: "pager" },
        h("button", { class: "btn secondary", type: "button", onclick: () => go(d.prev) }, T("prev")),
        h("button", { class: "btn secondary", type: "button", disabled: !d.next, onclick: () => d.next && go(d.next) }, T("next"))));
    if (!d.people.length) return add(box, emptyEl());
    const refresh = () => go(d.start);
    d.people.forEach((p) => {
      const pending = p.fines.filter((f) => f.status === "pending").length;
      add(box, h("h2", null, `${p.state === "pending" ? "⏳" : p.state === "executed" ? "✅" : "🚫"} ${p.name} · ${p.branch || "—"} · ${money(p.active_sum)}`));
      if (pending > 1) {
        add(box, h("div", { class: "stack", style: "margin:0 0 8px" }, act(T("executeAll"), "",
          () => api("POST", `/finance/digest/${p.user_id}/execute${qs({ start: d.start })}`),
          { confirm: T("executeAllQ", p.name), ok: T("done"), after: refresh, refresh })));
      }
      p.fines.forEach((f) => add(box, fineCard(f, { manage: true, refresh })));
    });
  }

  async function finSalary(box) {
    const st = STATE.sal || (STATE.sal = { q: "" });
    const results = h("div");
    const run = async () => {
      skeleton(results, 2);
      try {
        const list = await api("GET", `/finance/employees${qs({ q: st.q })}`);
        fill(results);
        empList(results, list, (e) => salaryCard(results, e.user_id));
      } catch (e) { fill(results, notice(e.message)); }
    };
    fill(box, searchBar(st.q, (v) => { st.q = v; run(); }), results);
    await run();
  }
  async function salaryCard(box, uid) {
    skeleton(box, 2);
    const s = await api("GET", `/finance/employees/${uid}/salary`).catch((e) => { fill(box, notice(e.message)); return null; });
    if (!s) return;
    const names = { fines: T("dFines"), advance: T("dAdvance"), medicines: T("dMedicines"), kpi: T("dKpi") };
    fill(box, h("div", { class: "req" },
      h("div", { class: "title" }, `${s.full_name || "—"} · ${s.period}`),
      h("div", { class: "meta" }, join(s.position, s.branch)),
      s.has_salary ? kv([[T("salaryBase"), money(s.base)],
        ...s.deductions.filter((d) => d.amount).map((d) => [`➖ ${names[d.key]}${d.count ? ` (${d.count})` : ""}`, money(d.amount)]),
        [`✅ ${T("finalSalary")}`, money(s.final)]]) : notice(T("noSalary")),
      s.has_salary ? h("div", { class: "card-actions wrap" }, act(T("sendToEmp"), "secondary",
        () => api("POST", `/finance/employees/${uid}/salary/send`), { confirm: T("sendToEmpQ", s.full_name || ""), ok: T("sent") })) : null),
      h("button", { class: "link-btn", type: "button", onclick: () => G().go("#/finance/salary") }, "‹ " + T("back")));
  }

  async function finAdvance(box) {
    const a = await api("GET", "/finance/advances");
    fill(box);
    if (!a.period) return add(box, emptyEl(T("advNone")));
    add(box, kpis([[T("period"), a.period], [T("payDate"), a.pay_date], [T("total"), money(a.total)], ["👥", a.items.length]]),
      h("div", { class: "stack" }, act(T("sendXlsx"), "", () => api("POST", "/finance/advances/send"), { ok: T("sent") })),
      h("p", { class: "hint", style: "margin-top:10px" }, T("cardHidden")));
    if (!a.items.length) return add(box, emptyEl());
    add(box, h("div", { class: "list" }, ...a.items.map((x) => h("div", { class: "row plain" },
      h("span", { class: "body" }, h("div", { class: "title" }, x.full_name || "—"),
        h("div", { class: "meta" }, join(x.branch, x.position, x.card))),
      h("span", { class: "num" }, money(x.amount))))));
  }

  // =====================================================================
  //                             DIREKTOR
  // =====================================================================
  P.meta.director = { icon: "📈", title: { uz: "Direktor paneli", ru: "Панель директора" },
                      hint: { uz: "Statistika, filiallar, jarimalar, hisobotlar", ru: "Статистика, филиалы, штрафы, отчёты" } };

  P.routes.director = async (parts) => {
    const tab = parts[0] || "stats";
    if (tab === "emp" && parts[1]) return dirEmployee(Number(parts[1]));
    const box = shell("director", "📈", [["stats", T("tStats")], ["branches", T("tBranches")], ["staff", T("tStaff")],
      ["fines", T("tFines")], ["fine", T("tFine")], ["reports", T("tReports")]], tab);
    const views = { stats: dirStats, branches: dirBranches, staff: dirStaff, fines: (b) => finesControl(b, "director", false),
                    fine: dirFine, reports: (b) => reportsView(b, "director") };
    await view(box, () => (views[tab] || dirStats)(box));
  };

  async function dirStats(box) {
    const s = await api("GET", "/director");
    const a = s.applications;
    fill(box, kpis([
      [T("kAppsTotal"), a.total], [T("kApps"), a.new, null, a.new ? "warn" : null], [T("kWeek"), a.week],
      [T("kMonth"), a.month], [T("kAccepted"), a.accepted], [T("kVacancies"), `${s.vacancies.active} / ${s.vacancies.total}`],
      [T("kEmployees"), s.employees], [T("kUniformNo"), s.uniform.no, null, s.uniform.no ? "off" : null],
      [T("kMgrReq"), s.manager_requests.new], [T("kUsers"), s.users],
    ]), h("div", { class: "notice ok", style: "margin-top:12px" },
      h("div", null, "📈 " + T("weekCmp", a.week, a.week_prev, a.week_acc, a.week_prev_acc)),
      h("div", null, "📆 " + T("monthCmp", a.month, a.month_prev, a.month_acc, a.month_prev_acc))));
    if (s.profile_roles.length) {
      add(box, h("div", { class: "list", style: "margin-top:12px" }, ...s.profile_roles.map((r) => h("div", { class: "row plain" },
        h("span", { class: "body" }, h("div", { class: "title" }, roleName(r.role))), h("span", { class: "num" }, String(r.cnt))))));
    }
  }

  async function dirBranches(box) {
    const d = await api("GET", "/director/branches");
    fill(box, h("h2", null, T("employeesByBranch")));
    if (!d.employees.length) add(box, emptyEl());
    d.employees.forEach((b) => add(box, card(b.name, [`👥 ${b.total} · 💊 ${b.pharmacists || 0} · 🏢 ${b.managers || 0}`,
      `👕 ✅ ${b.has_uniform || 0} · ❌ ${b.no_uniform || 0}`])));
    add(box, h("h2", null, T("ranking")));
    if (!d.ranking.length) return add(box, emptyEl());
    const medals = ["🥇", "🥈", "🥉"];
    add(box, h("div", { class: "list" }, ...d.ranking.map((r, i) => h("div", { class: "row plain" },
      h("span", { class: "ico", "aria-hidden": "true" }, medals[i] || `${i + 1}.`),
      h("span", { class: "body" }, h("div", { class: "title" }, r.name),
        h("div", { class: "meta" }, `📥 ${r.total} · ✅ ${r.accepted || 0} · 🆕 ${r.new_cnt || 0}`))))));
  }

  async function dirStaff(box) {
    const st = STATE.dstaff || (STATE.dstaff = { q: "" });
    const results = h("div");
    const run = async () => {
      skeleton(results, 2);
      try {
        const list = await api("GET", `/director/employees${qs({ q: st.q })}`);
        fill(results);
        empList(results, list, (e) => G().go(`#/director/emp/${e.user_id}`));
      } catch (e) { fill(results, notice(e.message)); }
    };
    fill(box, searchBar(st.q, (v) => { st.q = v; run(); }), results);
    await run();
  }

  async function dirEmployee(uid) {
    const box = page("#/director/staff", "👤");
    await view(box, async () => {
      const p = await api("GET", `/director/employees/${uid}`);
      G().mount(h("div", { class: "top" },
        h("button", { class: "mark", type: "button", "aria-label": T("back"), onclick: () => G().go("#/director/staff") }, "‹"),
        h("div", null, h("h1", null, p.full_name || "—"), h("div", { class: "sub" }, join(p.position, p.branch_name)))), box);
      fill(box, kv([["💼", p.position], ["🏢", p.branch_name], ["🏷", p.emp_status_label], ["📱", p.phone],
        ["🕒", p.work_hours], ["🛌", p.rest_day], ["🎓", p.education], ["💰", p.monthly_salary], ["⏳", p.since]]));
    });
  }

  async function dirFine(box) {
    const targets = await api("GET", "/director/fine-targets");
    const catSel = G().select([["", T("pick")], ...targets.map((t) => [t.key, t.label])]);
    const whoSel = G().select([["", T("pick")]]);
    const amount = h("input", { class: "field", inputmode: "numeric", placeholder: "100 000", maxlength: 15 });
    const reason = h("textarea", { class: "field", maxlength: 500 });
    let people = [];
    catSel.addEventListener("change", async () => {
      whoSel.replaceChildren(h("option", { value: "" }, T("pick")));
      if (!catSel.value) return;
      try {
        people = await api("GET", `/director/fine-targets/${catSel.value}`);
        people.forEach((p) => whoSel.append(h("option", { value: String(p.user_id) }, `${p.full_name || "—"} · ${p.branch}`)));
      } catch (e) { G().toast(e.message, true); }
    });
    fill(box, G().labeled(T("fineTarget"), catSel), G().labeled(T("fineWho"), whoSel),
      G().labeled(T("amount"), amount), G().labeled(T("reason"), reason),
      h("div", { class: "stack" }, act("💸 " + T("tFine").replace(/^\S+\s/, ""), "", async () => {
        const who = people.find((p) => String(p.user_id) === whoSel.value);
        if (!who) throw new Error(T("pick"));
        if (!(await G().ask(T("fineQ", who.full_name || "", amount.value)))) return null;
        const res = await api("POST", "/director/fines", { user_id: who.user_id, amount: amount.value, reason: reason.value });
        G().toast(T("fineSent"));
        amount.value = ""; reason.value = "";
        return res;
      })));
  }

  // =====================================================================
  //                              ADMIN
  // =====================================================================
  P.meta.admin = { icon: "👑", title: { uz: "Administrator", ru: "Администратор" },
                   hint: { uz: "Statistika, filiallar, ma'lumot yangilash, xodimlar", ru: "Статистика, филиалы, обновление данных, сотрудники" } };

  P.routes.admin = async (parts) => {
    const tab = parts[0] || "stats";
    STATE.ret = `#/admin/${tab}`;
    const box = shell("admin", "👑", [["stats", T("tStats")], ["branches", T("tBranches")], ["update", T("tUpdate")],
      ["staff", T("tStaff")]], tab);
    const views = { stats: admStats, branches: admBranches, update: admUpdate,
                    staff: (b) => hrStaff(b, null, { ret: "#/admin/staff" }) };
    await view(box, () => (views[tab] || admStats)(box));
  };

  async function admStats(box) {
    const s = await api("GET", "/admin");
    const a = s.applications;
    const r = s.roles || {};
    fill(box, kpis([
      [T("kUsers"), s.users], [T("kEmployees"), s.employees], [T("kBranches"), s.branches],
      [T("kVacancies"), `${s.vacancies.active} / ${s.vacancies.total}`], [T("kAppsTotal"), a.total],
      [T("kApps"), a.new, null, a.new ? "warn" : null], [T("kWeek"), a.week], [T("kAccepted"), a.accepted],
    ]), notice(T("updProgress", s.profile_update.done, s.profile_update.waiting), true),
    h("div", { class: "list" }, ...Object.entries(r).sort((x, y) => y[1] - x[1]).map(([role, n]) => h("div", { class: "row plain" },
      h("span", { class: "body" }, h("div", { class: "title" }, roleName(role))), h("span", { class: "num" }, String(n))))));
    if (s.top_hr.length) {
      add(box, h("h2", null, T("topHr")), h("div", { class: "list" }, ...s.top_hr.map((x) => h("div", { class: "row plain" },
        h("span", { class: "body" }, h("div", { class: "title" }, x.name || "—")), h("span", { class: "num" }, String(x.cnt))))));
    }
  }

  async function admBranches(box) {
    const list = await api("GET", "/admin/branches");
    fill(box);
    if (!list.length) return add(box, emptyEl());
    const refresh = () => view(box, () => admBranches(box));
    list.forEach((b) => add(box, card(b.name, [join(b.address, `👥 ${b.employees} ${T("employees")}`, b.has_location ? null : T("noLocation"))],
      [act(T("toggleReport"), "secondary", () => api("POST", `/admin/branches/${b.id}/dayoff-report`),
        { ok: (res) => (res.in_dayoff_report ? T("inReport") : T("notInReport")), after: refresh })],
      h("div", { class: "tags" }, h("span", { class: b.in_dayoff_report ? "badge" : "badge off" },
        b.in_dayoff_report ? T("inReport") : T("notInReport"))))));
  }

  async function admUpdate(box) {
    const info = await api("GET", "/admin/profile-update");
    const scopeSel = G().select([["all", `${T("updAll")} (${info.all})`], ["branch", T("updBranch")],
      ["one", T("updOne")], ["hr", `${T("updHr")} (${info.hr})`]], "all");
    const brSel = G().select(info.branches.map((b) => [String(b.id), `${b.name} (${b.count})`]));
    const brWrap = h("div", { class: "inline-form", hidden: true }, brSel);
    const empWrap = h("div", { class: "inline-form", hidden: true });
    let picked = null;
    const pickedLabel = h("div", { class: "notice ok", hidden: true });
    const results = h("div");
    empWrap.append(searchBar("", async (v) => {
      skeleton(results, 2);
      try {
        const list = await api("GET", `/hr/employees${qs({ q: v })}`);
        fill(results);
        empList(results, list, (e) => { picked = e; pickedLabel.textContent = `👤 ${e.full_name} · ${join(e.position, e.branch)}`; pickedLabel.hidden = false; fill(results); });
      } catch (e) { fill(results, notice(e.message)); }
    }), pickedLabel, results);
    const sync = () => { brWrap.hidden = scopeSel.value !== "branch"; empWrap.hidden = scopeSel.value !== "one"; };
    scopeSel.addEventListener("change", sync);
    fill(box, notice(T("updProgress", info.done, info.waiting), true), G().labeled(T("updScope"), scopeSel), brWrap, empWrap,
      h("div", { class: "stack" }, act("🔄 " + T("send"), "", async () => {
        const scope = scopeSel.value;
        const body = { scope };
        let label = scopeSel.options[scopeSel.selectedIndex].text;
        let count = scope === "all" ? info.all : scope === "hr" ? info.hr : 1;
        if (scope === "branch") {
          const b = info.branches.find((x) => String(x.id) === brSel.value);
          if (!b) throw new Error(T("pick"));
          body.branch_id = b.id; label = b.name; count = b.count;
        }
        if (scope === "one") {
          if (!picked) throw new Error(T("pickEmployee"));
          body.user_id = picked.user_id; label = picked.full_name;
        }
        if (!(await G().ask(T("updQ", label, count)))) return null;
        const res = await api("POST", "/admin/profile-update", body);
        G().toast(T("updSent", res.total));
        return res;
      })));
    sync();
  }

  // =====================================================================
  //                                IT
  // =====================================================================
  P.meta.it = { icon: "🖥", title: { uz: "IT xodim paneli", ru: "Панель IT" },
                hint: { uz: "Kadrlar harakati, ism va filial o'zgartirish", ru: "Движение кадров, смена имени и филиала" } };
  const IT = { branches: [] };

  P.routes.it = async (parts) => {
    const tab = parts[0] || "report";
    const box = shell("it", "🖥", [["report", T("tReport")], ["staff", T("tStaff")], ["names", T("tNames")]], tab);
    const views = { report: itReport, staff: itStaff, names: itNames };
    await view(box, () => (views[tab] || itReport)(box));
  };

  function itPeriod(title, p) {
    return [h("h2", null, `${title}: ${p.start} — ${p.end || "…"}`), kpis([
      [T("hired"), p.counts.hired], [T("left"), p.counts.left, null, p.counts.left ? "off" : null],
      [T("transferred"), p.counts.transferred], [T("nameChanged"), p.counts.name_changed],
      [T("trial"), p.trial], [T("learner"), p.learner]])];
  }
  async function itReport(box) {
    const r = await api("GET", "/it");
    IT.branches = r.branches;
    fill(box, ...itPeriod(T("curPeriod"), r.current), ...itPeriod(T("prevPeriod"), r.previous));
  }

  async function itStaff(box) {
    if (!IT.branches.length) IT.branches = (await api("GET", "/it")).branches;
    const sel = branchSelect(IT.branches, STATE.itBranch || (IT.branches[0] ? IT.branches[0].id : "0"), false, true);
    const results = h("div");
    const run = async () => {
      STATE.itBranch = sel.value;
      skeleton(results, 2);
      try {
        const list = await api("GET", `/it/employees${qs({ branch_id: sel.value || 0 })}`);
        fill(results);
        if (!list.length) return add(results, emptyEl());
        list.forEach((e) => {
          const refresh = () => run();
          const [renT, renF] = withReason(T("rename"), "secondary", T("newName"), T("rename"),
            (name) => api("POST", `/it/employees/${e.user_id}/rename`, { name }), { min: 3, sendCls: "primary", ok: T("saved"), after: refresh });
          const mvSel = G().select(IT.branches.filter((b) => b.id !== e.branch_id).map((b) => [String(b.id), b.name]));
          const mvForm = h("div", { class: "inline-form", hidden: true }, mvSel, act(T("moveBranch"), "", () =>
            api("POST", `/it/employees/${e.user_id}/branch`, { branch_id: Number(mvSel.value) }),
          { confirm: T("branchQ", mvSel.options[mvSel.selectedIndex] ? mvSel.options[mvSel.selectedIndex].text : ""), ok: T("saved"), after: refresh }));
          const mvT = h("button", { class: "btn secondary", type: "button", onclick: () => { mvForm.hidden = !mvForm.hidden; } }, T("moveBranch"));
          add(results, card(e.full_name || "—", [join(e.position, e.branch || T("noBranch"))], [renT, mvT], renF, mvForm));
        });
      } catch (err) { fill(results, notice(err.message)); }
    };
    sel.addEventListener("change", run);
    fill(box, sel, h("div", { style: "height:10px" }), results);
    await run();
  }

  async function itNames(box) {
    const list = await api("GET", "/it/name-changes");
    fill(box);
    if (!list.length) return add(box, emptyEl());
    add(box, h("div", { class: "list" }, ...list.map((e) => h("div", { class: "row plain" },
      h("span", { class: "body" }, h("div", { class: "title" }, `${e.old || "—"} → ${e.new || "—"}`),
        h("div", { class: "meta" }, dt(e.at)))))));
  }

  // =====================================================================
  //                              TEXNIK
  // =====================================================================
  P.meta.tech = { icon: "🔧", title: { uz: "Texnik xodim paneli", ru: "Панель техника" },
                  hint: { uz: "Topshiriqlar: qabul, boshlash, tugatish", ru: "Задачи: принять, начать, завершить" } };

  P.routes.tech = async (parts) => {
    const tab = parts[0] || "new";
    const home = await api("GET", "/tech");
    const c = home.counts;
    const tabs = [["new", T("tNew"), c.new], ["active", T("tActive"), c.active], ["done", T("tDone")]];
    if (home.is_admin) tabs.push(["cancelled", T("tCancelled")]);
    const box = shell("tech", "🔧", tabs, tab);
    await view(box, () => techList(box, tab, home.is_admin));
  };

  async function techList(box, bucket, isAdmin) {
    const list = await api("GET", `/tech/tasks${qs({ bucket })}`);
    const refresh = () => view(box, () => techList(box, bucket, isAdmin));
    fill(box);
    if (!list.length) return add(box, emptyEl());
    list.forEach((t) => add(box, techCard(t, isAdmin, refresh)));
  }

  function techCard(t, isAdmin, refresh) {
    const step = (name) => () => api("POST", `/tech/tasks/${t.id}/${name}`);
    const common = { after: refresh, refresh, ok: T("done") };
    const actions = [];
    const extras = [];
    if (t.status === "assigned") {
      actions.push(act(T("accept"), "", step("accept"), common), act(T("tomorrow"), "secondary", step("tomorrow"), common),
        act(T("start"), "secondary", step("start"), common));
    } else if (t.mine && (t.status === "accepted" || t.status === "tomorrow")) {
      actions.push(act(T("start"), "", step("start"), common));
    } else if (t.mine && t.status === "in_progress") {
      const cost = h("input", { class: "field", inputmode: "numeric", maxlength: 15, placeholder: T("costPh") });
      extras.push(h("div", { class: "inline-form" }, cost, h("p", { class: "hint", style: "margin:0" }, T("resultBot")),
        act(T("finish"), "", () => api("POST", `/tech/tasks/${t.id}/finish`, { cost: cost.value.trim() || null }),
          { ...common, confirm: T("finishQ", t.id) })));
    }
    if (isAdmin && t.status === "done") {
      let stars = 5;
      const review = h("textarea", { class: "field", maxlength: 1000, placeholder: T("reviewPh") });
      const starBtns = [1, 2, 3, 4, 5].map((n) => h("button", { class: "opt" + (n === stars ? " selected" : ""), type: "button",
        onclick: () => { stars = n; starBtns.forEach((b, i) => b.classList.toggle("selected", i + 1 === n)); } }, "⭐".repeat(1) + n));
      extras.push(h("div", { class: "inline-form" }, h("div", { class: "stars" }, ...starBtns), review,
        act(T("rate"), "", () => api("POST", `/tech/tasks/${t.id}/rate`, { stars, review: review.value.trim() || null }),
          common)));
    }
    const metas = [
      join(t.branch, t.category, t.kind), t.details ? `📝 ${t.details}` : null,
      join(t.deadline ? `⏰ ${T("deadline")}: ${t.deadline}` : null, t.manager ? `👤 ${t.manager}` : null),
      t.tech && (isAdmin || !t.mine) ? `🔧 ${T("tech")}: ${t.tech}` : null,
      t.cost ? `💸 ${T("cost")}: ${money(t.cost)}` : null,
      isAdmin && t.rating ? `⭐ ${"⭐".repeat(t.rating - 1)} (${t.rating}/5)${t.review ? ` — ${t.review}` : ""}` : null,
      t.cancel_reason ? `🚫 ${t.cancel_reason}` : null,
      t.has_media ? T("mediaBot") : null,
    ];
    return card(`#${t.id}${t.urgent ? " · " + T("urgent") : ""}`, metas, actions,
      h("div", { class: "tags" }, h("span", { class: t.status === "assigned" ? "badge warn" : "badge" }, t.status_label)), ...extras);
  }
})();
