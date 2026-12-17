/* Gulnora Farm — Telegram Mini App.
 *
 * Bot bilan parallel ishlaydi: anketa qoralamasi umumiy (botda boshlab, shu yerda
 * tugatish mumkin va aksincha), rahbar amallari bot bilan bir xil servisdan o'tadi.
 * Hamma ma'lumot /api/v1/app/* dan; kirish — Telegram imzolagan initData.
 * DOM faqat textContent orqali quriladi (innerHTML yo'q) — foydalanuvchi matni xavfsiz.
 */
(() => {
  "use strict";

  const tg = window.Telegram && window.Telegram.WebApp;
  const inTelegram = !!(tg && tg.initData);
  const API = "/api/v1/app";
  const root = document.getElementById("app");
  // SVG ikonlar (icons.js); u yuklanmagan bo'lsa ham ilova ishlayveradi
  const GFI = window.GFIcons || { icon: () => document.createTextNode(""), strip: (x) => String(x || ""),
                                   tintOf: () => null, slot: () => document.createTextNode("") };
  const toastEl = document.getElementById("toast");

  let ME = null;
  let LANG = "uz";
  const FORM = { name: null, state: null, editing: false };
  const MGR = { branchId: null, home: null, employees: null, finePick: null };

  // ---------------- MATNLAR (uz / ru) ----------------
  const TEXT = {
    uz: {
      loading: "Yuklanmoqda…", retry: "Qayta urinish", back: "Orqaga", next: "Keyingi",
      save: "Saqlash", send: "Yuborish", skip: "O'tkazib yuborish", done: "Tayyor",
      other: "Boshqa (o'zim yozaman)", restart: "Boshidan boshlash",
      restartQ: "Anketa boshidan boshlansinmi? Hozirgi javoblar o'chadi.",
      openInTg: "Ilovani Telegram ichida oching", openInTgHint: "Bot menyusidagi «📱 Ilova» tugmasini bosing.",
      sections: "Bo'limlar", apply: "Ishga ariza topshirish", applyHint: "Gulnora Farmda ishlash uchun",
      staffReg: "Gulnora Farm xodimi", staffRegHint: "Allaqachon ishlayotgan bo'lsangiz — ro'yxatdan o'ting",
      staffUpdate: "Ma'lumotlarimni yangilash", staffUpdateHint: "Profil ma'lumotlaringiz",
      manager: "Filial rahbari paneli", managerHint: "Dam olish rejasi, xodimlar, so'rovlar",
      vacancies: "Vakansiyalar", vacanciesHint: "Bo'sh ish o'rinlari",
      draft: "Saqlangan: {0}/{1}", needUpdate: "Admin ma'lumotlaringizni yangilashni so'radi. Iltimos, «Ma'lumotlarimni yangilash» bo'limini to'ldiring.",
      step: "{0}-savol / {1}", answered: "{0} ta javob berildi",
      summary: "Javoblaringizni tekshiring", summaryHint: "O'zgartirish uchun qatorni bosing.",
      missing: "javob yo'q", sendApply: "Arizani yuborish", sendStaff: "HR ga yuborish",
      sendUpdate: "Ma'lumotlarni yangilash",
      sentApply: "Arizangiz qabul qilindi!", sentApplyHint: "HR bo'limi ko'rib chiqib, siz bilan bog'lanadi. Botga ham xabar yuborildi.",
      sentStaff: "So'rovingiz HR ga yuborildi!", sentStaffHint: "Tasdiqlangach botda xodim menyusi ochiladi.",
      sentUpdate: "Ma'lumotlaringiz yangilandi!", sentUpdateHint: "Rahmat! Endi botdan avvalgidek foydalanishingiz mumkin.",
      home: "Bosh sahifa", upload: "Rasm yuklash", uploadDoc: "Rasm yoki PDF yuklash",
      uploading: "Yuklanmoqda…", uploaded: "{0} ta fayl yuklandi", addMore: "Yana bitta (orqa tomoni)",
      reupload: "🔄 Qaytadan yuklash", tooBig: "Fayl juda katta (maks. 8 MB).",
      badFormat: "Bu formatdagi faylni o'qib bo'lmadi. JPG/PNG rasm yoki PDF yuboring (iPhone'da: «Eng mos» format).",
      chooseBranch: "Filialni tanlang", noVacancies: "Hozircha faol vakansiyalar yo'q.",
      applyFor: "Ariza topshirish",
      // Bosh sahifa
      goodMorning: "Xayrli tong,", goodDay: "Xayrli kun,", goodEvening: "Xayrli kech,",
      todayTitle: "Bugun nima qilish kerak", allGood: "Hammasi joyida ✨",
      allGoodHint: "Hozircha sizni kutayotgan ish yo'q.", mySections: "Bo'limlarim",
      todo_plans: "Dam olish rejasini tasdiqlang", todo_dayoff: "Dam olish kuni so'rovlari",
      todo_probation: "Ishga kelganini tasdiqlang", todo_rate: "Bajarilgan ishni baholang",
      todo_staff_regs: "Yangi xodim so'rovlari", todo_hr_requests: "Xodimlar murojaatlari",
      todo_manager_requests: "Filial rahbarlari so'rovlari", todo_apps: "Yangi ish arizalari",
      todo_prob_awaiting: "Ishga chiqishi kutilmoqda", todo_fines_pending: "Ijro kutayotgan jarimalar",
      todo_tech_new: "Yangi texnik topshiriqlar", todo_tech_active: "Jarayondagi texnik ishlar",
      todo_it_events: "Yangi/bo'shagan xodimni dasturlarga kiriting",
      todo_update: "Ma'lumotlaringizni yangilang", todo_draft_apply: "Arizani oxiriga yetkazing",
      todo_draft_staff_reg: "Ro'yxatdan o'tishni tugating",
      todo_interview: "HR bo'limi savollariga javob bering", todo_ai_strong: "🔥 Kuchli nomzodlar (AI)",
      todo_my_interview: "Suhbat taklifiga javob bering", todo_my_salary: "Oylik taklifiga javob bering",
      todo_advance: "Avans so'roviga javob bering", todo_birthday_today: "Bugun tug'ilgan kun — tabriklang",
      myApps: "Mening arizalarim", myAppsHint: "Holat, suhbat va oylik kelishuvi",
      myEmpty: "Sizda hali arizalar yo'q", myEmptyHint: "«Vakansiyalar» bo'limidan o'zingizga mosini tanlang.",
      myIv: "📅 Suhbatga taklif", myIvYes: "✅ Kelaman", myIvOther: "🔄 Boshqa vaqt",
      myIvOtherPh: "Qulay sana va vaqt, masalan: 15-dekabr, 14:00 dan keyin",
      myIvConfirmed: "Kelishingizni tasdiqladingiz — kutamiz!", myIvAsked: "Boshqa vaqt so'radingiz — HR siz bilan bog'lanadi.",
      mySal: "💰 Oylik", mySalOffer: "HR taklif qilmoqda: {0}", mySalYes: "✅ Roziman", mySalOther: "✏️ Boshqa summa",
      mySalOtherPh: "Masalan: 5 000 000 so'm", mySalAgreed: "Kelishildi: {0}", mySalWait: "Taklifingiz HR da ko'rilmoqda: {0}",
      mySalConfirm: "{0} oylikka rozimisiz?", mySent: "Yuborildi ✅",
      myAi: "HR bo'limi bir necha qisqa savol yubordi", myAiGo: "Javob berish",
      langSwitch: "Русский", langChanged: "Til o'zgartirildi",
      ivTile: "HR bo'limi savollari", ivTileOpen: "Bir necha qisqa savol — javob bering", ivTileDone: "Javoblaringiz HR ga yuborildi",
      ivAfterApply: "HR bo'limi sizga bir nechta qisqa savol yubordi — hozir javob bersangiz, arizangiz tezroq ko'rib chiqiladi.",
      ivGo: "💬 Savollarga javob berish",
      // Rahbar menyusi
      mPlans: "Dam olish rejasi", mPlansHint: "Kim keladi, kim dam oladi",
      mRequests: "So'rovlar", mRequestsHint: "Dam kuni almashtirish, ishga chiqish",
      mTech: "Texnik nosozlik", mTechHint: "Buzilgan narsani xabar qiling",
      mMyReq: "Mening so'rovlarim", mMyReqHint: "Holati va bajarilgan ishga baho",
      mVacancy: "Xodim kerak", mVacancyHint: "HR dan yangi xodim so'rash",
      mVacs: "Vakansiyalarim", mVacsHint: "Ochilgan e'lonlar, yopish",
      mApps: "Arizalar", mAppsHint: "Filialga kelgan nomzodlar",
      mEmployees: "Xodimlar", mEmployeesHint: "Filial jamoasi",
      mFine: "Jarima", mFineHint: "Xodimga jarima yozish",
      mMessage: "HR ga xabar", mMessageHint: "HR bo'limiga yozish",
      changeBranch: "🔁 Boshqa filial",
      // 🔧 Texnik nosozlik
      techHint: "HR tasdiqlagach topshiriq texnik xodimga boradi. Holatini «Mening so'rovlarim» bo'limida kuzatasiz.",
      techCategory: "Nima buzildi?", techPickCategory: "Avval nima buzilganini tanlang.",
      techPriority: "Qanchalik shoshilinch?", techDeadline: "Qachongacha tuzatilsin?",
      deadlineOwn: "Yoki o'zingiz yozing (15-dekabrgacha)",
      techDetails: "Nima bo'ldi? (qisqacha)", techDetailsPh: "Masalan: kassa yonidagi konditsioner suv oqizyapti",
      techPhotoLbl: "Rasm (ixtiyoriy, lekin juda foydali)", techPhoto: "📷 Rasm qo'shish", photoRemove: "O'chirish",
      techSent: "Nosozlik HR ga yuborildi ✅",
      // 📨 Mening so'rovlarim
      kindTech: "Texnik nosozlik", kindVacancy: "Xodim kerak", noMyReq: "Siz hali so'rov yubormagansiz.",
      noMyReqHint: "Nosozlik yoki yangi xodim kerak bo'lsa — shu yerdan yuboring.",
      stage0: "HR ko'rib chiqmoqda", stage1: "Texnik xodimga yuborildi", stage2: "Ishlanmoqda",
      stage3: "Bajarildi — baholang", stage4: "Baholandi", stageClosed: "Yopildi",
      techBy: "Texnik", deadlineLbl: "Muddat", hrComment: "HR izohi", needed: "Kerak: {0} nafar",
      rateTitle: "Ish qanday bajarildi?", ratePh: "Fikringiz (ixtiyoriy)", rateBtn: "⭐ Baholash",
      ratePick: "Yulduzchani tanlang (1–5).", rated: "Rahmat! Baho qo'yildi ✅",
      // 📢 Vakansiyalarim
      noMyVac: "Sizning so'rovingiz bo'yicha ochilgan vakansiya yo'q.",
      noMyVacHint: "«Xodim kerak» so'rovini HR qabul qilsa, vakansiya shu yerda chiqadi.",
      finishVac: "✅ Xodim topildi — yopish", finishVacQ: "«{0}» vakansiyasi yopilsinmi? Kanaldagi e'lon «yakunlandi» deb belgilanadi.",
      vacClosed: "Vakansiya yopildi ✅",
      // 📥 Arizalar
      appsNote: "Arizalarni HR ko'rib chiqadi — bu yerda filialingizga kim ariza berganini ko'rasiz.",
      noApps: "Filialga hali ariza kelmagan.", stNew: "Yangi", stInterview: "Suhbat", stAccepted: "Qabul",
      stRejected: "Rad",
      // 💬 HR ga xabar
      msgHint: "Xabaringiz HR bo'limiga filial nomi bilan boradi. Javob bot orqali keladi.",
      msgLbl: "Xabaringiz", msgPh: "HR bo'limiga nima demoqchisiz?", msgSent: "Xabar HR ga yuborildi ✅",
      // Xodim menyusi
      eProfile: "Profilim", eProfileHint: "Shaxsiy ma'lumotlarim", eFines: "Jarimalarim",
      eFinesHint: "Shu va o'tgan oy", eRequests: "So'rovlarim", eRequestsHint: "Yuborganlarim holati",
      eHr: "HR ga murojaat", eHrHint: "Ish vaqti, maosh, filial, boshqa", eDayoff: "Dam olish kuni",
      eDayoffHint: "Dam olish kunini almashtirish", eAdvance: "Avans", eAdvanceHint: "Shu oy avans so'rovi",
      eSettings: "Sozlamalar", eSettingsHint: "Verifiks va ish vaqti eslatmalari",
      setVerifix: "📲 Verifiks eslatmasi",
      setVerifixHint: "Ish boshlanishidan 5 daqiqa oldin va keyin «Verifiksdan kirish qiling», ish oxirida «chiqish qiling» xabari",
      setWork: "⏰ Ish vaqti xabari", setWorkHint: "«Ish vaqtingiz boshlandi / tugadi» xabari",
      setNote: "Eslatmalar botga keladi. O'zingizga qulay bo'lsa — yoqing, kerak bo'lmasa — o'chiring.",
      setOn: "✅ Yoqildi", setOff: "🔕 O'chirildi",
      today: "Bugun", tomorrow: "Ertaga", confirmed: "Tasdiqlangan", pending: "Tasdiqlanmagan",
      locked: "Yopilgan", comes: "keladi", notComes: "kelmaydi", restDay: "Doimiy dam kuni: {0}",
      tapToToggle: "Xodimni bosing: 🟢 keladi ⇄ 🔴 kelmaydi", confirmPlan: "Rejani tasdiqlash",
      mismatchQ: "Doimiy jadvaldan farq bor:\n{0}\n\nBu ataylab qilingan bo'lsa, tasdiqlaymizmi?",
      differs: "jadvaldan farqli", noPlans: "Bugun va ertaga uchun reja hali yo'q. So'rov har kuni 17:00 da keladi.",
      planConfirmed: "Reja tasdiqlandi ✅",
      dayoffReq: "Dam olish kunini almashtirish", probation: "Ishga chiqishi kutilmoqda",
      approve: "Tasdiqlash", reject: "Rad etish", arrived: "Ishga keldi", notArrived: "Kelmadi",
      noRequests: "Hozircha kutayotgan so'rov yo'q.", noEmployees: "Filialda xodim yo'q.",
      docsToBot: "Hujjatlarni botga yuborish", docsSent: "Hujjatlar bot chatingizga yuborildi ✅ ({0} ta fayl)",
      docsFailed: "Hujjatni ko'rsatib bo'lmadi — bot chatingizdagi xabarga qarang ⚠️",
      position: "Lavozim", count: "Nechta xodim kerak", gender: "Kim kerak", shift: "Smena",
      experience: "Tajriba", details: "Qo'shimcha izoh (ixtiyoriy)", sendToHr: "HR ga yuborish",
      vacancySent: "So'rov HR ga yuborildi ✅",
      fineEmployee: "Xodim", amount: "Summa (so'm)", reason: "Sabab", fineQ: "{0} ga {1} so'm jarima yozilsinmi?",
      fineSent: "Jarima yozildi ✅", pickEmployee: "Xodimni tanlang", fineBtn: "💸 Jarima yozish",
      approved: "Tasdiqlandi ✅", rejected: "Rad etildi", marked: "Belgilandi",
      error: "Xatolik yuz berdi", netError: "Internet aloqasini tekshiring",
      forbidden: "Bu bo'limga ruxsat yo'q",
      employee: "Mening kabinetim", employeeHint: "Profil, jarimalar, so'rovlar, HR ga murojaat",
      noFines: "Jarima yo'q 🎉", thisMonth: "Shu oy", prevMonth: "O'tgan oy",
      reqHours: "Ish vaqtini o'zgartirish", reqRaise: "Maosh oshirish", reqTransfer: "Boshqa filialga ko'chish",
      reqOther: "Boshqa masalada", reqHoursQ: "Qaysi vaqtda ishlamoqchisiz? (masalan 09:00 - 18:00)",
      reqRaiseQ: "Qancha maosh so'raysiz?", reqOtherQ: "Murojaatingizni yozing", reqTransferTo: "Qaysi filialga?",
      reqSent: "So'rov HR ga yuborildi ✅", newRestDay: "Yangi dam olish kuni",
    },
    ru: {
      loading: "Загрузка…", retry: "Повторить", back: "Назад", next: "Далее",
      save: "Сохранить", send: "Отправить", skip: "Пропустить", done: "Готово",
      other: "Другое (напишу сам)", restart: "Начать заново",
      restartQ: "Начать анкету заново? Текущие ответы будут удалены.",
      openInTg: "Откройте приложение в Telegram", openInTgHint: "Нажмите кнопку «📱 Ilova» в меню бота.",
      sections: "Разделы", apply: "Подать заявку на работу", applyHint: "Чтобы работать в Gulnora Farm",
      staffReg: "Сотрудник Gulnora Farm", staffRegHint: "Если вы уже работаете — зарегистрируйтесь",
      staffUpdate: "Обновить мои данные", staffUpdateHint: "Данные вашего профиля",
      manager: "Панель руководителя", managerHint: "Выходные, сотрудники, запросы",
      vacancies: "Вакансии", vacanciesHint: "Открытые вакансии",
      draft: "Сохранено: {0}/{1}", needUpdate: "Администратор попросил обновить данные. Заполните раздел «Обновить мои данные».",
      step: "Вопрос {0} / {1}", answered: "Отвечено: {0}",
      summary: "Проверьте ответы", summaryHint: "Нажмите на строку, чтобы изменить.",
      missing: "нет ответа", sendApply: "Отправить заявку", sendStaff: "Отправить в HR",
      sendUpdate: "Обновить данные",
      sentApply: "Заявка принята!", sentApplyHint: "HR рассмотрит её и свяжется с вами. Сообщение также отправлено в бот.",
      sentStaff: "Запрос отправлен в HR!", sentStaffHint: "После подтверждения в боте откроется меню сотрудника.",
      sentUpdate: "Данные обновлены!", sentUpdateHint: "Спасибо! Можете пользоваться ботом как раньше.",
      home: "Главная", upload: "Загрузить фото", uploadDoc: "Загрузить фото или PDF",
      uploading: "Загрузка…", uploaded: "Загружено файлов: {0}", addMore: "Ещё одно (обратная сторона)",
      reupload: "🔄 Загрузить заново", tooBig: "Файл слишком большой (макс. 8 МБ).",
      badFormat: "Не удалось прочитать файл. Отправьте фото JPG/PNG или PDF (на iPhone: формат «Наиболее совместимый»).",
      chooseBranch: "Выберите филиал", noVacancies: "Открытых вакансий пока нет.",
      applyFor: "Подать заявку",
      goodMorning: "Доброе утро,", goodDay: "Добрый день,", goodEvening: "Добрый вечер,",
      todayTitle: "Что нужно сделать сегодня", allGood: "Всё в порядке ✨",
      allGoodHint: "Сейчас вас ничего не ждёт.", mySections: "Мои разделы",
      todo_plans: "Подтвердите план выходных", todo_dayoff: "Запросы на смену выходного",
      todo_probation: "Подтвердите выход на работу", todo_rate: "Оцените выполненную работу",
      todo_staff_regs: "Новые заявки сотрудников", todo_hr_requests: "Обращения сотрудников",
      todo_manager_requests: "Запросы руководителей филиалов", todo_apps: "Новые анкеты",
      todo_prob_awaiting: "Ожидается выход на работу", todo_fines_pending: "Штрафы ждут исполнения",
      todo_tech_new: "Новые технические задачи", todo_tech_active: "Технические работы в процессе",
      todo_it_events: "Внесите нового/уволенного сотрудника в программы",
      todo_update: "Обновите свои данные", todo_draft_apply: "Завершите анкету",
      todo_draft_staff_reg: "Завершите регистрацию",
      todo_interview: "Ответьте на вопросы отдела кадров", todo_ai_strong: "🔥 Сильные кандидаты (AI)",
      todo_my_interview: "Ответьте на приглашение на собеседование", todo_my_salary: "Ответьте на предложение по зарплате",
      todo_advance: "Ответьте на запрос аванса", todo_birthday_today: "Сегодня день рождения — поздравьте",
      myApps: "Мои заявки", myAppsHint: "Статус, собеседование и зарплата",
      myEmpty: "У вас пока нет заявок", myEmptyHint: "Выберите подходящую в разделе «Вакансии».",
      myIv: "📅 Приглашение на собеседование", myIvYes: "✅ Приду", myIvOther: "🔄 Другое время",
      myIvOtherPh: "Удобные дата и время, например: 15 декабря после 14:00",
      myIvConfirmed: "Вы подтвердили участие — ждём вас!", myIvAsked: "Вы попросили другое время — отдел кадров свяжется с вами.",
      mySal: "💰 Зарплата", mySalOffer: "Предложение отдела кадров: {0}", mySalYes: "✅ Согласен(на)", mySalOther: "✏️ Другая сумма",
      mySalOtherPh: "Например: 5 000 000 сум", mySalAgreed: "Согласовано: {0}", mySalWait: "Ваше предложение рассматривается: {0}",
      mySalConfirm: "Согласны на зарплату {0}?", mySent: "Отправлено ✅",
      myAi: "Отдел кадров прислал несколько коротких вопросов", myAiGo: "Ответить",
      langSwitch: "O'zbekcha", langChanged: "Язык изменён",
      ivTile: "Вопросы отдела кадров", ivTileOpen: "Несколько коротких вопросов — ответьте", ivTileDone: "Ответы переданы в отдел кадров",
      ivAfterApply: "Отдел кадров прислал вам несколько коротких вопросов — ответьте сейчас, и анкету рассмотрят быстрее.",
      ivGo: "💬 Ответить на вопросы",
      mPlans: "План выходных", mPlansHint: "Кто выходит, кто отдыхает",
      mRequests: "Запросы", mRequestsHint: "Смена выходного, выход на работу",
      mTech: "Техническая неисправность", mTechHint: "Сообщите, что сломалось",
      mMyReq: "Мои запросы", mMyReqHint: "Статус и оценка работы",
      mVacancy: "Нужен сотрудник", mVacancyHint: "Запросить сотрудника у HR",
      mVacs: "Мои вакансии", mVacsHint: "Открытые объявления, закрытие",
      mApps: "Анкеты", mAppsHint: "Кандидаты в филиал",
      mEmployees: "Сотрудники", mEmployeesHint: "Команда филиала",
      mFine: "Штраф", mFineHint: "Оштрафовать сотрудника",
      mMessage: "Сообщение в HR", mMessageHint: "Написать в отдел HR",
      changeBranch: "🔁 Другой филиал",
      techHint: "После подтверждения HR задача уйдёт техническому сотруднику. Статус — в разделе «Мои запросы».",
      techCategory: "Что сломалось?", techPickCategory: "Сначала выберите, что сломалось.",
      techPriority: "Насколько срочно?", techDeadline: "К какому сроку исправить?",
      deadlineOwn: "Или свой срок (до 15 декабря)",
      techDetails: "Что случилось? (кратко)", techDetailsPh: "Например: кондиционер у кассы протекает",
      techPhotoLbl: "Фото (необязательно, но очень полезно)", techPhoto: "📷 Добавить фото", photoRemove: "Удалить",
      techSent: "Неисправность отправлена в HR ✅",
      kindTech: "Техническая неисправность", kindVacancy: "Нужен сотрудник", noMyReq: "Вы ещё не отправляли запросов.",
      noMyReqHint: "Если что-то сломалось или нужен сотрудник — отправьте отсюда.",
      stage0: "HR рассматривает", stage1: "Отправлено технику", stage2: "В работе",
      stage3: "Выполнено — оцените", stage4: "Оценено", stageClosed: "Закрыт",
      techBy: "Техник", deadlineLbl: "Срок", hrComment: "Комментарий HR", needed: "Нужно: {0} чел.",
      rateTitle: "Как выполнена работа?", ratePh: "Ваш отзыв (необязательно)", rateBtn: "⭐ Оценить",
      ratePick: "Выберите звёзды (1–5).", rated: "Спасибо! Оценка поставлена ✅",
      noMyVac: "По вашим запросам вакансий нет.",
      noMyVacHint: "Когда HR примет запрос «Нужен сотрудник», вакансия появится здесь.",
      finishVac: "✅ Сотрудник найден — закрыть", finishVacQ: "Закрыть вакансию «{0}»? Объявление в канале будет отмечено как закрытое.",
      vacClosed: "Вакансия закрыта ✅",
      appsNote: "Анкеты рассматривает HR — здесь вы видите, кто подал заявку в ваш филиал.",
      noApps: "В филиал ещё не поступали анкеты.", stNew: "Новые", stInterview: "Собесед.", stAccepted: "Приняты",
      stRejected: "Отказ",
      msgHint: "Сообщение уйдёт в HR с названием филиала. Ответ придёт в бот.",
      msgLbl: "Ваше сообщение", msgPh: "Что вы хотите сообщить HR?", msgSent: "Сообщение отправлено в HR ✅",
      eProfile: "Мой профиль", eProfileHint: "Мои личные данные", eFines: "Мои штрафы",
      eFinesHint: "Этот и прошлый месяц", eRequests: "Мои запросы", eRequestsHint: "Статус отправленных",
      eHr: "Обращение в HR", eHrHint: "Время, зарплата, филиал, другое", eDayoff: "Выходной день",
      eDayoffHint: "Сменить выходной день", eAdvance: "Аванс", eAdvanceHint: "Запрос аванса за месяц",
      eSettings: "Настройки", eSettingsHint: "Напоминания Verifix и рабочего времени",
      setVerifix: "📲 Напоминание Verifix",
      setVerifixHint: "За 5 минут до и после начала работы — «отметьте вход в Verifix», в конце дня — «отметьте выход»",
      setWork: "⏰ Рабочее время", setWorkHint: "Сообщение «рабочий день начался / закончился»",
      setNote: "Напоминания приходят в бот. Включите, если удобно, или выключите, если не нужны.",
      setOn: "✅ Включено", setOff: "🔕 Выключено",
      today: "Сегодня", tomorrow: "Завтра", confirmed: "Подтверждено", pending: "Не подтверждено",
      locked: "Закрыто", comes: "придёт", notComes: "не придёт", restDay: "Постоянный выходной: {0}",
      tapToToggle: "Нажмите на сотрудника: 🟢 придёт ⇄ 🔴 не придёт", confirmPlan: "Подтвердить план",
      mismatchQ: "Есть отличия от графика:\n{0}\n\nЕсли это намеренно — подтвердить?",
      differs: "отличается от графика", noPlans: "Плана на сегодня и завтра пока нет. Запрос приходит каждый день в 17:00.",
      planConfirmed: "План подтверждён ✅",
      dayoffReq: "Смена выходного дня", probation: "Ожидается выход на работу",
      approve: "Подтвердить", reject: "Отклонить", arrived: "Вышел на работу", notArrived: "Не вышел",
      noRequests: "Ожидающих запросов нет.", noEmployees: "В филиале нет сотрудников.",
      docsToBot: "Отправить документы в бот", docsSent: "Документы отправлены в чат бота ✅ (файлов: {0})",
      docsFailed: "Не удалось показать документы — смотрите сообщение в чате бота ⚠️",
      position: "Должность", count: "Сколько сотрудников нужно", gender: "Кто нужен", shift: "Смена",
      experience: "Опыт", details: "Комментарий (необязательно)", sendToHr: "Отправить в HR",
      vacancySent: "Запрос отправлен в HR ✅",
      fineEmployee: "Сотрудник", amount: "Сумма (сум)", reason: "Причина", fineQ: "Оштрафовать {0} на {1} сум?",
      fineSent: "Штраф записан ✅", pickEmployee: "Выберите сотрудника", fineBtn: "💸 Выписать штраф",
      approved: "Подтверждено ✅", rejected: "Отклонено", marked: "Отмечено",
      error: "Произошла ошибка", netError: "Проверьте подключение к интернету",
      forbidden: "Нет доступа к этому разделу",
      employee: "Мой кабинет", employeeHint: "Профиль, штрафы, запросы, обращение в HR",
      noFines: "Штрафов нет 🎉", thisMonth: "Этот месяц", prevMonth: "Прошлый месяц",
      reqHours: "Смена рабочего времени", reqRaise: "Повышение зарплаты", reqTransfer: "Перевод в другой филиал",
      reqOther: "Другой вопрос", reqHoursQ: "В какое время хотите работать? (например 09:00 - 18:00)",
      reqRaiseQ: "Какую зарплату просите?", reqOtherQ: "Напишите обращение", reqTransferTo: "В какой филиал?",
      reqSent: "Запрос отправлен в HR ✅", newRestDay: "Новый выходной день",
    },
  };
  const t = (key, ...args) => {
    let s = (TEXT[LANG] && TEXT[LANG][key]) || TEXT.uz[key] || key;
    args.forEach((a, i) => { s = s.replace(`{${i}}`, a); });
    return s;
  };

  // ---------------- DOM YORDAMCHILARI ----------------
  function h(tag, props, ...kids) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === "class") el.className = v;
      else if (k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2), v);
      else if (k === "value") el.value = v;
      else el.setAttribute(k, v === true ? "" : String(v));
    }
    for (const c of kids.flat()) {
      if (c === null || c === undefined || c === false) continue;
      el.append(c instanceof Node ? c : document.createTextNode(String(c)));
    }
    return el;
  }
  // replaceChildren(null) «null» matnini qo'shib qo'yadi — bo'sh qismlar tashlanadi
  const mount = (...nodes) => {
    root.replaceChildren(...nodes.filter((n) => n !== null && n !== undefined && n !== false));
    window.scrollTo(0, 0);
  };

  let toastTimer = null;
  function toast(msg, isErr) {
    toastEl.textContent = msg;
    toastEl.className = "toast" + (isErr ? " err" : "");
    toastEl.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { toastEl.hidden = true; }, 3200);
    haptic(isErr ? "error" : "success");
  }
  function haptic(kind) {
    try {
      if (!tg || !tg.HapticFeedback) return;
      if (kind === "light") tg.HapticFeedback.impactOccurred("light");
      else tg.HapticFeedback.notificationOccurred(kind);
    } catch (_) { /* eski klient */ }
  }
  function ask(question) {
    return new Promise((resolve) => {
      const q = GFI.strip(question);
      if (inTelegram && tg.showConfirm) tg.showConfirm(q, (ok) => resolve(!!ok));
      else resolve(window.confirm(q));
    });
  }

  // ---------------- API ----------------
  class ApiError extends Error {
    constructor(message, code, status, details) {
      super(message); this.code = code; this.status = status; this.details = details || {};
    }
  }
  // GET javoblari qisqa muddat keshda: orqaga qaytish va bo'limlar orasida yurish bir
  // zumda; bir vaqtdagi bir xil so'rovlar bitta tarmoq so'roviga birlashadi. Har qanday
  // o'zgartirish (POST/PUT/DELETE) keshni butunlay tozalaydi — eski ma'lumot qolmaydi.
  const CACHE_MS = 15000;
  const cache = new Map();
  const clone = (x) => (x === null || typeof x !== "object" ? x
    : (window.structuredClone ? window.structuredClone(x) : JSON.parse(JSON.stringify(x))));
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  function clearCache() { cache.clear(); }
  async function api(method, path, body, opts = {}) {
    if (method === "GET" && !opts.fresh) {
      const hit = cache.get(path);
      if (hit && Date.now() - hit.at < CACHE_MS) return hit.promise.then(clone);
      const promise = request(method, path, body);
      cache.set(path, { at: Date.now(), promise });
      promise.catch(() => cache.delete(path));
      return promise.then(clone);
    }
    // O'zgartirishdan oldin ham, keyin ham tozalanadi: shu orada boshlangan GET eski
    // ma'lumotni keshga yozib qo'ymasin
    clearCache();
    return request(method, path, body).finally(clearCache);
  }
  async function request(method, path, body, attempt = 0) {
    let res;
    const ctl = window.AbortController ? new AbortController() : null;
    // Osilib qolgan tarmoq — cheksiz aylanuvchi o'rniga aniq xato (yuklashlarga ko'proq vaqt)
    const timer = ctl ? setTimeout(() => ctl.abort(), method === "GET" ? 25000 : 90000) : null;
    try {
      res = await fetch(API + path, {
        method,
        headers: { "Authorization": "tma " + (tg ? tg.initData : ""),
                   "Content-Type": "application/json" },
        body: body === undefined ? undefined : JSON.stringify(body),
        signal: ctl ? ctl.signal : undefined,
      });
    } catch (_) {
      // Mobil tarmoq bir zum uzilsa — o'qish so'rovi bir marta jim qayta yuboriladi
      if (method === "GET" && attempt < 1) { await sleep(700); return request(method, path, body, attempt + 1); }
      throw new ApiError(t("netError"), "network", 0);
    } finally {
      if (timer) clearTimeout(timer);
    }
    if (method !== "GET") MGR.homeAt = 0;   // o'zgartirishdan keyin hisoblar yangilansin
    let json = {};
    try { json = await res.json(); } catch (_) { /* bo'sh javob */ }
    if (!res.ok || !json.success) {
      const e = json.error || {};
      throw new ApiError(e.message || t("error"), e.code || "error", res.status, e.details);
    }
    return json.data;
  }
  api.clear = clearCache;
  const qs = () => (MGR.branchId ? `?branch_id=${MGR.branchId}` : "");

  // ---------------- TELEGRAM TUGMALARI ----------------
  // Telegram ichida — pastki MainButton; tashqarida (brauzer) — #mainbar dagi tugma.
  const mainbar = document.getElementById("mainbar");
  let mainHandler = null;
  let fallbackMain = null;
  let mainBusy = false;
  function setMain(text, fn) {
    hideMain();
    const run = async () => {
      if (mainBusy) return;
      mainBusy = true;
      if (inTelegram) tg.MainButton.showProgress(false);
      if (fallbackMain) fallbackMain.disabled = true;
      try { await fn(); } finally {
        mainBusy = false;
        if (inTelegram) tg.MainButton.hideProgress();
        if (fallbackMain) fallbackMain.disabled = false;
      }
    };
    if (inTelegram) {
      mainHandler = run;
      tg.MainButton.setText(GFI.strip(text));
      tg.MainButton.onClick(mainHandler);
      tg.MainButton.enable();
      tg.MainButton.show();
    } else if (mainbar) {
      fallbackMain = h("button", { class: "btn", type: "button", onclick: run }, text);
      mainbar.replaceChildren(fallbackMain);
      mainbar.hidden = false;
    }
  }
  function hideMain() {
    if (inTelegram) {
      if (mainHandler) tg.MainButton.offClick(mainHandler);
      tg.MainButton.hideProgress();
      tg.MainButton.hide();
    }
    if (mainbar) { mainbar.replaceChildren(); mainbar.hidden = true; }
    mainHandler = null;
    fallbackMain = null;
  }
  let backTarget = null;
  function onBack() { if (backTarget) go(backTarget); }
  function setBack(target) {
    backTarget = target;
    if (!inTelegram) return;
    if (target) tg.BackButton.show(); else tg.BackButton.hide();
  }

  // ---------------- YO'NALTIRISH ----------------
  const go = (hash) => {
    if (location.hash === hash) render(); else location.hash = hash;
  };
  window.addEventListener("hashchange", () => render());

  async function render() {
    hideMain();
    const parts = (location.hash.replace(/^#\/?/, "") || "").split("/").filter(Boolean);
    try {
      if (!parts.length) return await renderHome();
      if (parts[0] === "form") return await renderForm(parts[1], parts[2]);
      if (parts[0] === "vacancies") return await renderVacancies();
      if (parts[0] === "apply") return await applyVacancy(Number(parts[1]) || 0);
      if (parts[0] === "manager") return await renderManager(parts[1]);
      if (parts[0] === "employee") return await renderEmployee(parts[1]);
      if (parts[0] === "my") return await renderMyApps();
      // 3-bosqich panellari (miniapp/panels.js): #/hr, #/finance, #/director ...
      const panel = window.GFPanels && window.GFPanels.routes[parts[0]];
      if (panel) { if (!ME) await loadMe(); return await panel(parts.slice(1)); }
      return go("#/");
    } catch (e) {
      renderError(e);
    }
  }

  function loadingView(rows = 4) {
    mount(h("div", null, ...Array.from({ length: rows }, () => h("div", { class: "skeleton" }))));
  }
  function renderError(e) {
    const perm = e && (e.status === 401 || e.status === 403);
    mount(h("div", { class: "center-state" },
      h("div", { class: "big" }, perm ? "🔒" : "⚠️"),
      h("h3", null, perm ? (e.message || t("forbidden")) : t("error")),
      perm ? null : h("div", null, e && e.message ? e.message : ""),
      h("button", { class: "btn secondary", type: "button",
                    onclick: () => (perm ? go("#/") : render()) },
        perm ? t("home") : t("retry"))));
    setBack(location.hash && location.hash !== "#/" ? "#/" : null);
  }

  // ---------------- BOSH SAHIFA ----------------
  async function loadMe() {
    ME = await api("GET", "/me");
    LANG = ME.lang === "ru" ? "ru" : "uz";
    document.documentElement.lang = LANG;
    return ME;
  }

  // ---------------- DIZAYN BLOKLARI (panels.js ham ishlatadi) ----------------
  const TONES = 8;
  const chev = () => h("span", { class: "chev", "aria-hidden": "true" }, GFI.icon("chevronRight"));
  const join = (...parts) => parts.filter((x) => x !== null && x !== undefined && x !== "").join(" · ");
  /** "📊 Umumiy" -> ["📊", "Umumiy"]; boshida emoji bo'lmasa — ["", matn]. */
  function splitIcon(label) {
    const s = String(label || "");
    const m = /^(\S+)\s+(.+)$/.exec(s);
    if (m && !/[\p{L}\p{N}]/u.test(m[1])) return [m[1], m[2]];
    return ["", s];
  }
  /** Bo'lim plitkalari. items: [{icon, title, hint, count, note, href | onclick, tone}].
   *  Toq sonli bo'lsa oxirgisi to'liq kenglikda — panjara chiroyli yopiladi. */
  function tiles(items) {
    const list = items.filter(Boolean);
    return h("div", { class: "tiles" }, ...list.map((it, i) => {
      const wide = it.wide || (list.length % 2 === 1 && i === list.length - 1);
      const tone = (it.tone !== undefined && it.tone !== null ? it.tone : i) % TONES + 1;
      const tint = it.tone === undefined || it.tone === null ? GFI.tintOf(it.icon) : null;
      const n = Number(it.count) || 0;
      const hasNote = !n && it.note !== undefined && it.note !== null && it.note !== "";
      return h("button", { class: `tile tone-${tone}` + (wide ? " wide" : ""), type: "button",
                           style: tint ? `--tone:${tint}` : null,
                           "aria-label": n ? `${it.title}: ${n}` : it.title,
                           onclick: it.onclick || (() => go(it.href)) },
        h("span", { class: "ic", "aria-hidden": "true" }, it.icon || "•"),
        h("span", { class: "tx" }, h("span", { class: "tt" }, it.title),
          it.hint ? h("span", { class: "th" }, it.hint) : null),
        n ? h("span", { class: "cnt" }, n > 99 ? "99+" : String(n)) : null,
        hasNote ? h("span", { class: "note" }, String(it.note)) : null);
    }));
  }
  /** Ichki sahifa sarlavhasi: ‹ orqaga · ikon · nom · qisqa izoh. Telegram BackButton ham ulanadi. */
  function pageHead(back, icon, title, sub) {
    setBack(back);
    return h("div", { class: "phead" },
      back ? h("button", { class: "back-btn", type: "button", "aria-label": t("back"), onclick: () => go(back) },
        GFI.icon("chevronLeft"), h("span", null, t("back"))) : null,
      icon ? h("span", { class: "phead-ic", "aria-hidden": "true" }, icon) : null,
      h("div", { class: "phead-tx" }, h("h1", null, title || ""), sub ? h("div", { class: "sub" }, sub) : null));
  }
  function emptyState(icon, text, hint) {
    return h("div", { class: "empty" }, h("span", { class: "big", "aria-hidden": "true" }, icon || "🗂"),
      h("div", { class: "empty-t" }, text), hint ? h("div", { class: "empty-h" }, hint) : null);
  }
  function hintBox(text, icon) {
    return h("div", { class: "page-hint" }, h("span", { "aria-hidden": "true" }, icon || "💡"), h("span", null, text));
  }
  /** Sarlavhali guruh (label emas: ichidagi tugmalarga bosish o'tib ketmasin). */
  function group(label, ...controls) {
    return h("div", { class: "grp" }, h("div", { class: "grp-label" }, label), ...controls);
  }
  /** Bitta tanlovli chiplar. options: [[value, label]]. */
  function chips(options, current, onPick) {
    const btns = [];
    for (const [value, label] of options) {
      const on = current !== null && current !== undefined && String(value) === String(current);
      const b = h("button", { class: "chip-opt" + (on ? " selected" : ""), type: "button", role: "radio",
                              "aria-checked": on ? "true" : "false" }, label);
      b.addEventListener("click", () => {
        btns.forEach((x) => { x.classList.toggle("selected", x === b); x.setAttribute("aria-checked", x === b ? "true" : "false"); });
        haptic("light");
        onPick(value);
      });
      btns.push(b);
    }
    return h("div", { class: "chips-pick", role: "radiogroup" }, ...btns);
  }
  /** Yoqish/o'chirish kaliti. {el, input} qaytaradi. */
  function toggleSwitch(label, hint, checked) {
    const input = h("input", { type: "checkbox", role: "switch" });
    input.checked = !!checked;
    const el = h("label", { class: "switch" },
      h("span", { class: "sw-tx" }, h("span", null, label), hint ? h("span", { class: "sw-h" }, hint) : null), input);
    return { el, input };
  }
  /** Matn maydoni + belgi hisoblagichi. */
  function textArea(max, placeholder) {
    const ta = h("textarea", { class: "field", maxlength: max, placeholder });
    const counter = h("div", { class: "counter" }, `0 / ${max}`);
    ta.addEventListener("input", () => { counter.textContent = `${ta.value.length} / ${max}`; });
    const reset = () => { ta.value = ""; counter.textContent = `0 / ${max}`; };
    return { ta, counter, reset };
  }

  // ---------------- BOSH SAHIFA ----------------
  const TODO_ICONS = {
    plans: "🛌", dayoff: "🔄", probation: "🧪", rate: "⭐", staff_regs: "🧾", hr_requests: "📨",
    manager_requests: "🏢", apps: "📥", prob_awaiting: "⏳", fines_pending: "💸", tech_new: "🆕",
    tech_active: "🔧", update: "🔄", draft_apply: "📝", draft_staff_reg: "🪪",
    interview: "💬", ai_strong: "🔥", my_interview: "📅", my_salary: "💰", advance: "💵", birthday_today: "🎂",
  };
  const initials = (name) => (name || "GF").split(/\s+/).filter(Boolean).slice(0, 2)
    .map((w) => Array.from(w)[0]).join("").toUpperCase();
  function greeting() {
    const hour = new Date(Date.now() + 5 * 3600 * 1000).getUTCHours();   // Toshkent vaqti
    return hour < 11 ? t("goodMorning") : hour < 18 ? t("goodDay") : t("goodEvening");
  }

  async function switchLang(ev) {
    const next = LANG === "ru" ? "uz" : "ru";
    ev.currentTarget.disabled = true;
    try {
      await api("PUT", "/me/lang", { lang: next });
      LANG = next;
      toast(t("langChanged"));
      render();
    } catch (e) { toast(e.message, true); ev.currentTarget.disabled = false; }
  }

  // ---------------- 📄 MENING ARIZALARIM (nomzod) ----------------
  const APP_TONE = { new: "muted", interview: "warn", waiting: "warn", accepted: "ok", rejected: "off" };

  async function renderMyApps() {
    loadingView(3);
    if (!ME) await loadMe();
    const apps = await api("GET", "/my/applications");
    const head = pageHead("#/", "📄", t("myApps"), t("myAppsHint"));
    if (!apps.length) {
      return mount(head, emptyState("🗂", t("myEmpty"), t("myEmptyHint")),
        h("button", { class: "btn", type: "button", style: "margin-top:16px", onclick: () => go("#/vacancies") },
          "💼 " + t("vacancies")));
    }
    mount(head, ...apps.map(myAppCard));
  }

  /** Bir martalik amal tugmasi: bosilganda bloklanadi, xatoda qayta yoqiladi. */
  function myAct(label, cls, fn) {
    return h("button", { class: "btn " + (cls || ""), type: "button", onclick: async (ev) => {
      const el = ev.currentTarget;
      el.disabled = true;
      try {
        if ((await fn()) === false) { el.disabled = false; return; }
        toast(t("mySent"));
        renderMyApps();
      } catch (e) {
        toast(e.message, true);
        if (e.status === 409 || e.status === 404) renderMyApps(); else el.disabled = false;
      }
    } }, label);
  }

  /** Matn yozib yuboriladigan ichki forma (boshqa vaqt / boshqa summa). */
  function inlineAsk(holder, placeholder, max, send) {
    const input = h("input", { class: "field", type: "text", maxlength: max, placeholder, enterkeyhint: "send" });
    const submit = myAct(t("send"), "", async () => {
      const v = input.value.trim();
      if (v.length < 2) { input.focus(); return false; }
      await send(v);
    });
    input.addEventListener("keydown", (e) => { if (e.key === "Enter") submit.click(); });
    holder.replaceChildren(h("div", { class: "inline-ask" }, input, submit));
    input.focus();
  }

  function myAppCard(a) {
    const blocks = [];
    if (a.ai_open) {
      blocks.push(h("div", { class: "my-blk" }, h("div", { class: "meta" }, "💬 " + t("myAi")),
        h("div", { class: "card-actions" }, h("button", { class: "btn", type: "button", onclick: () => go("#/interview") }, t("myAiGo")))));
    }
    const iv = a.interview;
    if (iv) {
      const holder = h("div");
      const when = [iv.date, iv.time].filter(Boolean).join(" · ");
      const state = iv.status === "confirmed" ? t("myIvConfirmed") : iv.status === "reschedule" ? t("myIvAsked") : null;
      blocks.push(h("div", { class: "my-blk" },
        h("div", { class: "my-blk-t" }, t("myIv")),
        when ? h("div", { class: "meta" }, "🗓 " + when) : null,
        iv.location ? h("div", { class: "meta" }, "📍 " + iv.location) : null,
        iv.comment ? h("div", { class: "meta note-text" }, iv.comment) : null,
        iv.attendance_label && iv.attendance ? h("div", { class: "meta" }, iv.attendance_label) : null,
        state ? h("div", { class: "meta my-state" + (iv.status === "reschedule" ? " wait" : "") }, state) : null,
        // Javobni o'zgartirish mumkin: tanlanmagan variant tugmasi qoladi
        iv.can_respond ? h("div", { class: "card-actions" },
          iv.status !== "confirmed" ? myAct(t("myIvYes"), iv.status === "reschedule" ? "secondary" : "",
            () => api("POST", `/my/interviews/${iv.id}/confirm`)) : null,
          iv.status !== "reschedule" ? h("button", { class: "btn secondary", type: "button", onclick: () => inlineAsk(holder, t("myIvOtherPh"), 300,
            (v) => api("POST", `/my/interviews/${iv.id}/reschedule`, { value: v })) }, t("myIvOther")) : null) : null,
        holder));
    }
    const sal = a.salary || {};
    if (sal.state && sal.state !== "none") {
      const holder = h("div");
      const line = sal.state === "agreed" ? t("mySalAgreed", sal.amount)
        : sal.state === "hr_offered" ? t("mySalOffer", sal.amount) : t("mySalWait", sal.amount);
      blocks.push(h("div", { class: "my-blk" },
        h("div", { class: "my-blk-t" }, t("mySal")),
        h("div", { class: "meta" + (sal.state === "agreed" ? " my-state" : "") }, line),
        sal.can_answer ? h("div", { class: "card-actions" },
          myAct(t("mySalYes"), "", async () => {
            if (!(await ask(t("mySalConfirm", sal.amount)))) return false;
            await api("POST", `/my/applications/${a.id}/salary/agree`);
          }),
          h("button", { class: "btn secondary", type: "button", onclick: () => inlineAsk(holder, t("mySalOtherPh"), 100,
            (v) => api("POST", `/my/applications/${a.id}/salary/counter`, { value: v })) }, t("mySalOther"))) : null,
        holder));
    }
    return h("div", { class: "req my-app" },
      h("div", { class: "req-head" },
        h("div", null, h("div", { class: "title" }, a.title || "—"),
          h("div", { class: "meta" }, join(a.branch, "#" + a.id, (a.created_at || "").slice(0, 10)))),
        h("span", { class: "badge " + (APP_TONE[a.status] || "muted") }, a.status_label || a.status)),
      ...blocks);
  }

  async function renderHome() {
    setBack(null);
    loadingView(3);
    // Hisoblagichlar muhim emas — xato bo'lsa bosh sahifa baribir ochiladi
    const [, badges] = await Promise.all([loadMe(), api("GET", "/badges").catch(() => ({}))]);
    const d = ME.drafts || {};
    const s = new Set(ME.sections);
    const meta = (window.GFPanels && window.GFPanels.meta) || {};
    const total = (name) => (badges[name] && badges[name].total) || 0;
    const draftHint = (f, fallback) => (d[f] ? t("draft", d[f].done, d[f].total) : fallback);

    // Bo'limlar: avval ish panellari, keyin shaxsiy kabinet va anketalar
    const items = [];
    if (s.has("manager")) items.push({ icon: "🏢", title: t("manager"), hint: t("managerHint"), href: "#/manager", count: total("manager") });
    for (const name of ME.sections) {
      const m = meta[name];
      if (m) items.push({ icon: m.icon, title: m.title[LANG] || m.title.uz, hint: (m.hint || {})[LANG] || (m.hint || {}).uz,
                          href: "#/" + name, count: total(name) });
    }
    if (s.has("employee")) items.push({ icon: "👤", title: t("employee"), hint: t("employeeHint"), href: "#/employee", count: total("employee") });
    if (s.has("staff_update")) {
      items.push({ icon: "🔄", title: t("staffUpdate"), hint: draftHint("staff_update", t("staffUpdateHint")),
                   href: "#/form/staff_update", count: ME.needs_update ? 1 : 0 });
    }
    if (s.has("apply")) items.push({ icon: "📝", title: t("apply"), hint: draftHint("apply", t("applyHint")), href: "#/form/apply" });
    if (ME.interview && ME.interview.status !== "expired") {
      items.unshift({ icon: "💬", title: t("ivTile"), hint: ME.interview.open ? t("ivTileOpen") : t("ivTileDone"),
                      href: "#/interview", count: ME.interview.open ? 1 : 0 });
    }
    if (s.has("staff_reg")) items.push({ icon: "🪪", title: t("staffReg"), hint: draftHint("staff_reg", t("staffRegHint")), href: "#/form/staff_reg" });
    if (ME.has_applied) {
      const mine = ((badges.me || {}).items || []).filter((i) => i.key.startsWith("my_"))
        .reduce((n, i) => n + i.count, 0);
      items.push({ icon: "📄", title: t("myApps"), hint: t("myAppsHint"), href: "#/my", count: mine });
    }
    items.push({ icon: "💼", title: t("vacancies"), hint: t("vacanciesHint"), href: "#/vacancies" });

    // «Bugun nima qilish kerak» — barcha bo'limlardagi kutayotgan ishlar bitta ro'yxatda
    const todo = [];
    if (ME.needs_update) todo.push({ key: "update", count: "!", href: "#/form/staff_update" });
    for (const sec of Object.values(badges)) todo.push(...(sec.items || []));
    for (const f of ["apply", "staff_reg"]) {
      if (d[f] && s.has(f)) todo.push({ key: "draft_" + f, count: `${d[f].done}/${d[f].total}`, href: `#/form/${f}` });
    }
    let todoBlock = [];
    if (todo.length) {
      todoBlock = [h("h2", null, t("todayTitle")), h("div", { class: "list todo" }, ...todo.map((it) =>
        h("button", { class: "row", type: "button", onclick: () => go(it.href) },
          h("span", { class: "ico", "aria-hidden": "true" }, TODO_ICONS[it.key] || "📌"),
          h("span", { class: "body" }, h("div", { class: "title" }, t("todo_" + it.key))),
          h("span", { class: "count" }, String(it.count)),
          chev())))];
    } else if (Object.keys(badges).length) {
      todoBlock = [h("div", { class: "allgood" }, h("span", { class: "big", "aria-hidden": "true" }, "☕"),
        h("div", null, h("b", null, t("allGood")), h("div", { class: "meta" }, t("allGoodHint"))))];
    }

    const chipsRow = [ME.role_title, ME.branch].filter(Boolean);
    mount(
      h("section", { class: "hero" },
        h("div", { class: "hero-row" },
          h("div", { class: "avatar", "aria-hidden": "true" }, initials(ME.name)),
          h("div", { class: "hero-tx" }, h("div", { class: "hello" }, greeting()), h("h1", null, ME.name || "Gulnora Farm")),
          h("button", { class: "lang-btn", type: "button", onclick: switchLang }, "🌐 " + t("langSwitch"))),
        chipsRow.length ? h("div", { class: "hero-chips" }, ...chipsRow.map((x) => h("span", { class: "chip" }, x))) : null),
      s.has("search") && window.GFX ? window.GFX.homeSearch() : null,
      ME.needs_update ? h("div", { class: "notice", style: "margin-top:14px" }, t("needUpdate")) : null,
      ...todoBlock,
      h("h2", null, t("mySections")),
      tiles(items));
  }

  // ---------------- ANKETA ----------------
  const FORM_TITLES = { apply: "apply", staff_reg: "staffReg", staff_update: "staffUpdate" };
  const toIsoDate = (v) => (/^\d{2}\.\d{2}\.\d{4}$/.test(v || "") ? v.split(".").reverse().join("-") : "");
  const fromIsoDate = (v) => (/^\d{4}-\d{2}-\d{2}$/.test(v || "") ? v.split("-").reverse().join(".") : v);

  function activeSteps() { return FORM.state.steps.filter((s) => s.active); }

  async function renderForm(form, stepKey) {
    if (!FORM_TITLES[form]) return go("#/");
    if (FORM.name !== form || !FORM.state) {
      loadingView(4);
      if (!ME) await loadMe();
      FORM.name = form;
      FORM.state = await api("GET", `/forms/${form}`);
    }
    if (stepKey === "summary" || (!stepKey && FORM.state.complete)) return renderSummary();
    const key = stepKey || FORM.state.next_step;
    const step = FORM.state.steps.find((s) => s.key === key && s.active);
    if (!step) return renderSummary();
    renderStep(step);
  }

  function prevStepHash(step) {
    const act = activeSteps();
    const i = act.findIndex((s) => s.key === step.key);
    if (FORM.editing) return `#/form/${FORM.name}/summary`;
    return i > 0 ? `#/form/${FORM.name}/${act[i - 1].key}` : "#/";
  }

  async function submitAnswer(step, value) {
    const st = await api("POST", `/forms/${FORM.name}/answer`, { step: step.key, value });
    afterUpdate(st);
  }
  function afterUpdate(st) {
    FORM.state = st;
    haptic("light");
    if (FORM.editing || st.complete) { FORM.editing = false; return go(`#/form/${FORM.name}/summary`); }
    go(`#/form/${FORM.name}/${st.next_step}`);
  }

  function stepHeader(step) {
    const act = activeSteps();
    const idx = act.findIndex((s) => s.key === step.key) + 1;
    const pct = Math.round((FORM.state.progress.done / Math.max(FORM.state.progress.total, 1)) * 100);
    return [
      h("div", { class: "progress", role: "progressbar", "aria-valuenow": pct, "aria-valuemin": 0, "aria-valuemax": 100 },
        h("i", { style: `width:${pct}%` })),
      h("div", { class: "progress-label" }, h("span", null, t(FORM_TITLES[FORM.name])),
        h("span", null, t("step", idx, act.length))),
      h("label", { class: "question", for: "answer" }, step.label),
      step.hint ? h("p", { class: "hint" }, step.hint) : null,
    ];
  }

  function currentValue(step) {
    const v = FORM.state.values || {};
    if (step.key === "extra") return v.extra_info || "";
    if (step.key === "work_hours") return (v.work_hours || "").split(" · ").pop();
    if (step.key === "branch") return FORM.state.answers.branch || "";
    return v[step.key] == null ? "" : String(v[step.key]);
  }

  function optionsFor(step) {
    const v = FORM.state.values || {};
    if (step.kind === "district") return (step.options_by.city[v.city] || []);
    if (step.kind === "position_extra") return (step.options_by.position[v.position] || []);
    if (step.kind === "hours") return (step.options_by.shift[v.shift] || []);
    return step.options || [];
  }

  function renderStep(step) {
    setBack(prevStepHash(step));
    const err = h("div", { class: "error-text", role: "alert" });
    const fail = (e) => { err.textContent = e.message; haptic("error"); };
    const send = async (value) => {
      err.textContent = "";
      try { await submitAnswer(step, value); } catch (e) { fail(e); }
    };
    const cur = currentValue(step);
    const body = [];

    if (["text", "date", "phone"].includes(step.kind)) {
      const long = ["reason", "extra", "address"].includes(step.key);
      const input = long
        ? h("textarea", { id: "answer", class: "field", maxlength: 500 })
        : h("input", {
          id: "answer", class: "field", maxlength: 200, autocomplete: "off",
          type: step.kind === "date" ? "date" : step.kind === "phone" ? "tel" : "text",
          inputmode: step.kind === "phone" ? "tel" : null,
          max: step.kind === "date" ? new Date().toISOString().slice(0, 10) : null,
          placeholder: step.kind === "phone" ? "+998901234567" : (step.hint || ""),
        });
      input.value = step.kind === "date" ? toIsoDate(cur) : (cur || (step.kind === "phone" ? "+998" : ""));
      body.push(input);
      setMain(t("next"), () => send(step.kind === "date" ? fromIsoDate(input.value) : input.value));
      setTimeout(() => input.focus(), 50);
    } else if (["choice", "role", "position", "position_extra", "branch"].includes(step.kind)) {
      const opts = optionsFor(step);
      body.push(h("div", { class: "options" }, ...opts.map((o) => {
        const label = typeof o === "object" ? o.name : o;
        const value = typeof o === "object" ? String(o.id) : o;
        return h("button", { class: "opt" + (label === cur ? " selected" : ""), type: "button",
                             onclick: () => send(value) }, label);
      })));
    } else if (["city", "district", "hours"].includes(step.kind)) {
      const opts = optionsFor(step);
      const input = h("input", { id: "answer", class: "field", maxlength: 120, autocomplete: "off",
                                 placeholder: step.hint || t("other") });
      input.value = opts.includes(cur) ? "" : cur;
      body.push(h("div", { class: "options" }, ...opts.map((o) =>
        h("button", { class: "opt" + (o === cur ? " selected" : ""), type: "button", onclick: () => send(o) }, o))));
      body.push(h("p", { class: "hint", style: "margin-top:14px" }, t("other")), input);
      setMain(t("next"), () => send(input.value));
    } else if (["photo", "file", "files"].includes(step.kind)) {
      body.push(...uploadControl(step, err));
    }
    body.push(err);

    const extra = h("div", { class: "stack" });
    if (FORM.state.progress.done > 0 && !FORM.editing) {
      extra.append(h("button", { class: "link-btn", type: "button", onclick: () => go(`#/form/${FORM.name}/summary`) },
        t("answered", FORM.state.progress.done)));
    }
    mount(...stepHeader(step), ...body, extra);
  }

  function uploadControl(step, err) {
    const isPhoto = step.kind === "photo";
    const out = [];
    const answers = FORM.state.answers || {};
    const count = step.key === "passport" ? parseInt((answers.passport || "").replace(/\D/g, "") || "0", 10)
      : (answers[step.key] === "✅" ? 1 : 0);
    const input = h("input", { type: "file", accept: isPhoto ? "image/*" : "image/*,application/pdf" });
    const label = h("div", null, count === 1 && step.key === "passport" ? t("addMore") : (isPhoto ? t("upload") : t("uploadDoc")));
    const box = h("label", { class: "upload" }, h("span", { class: "big", "aria-hidden": "true" }, isPhoto ? "📷" : "📎"), label, input);
    input.addEventListener("change", async () => {
      const file = input.files && input.files[0];
      if (!file) return;
      label.textContent = t("uploading");
      err.textContent = "";
      try {
        const payload = await filePayload(file);
        const st = await api("POST", `/forms/${FORM.name}/upload`, { step: step.key, ...payload });
        if (step.key === "passport" && st.next_step === "passport") {
          FORM.state = st;          // 1-rasm: shu savolda qolamiz (orqa tomoni / Tayyor)
          return renderForm(FORM.name, "passport");
        }
        afterUpdate(st);
      } catch (e) {
        err.textContent = e.message;
        label.textContent = isPhoto ? t("upload") : t("uploadDoc");
        haptic("error");
      }
    });
    out.push(box);
    if (count) out.push(h("div", { class: "files" }, h("span", { class: "file-chip" }, "✅ " + t("uploaded", count))));
    const actions = h("div", { class: "stack" });
    if (step.key === "passport" && count === 1) {
      actions.append(h("button", { class: "btn secondary", type: "button",
        onclick: async () => { try { await submitAnswer(step, "done"); } catch (e) { err.textContent = e.message; } } }, t("done")));
    }
    if (step.key === "passport" && count) {
      // Noto'g'ri rasm yuklangan bo'lsa — ikkala tomonni qaytadan yuklash
      actions.append(h("button", { class: "btn danger", type: "button", onclick: async () => {
        try {
          FORM.state = await api("POST", `/forms/${FORM.name}/answer`, { step: "passport", value: "reset" });
          renderForm(FORM.name, "passport");
        } catch (e) { err.textContent = e.message; }
      } }, t("reupload")));
    }
    if (!step.required) {
      actions.append(h("button", { class: "btn secondary", type: "button",
        onclick: async () => { try { await submitAnswer(step, null); } catch (e) { err.textContent = e.message; } } }, t("skip")));
    }
    out.push(actions);
    return out;
  }

  const MAX_BYTES = 8 * 1024 * 1024;
  const SENDABLE = ["image/jpeg", "image/png", "image/webp", "application/pdf"];
  async function filePayload(file) {
    if (file.type.startsWith("image/")) {
      try {
        // Rasm 1600px gacha kichraytirilib JPEG qilinadi (HEIC ham shu yerda o'giriladi)
        const blob = await compressImage(file, 1600, 0.85);
        if (blob.size > MAX_BYTES) throw new Error(t("tooBig"));
        return { mime: "image/jpeg", filename: "photo.jpg", data: await toBase64(blob) };
      } catch (e) {
        if (e && e.message === t("tooBig")) throw e;
        /* brauzer o'qiy olmadi — asl fayl yuborilsa server tekshiradi */
      }
    }
    if (!SENDABLE.includes(file.type)) throw new Error(t("badFormat"));
    if (file.size > MAX_BYTES) throw new Error(t("tooBig"));
    return { mime: file.type, filename: file.name || "file", data: await toBase64(file) };
  }
  function compressImage(file, maxSide, quality) {
    return new Promise((resolve, reject) => {
      const url = URL.createObjectURL(file);
      const img = new Image();
      img.onload = () => {
        const scale = Math.min(1, maxSide / Math.max(img.width, img.height));
        const c = document.createElement("canvas");
        c.width = Math.round(img.width * scale);
        c.height = Math.round(img.height * scale);
        c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
        URL.revokeObjectURL(url);
        c.toBlob((b) => (b ? resolve(b) : reject(new Error("toBlob"))), "image/jpeg", quality);
      };
      img.onerror = () => { URL.revokeObjectURL(url); reject(new Error("decode")); };
      img.src = url;
    });
  }
  function toBase64(blob) {
    return new Promise((resolve, reject) => {
      const r = new FileReader();
      r.onload = () => resolve(String(r.result).split(",")[1] || "");
      r.onerror = () => reject(r.error);
      r.readAsDataURL(blob);
    });
  }

  function renderSummary() {
    FORM.editing = false;
    setBack("#/");
    const st = FORM.state;
    const rows = activeSteps().map((s) => {
      const val = st.answers[s.key];
      const empty = s.required && !s.done;
      return h("button", { class: "row plain", type: "button",
                           onclick: () => { FORM.editing = true; go(`#/form/${FORM.name}/${s.key}`); } },
        h("span", { class: "body" }, h("div", { class: "k" }, s.label),
          h("div", { class: "v" + (empty ? " empty" : "") }, empty ? t("missing") : (val || "—"))),
        chev());
    });
    const restart = h("button", { class: "btn danger", type: "button", onclick: async () => {
      if (!(await ask(t("restartQ")))) return;
      try {
        FORM.state = await api("POST", `/forms/${FORM.name}/restart`);
        go(`#/form/${FORM.name}/${FORM.state.next_step}`);
      } catch (e) { toast(e.message, true); }
    } }, t("restart"));
    mount(
      h("div", { class: "progress" }, h("i", { style: `width:${Math.round(st.progress.done / Math.max(st.progress.total, 1) * 100)}%` })),
      h("div", { class: "progress-label" }, h("span", null, t(FORM_TITLES[FORM.name])),
        h("span", null, `${st.progress.done}/${st.progress.total}`)),
      h("p", { class: "question" }, t("summary")),
      h("p", { class: "hint" }, t("summaryHint")),
      h("div", { class: "list summary" }, ...rows),
      h("div", { class: "stack" }, restart));
    if (!st.complete) {
      setMain(t("next"), () => go(`#/form/${FORM.name}/${st.next_step}`));
      return;
    }
    const label = FORM.name === "apply" ? t("sendApply") : FORM.name === "staff_update" ? t("sendUpdate") : t("sendStaff");
    setMain(label, async () => {
      try {
        const result = await api("POST", `/forms/${FORM.name}/submit`);
        const form = FORM.name;
        FORM.name = null; FORM.state = null;
        renderSent(form, result);
      } catch (e) {
        if (e.code === "incomplete") {
          FORM.state = await api("GET", `/forms/${FORM.name}`);
          return renderSummary();
        }
        toast(e.message, true);
      }
    });
  }

  function renderSent(form, result) {
    hideMain();
    setBack(null);
    haptic("success");
    const [title, hint] = form === "apply" ? [t("sentApply"), t("sentApplyHint")]
      : form === "staff_update" ? [t("sentUpdate"), t("sentUpdateHint")] : [t("sentStaff"), t("sentStaffHint")];
    const iv = form === "apply" && result && result.interview_id;
    mount(h("div", { class: "center-state" }, h("div", { class: "big" }, "✅"), h("h3", null, title),
      h("div", null, hint),
      iv ? h("div", { class: "notice ok", style: "margin-top:16px;text-align:left" }, t("ivAfterApply")) : null,
      iv ? h("button", { class: "btn", type: "button", onclick: () => go("#/interview") }, t("ivGo")) : null,
      h("button", { class: "btn secondary", type: "button", onclick: () => go("#/") }, t("home"))));
  }

  // ---------------- VAKANSIYALAR ----------------
  async function renderVacancies() {
    setBack("#/");
    loadingView(3);
    if (!ME) await loadMe();
    const list = await api("GET", "/vacancies");
    const canApply = ME.sections.includes("apply");
    if (!list.length) return mount(pageHead("#/", "💼", t("vacancies"), t("vacanciesHint")), emptyState("💼", t("noVacancies")));
    mount(pageHead("#/", "💼", t("vacancies"), t("vacanciesHint")), ...list.map((v) => h("div", { class: "req" },
      h("div", { class: "title" }, v.title),
      h("div", { class: "meta" }, [v.branch, v.salary, v.work_time].filter(Boolean).join(" · ")),
      v.requirements ? h("div", { class: "meta" }, v.requirements) : null,
      canApply ? h("div", { class: "card-actions" }, h("button", { class: "btn", type: "button", onclick: async () => {
        try { await startVacancyApply(v.id); } catch (e) { toast(e.message, true); }
      } }, t("applyFor"))) : null)));
  }
  async function startVacancyApply(vid) {
    FORM.state = await api("POST", "/forms/apply/vacancy", { vacancy_id: vid });
    FORM.name = "apply";
    go(FORM.state.complete ? "#/form/apply/summary" : `#/form/apply/${FORM.state.next_step}`);
  }
  /** Botdagi «📱 Ilovada to'ldirish» tugmasi: ?go=apply/{vid} → shu vakansiyaga anketa. */
  async function applyVacancy(vid) {
    loadingView(3);
    if (!ME) await loadMe();
    if (!ME.sections.includes("apply")) return go("#/");
    if (!vid) return go("#/form/apply");
    try { await startVacancyApply(vid); } catch (e) { toast(e.message, true); go("#/vacancies"); }
  }

  // ---------------- FILIAL RAHBARI PANELI ----------------
  // [kalit, ikon, nom, izoh] — rahbar menyusidagi plitkalar tartibi
  const MGR_MENU = [
    ["plans", "🛌", "mPlans", "mPlansHint"], ["requests", "📋", "mRequests", "mRequestsHint"],
    ["tech", "🔧", "mTech", "mTechHint"], ["myreq", "📨", "mMyReq", "mMyReqHint"],
    ["vacancy", "➕", "mVacancy", "mVacancyHint"], ["vacancies", "📢", "mVacs", "mVacsHint"],
    ["apps", "📥", "mApps", "mAppsHint"], ["employees", "👥", "mEmployees", "mEmployeesHint"],
    ["fine", "💸", "mFine", "mFineHint"], ["message", "💬", "mMessage", "mMessageHint"],
  ];

  async function renderManager(tab) {
    setBack("#/");
    loadingView(4);
    if (!ME) await loadMe();
    // Bo'limlar orasida o'tishda bosh ma'lumot 20 soniya keshdan olinadi
    const fresh = MGR.home && MGR.homeAt > Date.now() - 20000 && MGR.homeBid === MGR.branchId;
    const home = fresh ? MGR.home : await api("GET", "/manager" + qs());
    MGR.homeAt = fresh ? MGR.homeAt : Date.now();
    MGR.homeBid = MGR.branchId;
    if (!home.branch) {
      // Admin: avval filial tanlanadi
      return mount(pageHead("#/", "🏢", t("chooseBranch"), t("manager")), h("div", { class: "list" },
        ...home.branches.map((b) => h("button", { class: "row", type: "button",
          onclick: () => { MGR.branchId = b.id; render(); } },
          h("span", { class: "ico", "aria-hidden": "true" }, "🏢"), h("span", { class: "body" }, h("div", { class: "title" }, b.name)),
          chev()))));
    }
    MGR.home = home;
    const c = home.counts;
    const entry = MGR_MENU.find(([key]) => key === tab);
    if (!entry) {
      const badges = await api("GET", "/badges").catch(() => ({}));
      const rate = ((badges.manager || {}).items || []).find((i) => i.key === "rate");
      const counts = { plans: c.plans_pending, requests: (c.dayoff_requests || 0) + (c.probations || 0),
                       myreq: rate ? rate.count : 0 };
      const isAdmin = ME.role === "admin";
      mount(pageHead("#/", "🏢", home.branch.name || t("manager"), t("manager")),
        isAdmin ? h("button", { class: "link-btn small", type: "button",
          onclick: () => { MGR.branchId = null; MGR.home = null; render(); } }, t("changeBranch")) : null,
        tiles(MGR_MENU.map(([key, icon, title, hint]) => ({
          icon, title: t(title), hint: t(hint), href: `#/manager/${key}`, count: counts[key],
          note: key === "employees" ? c.employees : null }))));
      return;
    }
    const [key, icon, title, hint] = entry;
    const content = h("div");
    mount(pageHead("#/manager", icon, t(title), join(home.branch.name, t(hint))), content);
    const views = { plans: viewPlans, requests: viewRequests, employees: viewEmployees, vacancy: viewVacancy,
                    fine: viewFine, tech: viewTech, myreq: viewMyReq, vacancies: viewMyVacancies,
                    apps: viewBranchApps, message: viewMessage };
    await views[key](content);
  }

  async function viewPlans(box, plans) {
    plans = plans || await api("GET", "/manager/plans" + qs());
    box.replaceChildren();
    if (!plans.length) return box.append(emptyState("🛌", t("noPlans")));
    box.append(h("p", { class: "hint" }, t("tapToToggle")));
    const todayIso = new Date(Date.now() + 5 * 3600 * 1000).toISOString().slice(0, 10);
    for (const p of plans) {
      const off = p.items.filter((i) => i.status === "off").length;
      const badge = p.locked ? h("span", { class: "badge" }, "🔒 " + t("locked"))
        : p.status === "confirmed" ? h("span", { class: "badge" }, "✅ " + t("confirmed"))
          : h("span", { class: "badge warn" }, "⏳ " + t("pending"));
      box.append(
        h("div", { class: "plan-head" }, h("b", null, `${p.date === todayIso ? t("today") : t("tomorrow")} · ${p.weekday || ""}`), badge),
        h("div", { class: "stat-line" }, h("span", null, `🟢 ${p.items.length - off}`), h("span", null, `🔴 ${off}`)),
        h("div", { class: "list" }, ...p.items.map((it) => h("button", {
          class: "row", type: "button", disabled: p.locked,
          "aria-label": `${it.full_name}: ${it.status === "work" ? t("comes") : t("notComes")}`,
          onclick: async () => {
            try {
              const fresh = await api("POST", `/manager/plans/${p.id}/items/${it.id}/toggle` + qs());
              haptic("light");
              viewPlans(box, fresh);
            } catch (e) { toast(e.message, true); }
          } },
          h("span", { class: `dot ${it.status}`, "aria-hidden": "true" }),
          h("span", { class: "body" }, h("div", { class: "title" }, it.full_name || "—"),
            h("div", { class: "meta" }, [it.position, it.rest_day ? t("restDay", it.rest_day) : null].filter(Boolean).join(" · "))),
          it.mismatch ? h("span", { class: "mismatch" }, "⚠️ " + t("differs")) : null))));
      if (!p.locked) {
        box.append(h("div", { class: "stack" }, h("button", { class: "btn" + (p.status === "confirmed" ? " secondary" : ""), type: "button",
          onclick: () => confirmPlan(box, p, false) }, "✅ " + t("confirmPlan"))));
      }
    }
  }
  async function confirmPlan(box, plan, force) {
    try {
      const res = await api("POST", `/manager/plans/${plan.id}/confirm` + qs(), { force });
      if (!res.confirmed) {
        const list = res.mismatches.map((m) => `• ${m.full_name} — ${m.status === "work" ? t("comes") : t("notComes")}`).join("\n");
        if (await ask(t("mismatchQ", list))) return confirmPlan(box, plan, true);
        return;
      }
      toast(t("planConfirmed"));
      viewPlans(box, res.plans);
    } catch (e) { toast(e.message, true); }
  }

  async function viewRequests(box) {
    const [reqs, probs] = await Promise.all([
      api("GET", "/manager/dayoff-requests" + qs()), api("GET", "/manager/probations" + qs())]);
    box.replaceChildren();
    if (!reqs.length && !probs.length) return box.append(emptyState("✅", t("noRequests")));
    const card = (title, meta, actions) => h("div", { class: "req" }, h("div", { class: "title" }, title),
      h("div", { class: "meta" }, meta), h("div", { class: "card-actions" }, ...actions));
    const act = (label, cls, fn) => h("button", { class: "btn " + cls, type: "button", onclick: async (ev) => {
      ev.currentTarget.disabled = true;
      try { await fn(); } catch (e) { toast(e.message, true); }
      viewRequests(box);
    } }, label);
    if (reqs.length) box.append(h("h2", null, t("dayoffReq")));
    for (const r of reqs) {
      box.append(card(r.full_name, `${r.from_day || "—"} → ${r.to_day || "—"}${r.reason ? " · " + r.reason : ""}`, [
        act("✅ " + t("approve"), "", async () => { await api("POST", `/manager/dayoff-requests/${r.id}` + qs(), { approve: true }); toast(t("approved")); }),
        act("❌ " + t("reject"), "danger", async () => { await api("POST", `/manager/dayoff-requests/${r.id}` + qs(), { approve: false }); toast(t("rejected")); }),
      ]));
    }
    if (probs.length) box.append(h("h2", null, t("probation")));
    for (const p of probs) {
      box.append(card(p.full_name, [p.position, p.start_date, p.shift].filter(Boolean).join(" · "), [
        act("✅ " + t("arrived"), "", async () => { await api("POST", `/manager/probations/${p.id}` + qs(), { arrived: true }); toast(t("marked")); }),
        act("❌ " + t("notArrived"), "danger", async () => { await api("POST", `/manager/probations/${p.id}` + qs(), { arrived: false }); toast(t("marked")); }),
      ]));
    }
  }

  async function loadEmployees() {
    MGR.employees = await api("GET", "/manager/employees" + qs());
    return MGR.employees;
  }

  async function viewEmployees(box) {
    const list = await loadEmployees();
    box.replaceChildren();
    if (!list.length) return box.append(emptyState("👥", t("noEmployees")));
    // Qator: bosilsa — jarima formasi; 🪪 — pasport/diplom rahbarning bot chatiga (maxfiy, ilovaga berilmaydi)
    const docs = async (ev, e) => {
      const b = ev.currentTarget;
      b.disabled = true;
      try {
        const r = await api("POST", `/manager/employees/${e.user_id}/documents`);
        if (!r || !r.sent) throw new Error(t("docsFailed"));
        haptic("success");
        toast(t("docsSent", r.sent));
      } catch (err) { toast(err.message, true); } finally { b.disabled = false; }
    };
    box.append(h("div", { class: "list" }, ...list.map((e) => h("div", { class: "row split" },
      h("button", { class: "row-main", type: "button", onclick: () => { MGR.finePick = e.user_id; go("#/manager/fine"); } },
        h("span", { class: "ico", "aria-hidden": "true" }, "👤"),
        h("span", { class: "body" }, h("div", { class: "title" }, e.full_name || "—"),
          h("div", { class: "meta" }, [e.position, e.phone, e.rest_day ? t("restDay", e.rest_day) : null].filter(Boolean).join(" · "))),
        h("span", { class: "chev", "aria-hidden": "true" }, "💸")),
      e.has_documents ? h("button", { class: "row-side", type: "button", "aria-label": t("docsToBot"), title: t("docsToBot"),
                                      onclick: (ev) => docs(ev, e) }, "🪪") : null))));
  }

  function labeled(label, control) {
    return h("label", { style: "display:block;margin-top:12px" },
      h("div", { class: "hint", style: "margin-bottom:6px" }, label), control);
  }
  function select(options, current) {
    const s = h("select", { class: "field" }, ...options.map(([value, label]) =>
      h("option", { value }, label)));
    if (current !== undefined && current !== null) s.value = String(current);
    return s;
  }

  async function viewVacancy(box) {
    const o = await api("GET", "/manager/vacancy-options");
    box.replaceChildren();
    const pos = select(o.positions.map((p) => [p, p]));
    const count = h("input", { class: "field", type: "number", min: 1, max: 50, inputmode: "numeric", value: "1" });
    const gender = select(o.genders.map((g) => [g.value, g.label]), "any");
    const shift = select(o.shifts.map((s) => [s, s]));
    const exp = h("input", { class: "field", maxlength: 200 });
    const details = h("textarea", { class: "field", maxlength: 1500 });
    box.append(labeled(t("position"), pos), labeled(t("count"), count), labeled(t("gender"), gender),
      labeled(t("shift"), shift), labeled(t("experience"), exp), labeled(t("details"), details));
    setMain(t("sendToHr"), async () => {
      try {
        await api("POST", "/manager/vacancy-request", { position: pos.value, staff_count: count.value,
          gender: gender.value, shift: shift.value, experience: exp.value, details: details.value });
        toast(t("vacancySent"));
        details.value = ""; exp.value = "";
      } catch (e) { toast(e.message, true); }
    });
  }

  async function viewFine(box) {
    const list = MGR.employees || await loadEmployees();
    box.replaceChildren();
    if (!list.length) return box.append(emptyState("👥", t("noEmployees")));
    const emp = select([["", t("pickEmployee")], ...list.map((e) => [e.user_id, `${e.full_name} — ${e.position || ""}`])], MGR.finePick || "");
    const amount = h("input", { class: "field", inputmode: "numeric", placeholder: "100 000", maxlength: 15 });
    const reason = h("textarea", { class: "field", maxlength: 500 });
    box.append(labeled(t("fineEmployee"), emp), labeled(t("amount"), amount), labeled(t("reason"), reason));
    setMain(t("fineBtn"), async () => {
      const chosen = list.find((e) => String(e.user_id) === emp.value);
      if (!chosen) return toast(t("pickEmployee"), true);
      if (!(await ask(t("fineQ", chosen.full_name, amount.value)))) return;
      try {
        await api("POST", "/manager/fines" + qs(), { user_id: chosen.user_id, amount: amount.value, reason: reason.value });
        toast(t("fineSent"));
        amount.value = ""; reason.value = ""; MGR.finePick = null;
      } catch (e) { toast(e.message, true); }
    });
  }

  // ---------- 🔧 Texnik nosozlik (bot «🔧 Texnik nosozlik» bilan bir xil servis) ----------
  async function viewTech(box) {
    const o = await api("GET", "/manager/tech-options");
    box.replaceChildren();
    const st = { category: null, priority: "normal", deadline: o.deadlines[1] || o.deadlines[0], photo: null };
    const own = h("input", { class: "field", maxlength: 100, placeholder: t("deadlineOwn"), style: "margin-top:8px" });
    const dl = chips(o.deadlines.map((x) => [x, x]), st.deadline, (v) => { st.deadline = v; own.value = ""; });
    own.addEventListener("input", () => {
      // O'zi yozsa — tanlangan chip o'chadi (qaysi muddat ketishi aniq ko'rinsin)
      if (own.value.trim()) dl.querySelectorAll(".chip-opt").forEach((b) => b.classList.remove("selected"));
    });
    const details = textArea(2000, t("techDetailsPh"));
    const photoBox = h("div");
    const drawPhoto = () => {
      photoBox.replaceChildren();
      if (st.photo) {
        return photoBox.append(h("div", { class: "photo-preview" }, h("img", { src: st.photo.url, alt: "" }),
          h("button", { class: "remove", type: "button", onclick: () => {
            URL.revokeObjectURL(st.photo.url); st.photo = null; drawPhoto();
          } }, "✕ " + t("photoRemove"))));
      }
      const input = h("input", { type: "file", accept: "image/*" });
      const label = h("div", null, t("techPhoto"));
      input.addEventListener("change", async () => {
        const file = input.files && input.files[0];
        if (!file) return;
        label.textContent = t("uploading");
        try {
          const blob = await compressImage(file, 1600, 0.85);
          if (blob.size > MAX_BYTES) throw new Error(t("tooBig"));
          st.photo = { data: await toBase64(blob), url: URL.createObjectURL(blob) };
          drawPhoto();
        } catch (e) {
          label.textContent = t("techPhoto");
          toast(e && e.message === t("tooBig") ? e.message : t("badFormat"), true);
        }
      });
      photoBox.append(h("label", { class: "upload small" }, h("span", { class: "big", "aria-hidden": "true" }, "📷"), label, input));
    };
    drawPhoto();
    box.append(hintBox(t("techHint")),
      group(t("techCategory"), chips(o.categories.map((x) => [x, x]), null, (v) => { st.category = v; })),
      group(t("techPriority"), chips(o.priorities.map((p) => [p.value, p.label]), st.priority, (v) => { st.priority = v; })),
      group(t("techDeadline"), dl, own),
      group(t("techDetails"), details.ta, details.counter),
      group(t("techPhotoLbl"), photoBox));
    setMain(t("sendToHr"), async () => {
      if (!st.category) return toast(t("techPickCategory"), true);
      try {
        await api("POST", "/manager/tech-issue", {
          details: details.ta.value, category: st.category, priority: st.priority,
          deadline: own.value.trim() || st.deadline || "", photo: st.photo ? st.photo.data : null });
        if (st.photo) URL.revokeObjectURL(st.photo.url);
        toast(t("techSent"));
        go("#/manager/myreq");
      } catch (e) { toast(e.message, true); }
    });
  }

  // ---------- 📨 Mening so'rovlarim: bosqichlar + baholash ----------
  const TECH_STAGE = { pending_hr: 0, assigned: 1, accepted: 1, tomorrow: 1, in_progress: 2, done: 3, rated: 4 };
  function stepper(stage, total) {
    return h("div", { class: "stepper", role: "progressbar", "aria-valuenow": stage + 1, "aria-valuemin": 1, "aria-valuemax": total },
      ...Array.from({ length: total }, (_, i) => h("i", { class: i <= stage ? "on" : null })));
  }
  function ratePicker(tid, onDone) {
    let stars = 0;
    const btns = [1, 2, 3, 4, 5].map((n) => h("button", { class: "star", type: "button", "aria-label": `${n} ⭐`,
      onclick: () => { stars = n; btns.forEach((b, i) => b.classList.toggle("on", i < n)); haptic("light"); } }, "★"));
    const review = h("textarea", { class: "field", maxlength: 1000, placeholder: t("ratePh") });
    const send = h("button", { class: "btn", type: "button", onclick: async (ev) => {
      const el = ev.currentTarget;
      if (!stars) return toast(t("ratePick"), true);
      el.disabled = true;
      try {
        await api("POST", `/tech/tasks/${tid}/rate`, { stars, review: review.value.trim() || null });
        toast(t("rated"));
        onDone();
      } catch (e) { toast(e.message, true); el.disabled = false; }
    } }, t("rateBtn"));
    return h("div", { class: "rate-box" }, h("div", { class: "rate-t" }, t("rateTitle")),
      h("div", { class: "star-pick" }, ...btns), review, send);
  }
  function myReqCard(r, refresh) {
    const tech = r.kind === "technical";
    const closed = r.status === "closed" || r.task_status === "closed";
    const stage = tech && !closed ? (TECH_STAGE[r.task_status] ?? 0) : -1;
    const badgeText = closed ? t("stageClosed") : tech ? t("stage" + stage) : r.status_label;
    const badgeCls = closed ? "badge off" : (tech ? stage === 3 : r.status === "new") ? "badge warn" : "badge";
    const lines = [join(`#${r.id}`, (r.created_at || "").slice(0, 16), r.branch)];
    if (tech) {
      lines.push(join(r.tech ? `🔧 ${t("techBy")}: ${r.tech}` : null, r.deadline ? `⏰ ${t("deadlineLbl")}: ${r.deadline}` : null));
      if (r.details) lines.push(`📝 ${r.details}`);
    } else {
      lines.push(join(r.staff_count ? t("needed", r.staff_count) : null));
      if (r.details) lines.push(`📝 ${r.details}`);
    }
    if (r.hr_comment) lines.push(`💬 ${t("hrComment")}: ${r.hr_comment}`);
    return h("div", { class: "req" },
      h("div", { class: "req-head" },
        h("div", { class: "title" }, `${tech ? "🔧" : "➕"} ${tech ? (r.category || t("kindTech")) : (r.title || t("kindVacancy"))}`),
        h("span", { class: badgeCls }, badgeText)),
      ...lines.filter(Boolean).map((m) => h("div", { class: "meta" }, m)),
      tech && !closed ? stepper(stage, 5) : null,
      r.rating ? h("div", { class: "meta" }, h("span", { class: "stars-view" }, "★".repeat(r.rating) + "☆".repeat(5 - r.rating)), ` ${r.rating}/5`) : null,
      tech && r.can_rate && r.task_id ? ratePicker(r.task_id, refresh) : null);
  }
  async function viewMyReq(box) {
    const list = await api("GET", "/manager/my-requests");
    box.replaceChildren();
    if (!list.length) {
      return box.append(emptyState("📭", t("noMyReq"), t("noMyReqHint")), h("div", { class: "btn-row" },
        h("button", { class: "btn secondary", type: "button", onclick: () => go("#/manager/tech") }, "🔧 " + t("mTech")),
        h("button", { class: "btn secondary", type: "button", onclick: () => go("#/manager/vacancy") }, "➕ " + t("mVacancy"))));
    }
    const refresh = () => viewMyReq(box).catch((e) => toast(e.message, true));
    // Baholash kutayotganlari tepada
    const order = (r) => (r.can_rate ? 0 : 1);
    list.slice().sort((a, b) => order(a) - order(b)).forEach((r) => box.append(myReqCard(r, refresh)));
  }

  // ---------- 📢 Vakansiyalarim ----------
  async function viewMyVacancies(box) {
    const list = await api("GET", "/manager/vacancies");
    box.replaceChildren();
    if (!list.length) return box.append(emptyState("📢", t("noMyVac"), t("noMyVacHint")));
    for (const v of list) {
      const cls = v.state === "closed" ? "badge off" : v.state === "active" ? "badge warn" : "badge";
      const finish = v.state === "active" ? h("div", { class: "card-actions" }, h("button", { class: "btn", type: "button",
        onclick: async (ev) => {
          const el = ev.currentTarget;
          if (!(await ask(t("finishVacQ", v.title || "")))) return;
          el.disabled = true;
          try {
            await api("POST", `/manager/vacancies/${v.id}/finish`);
            toast(t("vacClosed"));
            viewMyVacancies(box).catch((e) => toast(e.message, true));
          } catch (e) { toast(e.message, true); el.disabled = false; }
        } }, t("finishVac"))) : null;
      box.append(h("div", { class: "req" },
        h("div", { class: "req-head" }, h("div", { class: "title" }, `💼 ${v.title || "—"}`), h("span", { class: cls }, v.state_label)),
        h("div", { class: "meta" }, join(`#${v.id}`, v.branch, v.staff_count ? t("needed", v.staff_count) : null)),
        v.shift ? h("div", { class: "meta" }, `🕒 ${v.shift}`) : null,
        h("div", { class: "meta" }, `🗓 ${(v.created_at || "").slice(0, 16)}`),
        finish));
    }
  }

  // ---------- 📥 Filialga kelgan arizalar (faqat ko'rish) ----------
  async function viewBranchApps(box) {
    const d = await api("GET", "/manager/applications" + qs());
    const c = d.counts || {};
    box.replaceChildren(hintBox(t("appsNote"), "ℹ️"),
      h("div", { class: "mini-stats" }, ...[["new", "stNew"], ["interview", "stInterview"], ["accepted", "stAccepted"], ["rejected", "stRejected"]]
        .map(([k, label]) => h("div", null, h("b", null, String(c[k] || 0)), h("span", null, t(label))))));
    if (!d.items.length) return box.append(emptyState("📥", t("noApps")));
    box.append(h("div", { class: "list" }, ...d.items.map((a) => h("div", { class: "row plain" },
      h("span", { class: "body" }, h("div", { class: "title" }, a.full_name || "—"),
        h("div", { class: "meta" }, join(a.position, (a.created_at || "").slice(0, 10)))),
      h("span", { class: "badge" + (a.status === "new" ? " warn" : a.status === "rejected" ? " off" : "") }, a.status_label || a.status)))));
  }

  // ---------- 💬 HR ga xabar ----------
  function viewMessage(box) {
    const msg = textArea(3500, t("msgPh"));
    box.replaceChildren(hintBox(t("msgHint")), group(t("msgLbl"), msg.ta, msg.counter));
    setTimeout(() => msg.ta.focus(), 50);
    setMain(t("send"), async () => {
      try {
        await api("POST", "/manager/message", { text: msg.ta.value });
        toast(t("msgSent"));
        msg.reset();
      } catch (e) { toast(e.message, true); }
    });
  }

  // ---------------- XODIM (2-bosqich) ----------------
  const WEEKDAYS = { uz: ["Dushanba", "Seshanba", "Chorshanba", "Payshanba", "Juma", "Shanba", "Yakshanba"],
                     ru: ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"] };
  const PROFILE_LABELS = {
    full_name: "👤", position: "💼", branch_name: "🏢", phone: "📱", parent_phone: "👪",
    birth_date: "📅", address: "📍", work_hours: "🕒", rest_day: "🛌", education: "🎓",
    monthly_salary: "💰", since: "⏳",
  };

  const EMP_MENU = [
    ["profile", "👤", "eProfile", "eProfileHint"], ["fines", "💸", "eFines", "eFinesHint"],
    ["requests", "📋", "eRequests", "eRequestsHint"], ["hr", "📩", "eHr", "eHrHint"],
    ["dayoff", "🔄", "eDayoff", "eDayoffHint"], ["advance", "💵", "eAdvance", "eAdvanceHint"],
    ["settings", "⚙️", "eSettings", "eSettingsHint"],
  ];

  async function renderEmployee(tab) {
    setBack("#/");
    loadingView(4);
    if (!ME) await loadMe();
    const entry = EMP_MENU.find(([key]) => key === tab);
    if (!entry) {
      const badges = await api("GET", "/badges").catch(() => ({}));
      const waiting = new Set(((badges.employee || {}).items || []).map((i) => i.key));
      return mount(pageHead("#/", "👤", ME.name || t("employee"), join(ME.position, ME.branch) || t("employee")),
        tiles(EMP_MENU.filter(([key]) => key !== "advance" || window.GFX).map(([key, icon, title, hint]) =>
          ({ icon, title: t(title), hint: t(hint), href: `#/employee/${key}`, count: waiting.has(key) ? 1 : 0 }))));
    }
    const [key, icon, title, hint] = entry;
    const content = h("div");
    mount(pageHead("#/employee", icon, t(title), t(hint)), content);
    const views = { profile: viewProfile, fines: viewMyFines, requests: viewMyRequests, hr: viewHrRequest, dayoff: viewDayoff,
                    advance: (box) => window.GFX.employeeAdvance(box), settings: viewSettings };
    await views[key](content);
  }

  async function viewProfile(box) {
    const p = await api("GET", "/employee/profile");
    box.replaceChildren(h("div", { class: "list" }, ...Object.keys(PROFILE_LABELS).filter((k) => p[k]).map((k) =>
      h("div", { class: "row plain" }, h("span", { class: "ico", "aria-hidden": "true" }, PROFILE_LABELS[k]),
        h("span", { class: "body" }, h("div", { class: "title" }, String(p[k])))))),
      h("div", { class: "stack" }, h("button", { class: "btn secondary", type: "button", onclick: () => go("#/form/staff_update") }, "🔄 " + t("staffUpdate"))));
  }

  /** ⚙️ Sozlamalar: Verifiks (±5 daqiqa) va ish vaqti eslatmalari — xodim o'zi yoqadi/o'chiradi. */
  async function viewSettings(box) {
    const prefs = await api("GET", "/employee/reminders");
    const row = (kind, label, hint) => {
      const sw = toggleSwitch(label, hint, prefs[kind]);
      sw.input.addEventListener("change", async () => {
        const want = sw.input.checked;
        sw.input.disabled = true;
        try {
          const res = await api("PUT", "/employee/reminders", { [kind]: want });
          sw.input.checked = !!res[kind];
          haptic("light");
          toast(res[kind] ? t("setOn") : t("setOff"));
        } catch (e) {
          sw.input.checked = !want;
          toast(e.message, true);
        } finally { sw.input.disabled = false; }
      });
      return sw.el;
    };
    box.replaceChildren(
      h("div", { class: "notice" }, t("setNote")),
      row("verifix", t("setVerifix"), t("setVerifixHint")),
      row("work", t("setWork"), t("setWorkHint")));
  }

  async function viewMyFines(box) {
    const f = await api("GET", "/employee/fines");
    box.replaceChildren();
    const block = (title, items) => {
      box.append(h("h2", null, title));
      if (!items.length) return box.append(emptyState("🎉", t("noFines")));
      items.forEach((x) => box.append(h("div", { class: "req" }, h("div", { class: "title" }, `💸 ${x.amount}`),
        h("div", { class: "meta" }, `${x.reason || "—"}\n${x.source} · ${x.date} · ${x.status}`))));
    };
    block(`${t("thisMonth")} (${f.this_period})`, f.this);
    block(`${t("prevMonth")} (${f.prev_period})`, f.prev);
  }

  async function viewMyRequests(box) {
    const r = await api("GET", "/employee/requests");
    box.replaceChildren();
    const groups = [["work_hours", "🕒 " + t("reqHours")], ["raise", "💸 " + t("reqRaise")],
                    ["transfer", "🏢 " + t("reqTransfer")], ["dayoff", "🔄 " + t("eDayoff")]];
    let any = false;
    for (const [key, title] of groups) {
      const items = r[key] || [];
      if (!items.length) continue;
      any = true;
      box.append(h("h2", null, title), h("div", { class: "list" }, ...items.map((x) => h("div", { class: "row plain" },
        h("span", { class: "body" }, h("div", { class: "title" }, x.what || "—"),
          h("div", { class: "meta" }, [x.date, x.offered_amount ? `HR: ${x.offered_amount}` : null, x.reject_reason].filter(Boolean).join(" · "))),
        h("span", { class: "badge" + (x.status === "rejected" ? " off" : x.status === "pending" || x.status === "new" ? " warn" : "") }, x.status_label)))));
    }
    if (!any) box.append(emptyState("📭", t("noRequests")));
  }

  async function viewHrRequest(box) {
    box.replaceChildren();
    const kinds = [["hours", "🕒 " + t("reqHours")], ["raise", "💸 " + t("reqRaise")],
                   ["transfer", "🏢 " + t("reqTransfer")], ["other", "✉️ " + t("reqOther")]];
    const form = h("div");
    const pick = async (kind) => {
      form.replaceChildren();
      hideMain();
      if (kind === "transfer") {
        const branches = await api("GET", "/employee/transfer-branches");
        const sel = select(branches.map((b) => [b.id, b.name]));
        form.append(labeled(t("reqTransferTo"), sel));
        return setMain(t("send"), async () => {
          try { await api("POST", "/employee/transfer", { branch_id: Number(sel.value) }); toast(t("reqSent")); go("#/employee/requests"); }
          catch (e) { toast(e.message, true); }
        });
      }
      const input = kind === "other" ? h("textarea", { class: "field", maxlength: 3000 })
        : h("input", { class: "field", maxlength: 40, inputmode: kind === "raise" ? "numeric" : "text",
                       placeholder: kind === "hours" ? "09:00 - 18:00" : "5 000 000" });
      form.append(labeled(kind === "hours" ? t("reqHoursQ") : kind === "raise" ? t("reqRaiseQ") : t("reqOtherQ"), input));
      const path = { hours: "/employee/work-hours", raise: "/employee/raise", other: "/employee/message" }[kind];
      setMain(t("send"), async () => {
        try { await api("POST", path, { value: input.value }); toast(t("reqSent")); go(kind === "other" ? "#/employee/profile" : "#/employee/requests"); }
        catch (e) { toast(e.message, true); }
      });
    };
    box.append(h("div", { class: "options" }, ...kinds.map(([k, label]) =>
      h("button", { class: "opt", type: "button", onclick: () => pick(k).catch((e) => toast(e.message, true)) }, label))), form);
  }

  async function viewDayoff(box) {
    const p = await api("GET", "/employee/profile");
    box.replaceChildren();
    const days = WEEKDAYS[LANG] || WEEKDAYS.uz;
    const sel = select(days.map((d, i) => [WEEKDAYS.uz[i], d]));
    const reason = h("textarea", { class: "field", maxlength: 500 });
    box.append(h("div", { class: "notice ok" }, t("restDay", p.rest_day || "—")),
      labeled(t("newRestDay"), sel), labeled(t("reason"), reason));
    setMain(t("send"), async () => {
      try { await api("POST", "/employee/dayoff", { to_day: sel.value, reason: reason.value }); toast(t("reqSent")); go("#/employee/requests"); }
      catch (e) { toast(e.message, true); }
    });
  }

  // Panellar (miniapp/panels.js) uchun umumiy yordamchilar
  window.GF = {
    api, h, t, mount, setMain, hideMain, setBack, go, toast, ask, haptic, loadingView,
    renderError, labeled, select, me: () => ME, lang: () => LANG,
    // dizayn bloklari
    tiles, pageHead, emptyState, hintBox, group, chips, toggleSwitch, textArea, splitIcon, chev,
    icon: (name) => GFI.icon(name),
    // rasm yuklash (texnik natija rasmi va h.k.)
    compressImage, toBase64, maxBytes: MAX_BYTES,
  };

  // ---------------- ISHGA TUSHIRISH ----------------
  /* 🔒 Ekran kattalashmasin: ikki marta bosish va ikki barmoq bilan cho'zish (zoom) o'chiq.
   * viewport meta + CSS `touch-action: pan-x pan-y` asosiy himoya; quyidagilar — ularni
   * to'liq hurmat qilmaydigan iOS WebView va eski Android klientlari uchun. */
  (function lockZoom() {
    const stop = (e) => { if (e.cancelable) e.preventDefault(); };
    ["gesturestart", "gesturechange", "gestureend"].forEach((ev) => document.addEventListener(ev, stop, { passive: false }));
    document.addEventListener("touchmove", (e) => {
      if (e.touches.length > 1 || (e.scale !== undefined && e.scale !== 1)) stop(e);
    }, { passive: false });
    // Ikki marta tez bosish: zoom o'rniga oddiy bosish bo'lib qoladi (tugma baribir ishlaydi).
    // Faqat haqiqiy «tap» lar hisoblanadi — barmoq surilgan bo'lsa (scroll) tegilmaydi.
    let lastTap = 0, sx = 0, sy = 0, moved = false;
    document.addEventListener("touchstart", (e) => {
      const p = e.touches[0];
      sx = p ? p.clientX : 0; sy = p ? p.clientY : 0;
      moved = e.touches.length > 1;
    }, { passive: true });
    document.addEventListener("touchmove", (e) => {
      const p = e.touches[0];
      if (p && Math.abs(p.clientX - sx) + Math.abs(p.clientY - sy) > 10) moved = true;
    }, { passive: true });
    document.addEventListener("touchend", (e) => {
      if (moved || e.touches.length) { lastTap = 0; return; }
      const now = Date.now();
      const quick = now - lastTap < 320;
      lastTap = quick ? 0 : now;
      if (!quick || !e.cancelable) return;
      const t = e.target instanceof Element ? e.target : null;
      if (!t || t.closest("input, textarea, select, [contenteditable]")) return;
      e.preventDefault();
      const target = t.closest("button, a, label, summary, [role='button'], [role='radio']") || t;
      target.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, view: window }));
    }, { passive: false });
    document.addEventListener("dblclick", stop, { passive: false });
    // Kompyuter (Telegram Desktop): Ctrl + g'ildirak / Ctrl +/− bilan ham kattalashmasin
    document.addEventListener("wheel", (e) => { if (e.ctrlKey) stop(e); }, { passive: false });
    document.addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && ["+", "=", "-", "_", "0"].includes(e.key)) stop(e);
    });
  })();

  // Katta sarlavha pastga surilganda ixchamlashadi (gisterezis — chegarada titramasin)
  let scrollTick = false;
  window.addEventListener("scroll", () => {
    if (scrollTick) return;
    scrollTick = true;
    requestAnimationFrame(() => {
      scrollTick = false;
      const el = document.documentElement;
      const y = window.scrollY;
      if (y > 40 && !el.classList.contains("scrolled")) el.classList.add("scrolled");
      else if (y < 12 && el.classList.contains("scrolled")) el.classList.remove("scrolled");
    });
  }, { passive: true });

  function start() {
    if (!inTelegram) {
      const lang = (navigator.language || "").startsWith("ru") ? "ru" : "uz";
      LANG = lang;
      mount(h("div", { class: "center-state" }, h("div", { class: "big" }, "📱"),
        h("h3", null, t("openInTg")), h("div", null, t("openInTgHint"))));
      return;
    }
    document.documentElement.classList.add("tg");
    const syncScheme = () => document.documentElement.classList.toggle("dark", tg.colorScheme === "dark");
    syncScheme();
    try { tg.onEvent("themeChanged", syncScheme); } catch (_) { /* eski klient */ }
    const code = (tg.initDataUnsafe && tg.initDataUnsafe.user && tg.initDataUnsafe.user.language_code) || "";
    LANG = code.startsWith("ru") ? "ru" : "uz";
    tg.ready();
    tg.expand();
    try { tg.setHeaderColor("secondary_bg_color"); } catch (_) { /* eski klient */ }
    try { tg.setBackgroundColor("secondary_bg_color"); } catch (_) { /* eski klient */ }
    // Ro'yxatni pastga surganda ilova tasodifan yopilib ketmasin (Bot API 7.7+)
    try { if (tg.disableVerticalSwipes) tg.disableVerticalSwipes(); } catch (_) { /* eski klient */ }
    goFullscreen();
    tg.BackButton.onClick(onBack);
    openDeepLink();
    render();
  }
  /** 📱 To'liq ekran (Bot API 8.0+). Faqat telefonda — kompyuterda butun monitorni egallamasin.
   *  Telegram tepadagi «Yopish»/«⋯» tugmalari ostidagi joyni CSS o'zgaruvchilari bilan beradi
   *  (--tg-safe-area-inset-*, --tg-content-safe-area-inset-*) — styles.css shularni hisobga oladi. */
  function goFullscreen() {
    const root = document.documentElement;
    const sync = () => root.classList.toggle("fullscreen", !!tg.isFullscreen);
    try {
      tg.onEvent("fullscreenChanged", sync);
      tg.onEvent("fullscreenFailed", sync);
    } catch (_) { /* eski klient */ }
    const phone = ["ios", "android", "android_x"].includes(tg.platform);
    const ok = typeof tg.requestFullscreen === "function" && (!tg.isVersionAtLeast || tg.isVersionAtLeast("8.0"));
    if (phone && ok && !tg.isFullscreen) {
      try { tg.requestFullscreen(); } catch (_) { /* klient ruxsat bermadi — oddiy (kengaytirilgan) rejim qoladi */ }
    }
    sync();
  }
  /** ?go=hr/app/12 → #/hr/app/12 (faqat xavfsiz belgilar; tarixga yozilmaydi). */
  function openDeepLink() {
    try {
      const params = new URLSearchParams(location.search);
      const target = params.get("go");
      if (!target) return;
      params.delete("go");
      const rest = params.toString();
      const url = location.pathname + (rest ? "?" + rest : "");
      if (/^[a-z0-9][a-z0-9/_-]{0,80}$/i.test(target) && !target.includes("//")) history.replaceState(null, "", url + "#/" + target);
      else history.replaceState(null, "", url + location.hash);
    } catch (_) { /* eski brauzer — bosh sahifa ochiladi */ }
  }
  start();
})();
