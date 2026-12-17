/* Gulnora Farm Mini App — 🤖 AI bo'limlari.
 *   #/interview          — nomzod: HR bo'limi savollari (bot bilan umumiy yozishma)
 *   HR ariza sahifasi    — AI xulosa kartasi (ball, mezonlar, dalillar, xavflar, savollar)
 *   #/hr/pool[/vid]      — 🧲 nomzodlar zaxirasi + bir bosishda taklif
 *   #/admin/ai           — 🤖 AI sozlamalari (Claude / ChatGPT / Gemini, kalit, model, mezonlar)
 *   #/director/ai[/oy]   — 🧠 oylik AI tahlil
 * panels.js dan keyin yuklanadi (P.ui yordamchilaridan foydalanadi). */
(() => {
  "use strict";
  const P = (window.GFPanels = window.GFPanels || { meta: {}, routes: {} });
  const G = () => window.GF;
  const U = () => P.ui;

  const AX = {
    uz: {
      ivTitle: "HR bo'limi savollari", ivSub: "Taxminan 5 daqiqa · javoblaringiz HR mutaxassislariga boradi",
      ivNone: "Hozircha savollar yo'q", ivNoneH: "Ariza topshirganingizdan so'ng HR bo'limi qisqa savollar yuborishi mumkin.",
      ivStartT: "Bir nechta qisqa savol", ivStartH: "Lavozim bo'yicha 5–7 ta savol. Javoblaringiz arizangizni tezroq ko'rib chiqishga yordam beradi. Shoshilmang — o'z so'zlaringiz bilan yozing.",
      ivStart: "▶️ Boshlash", ivContinue: "▶️ Davom etish", ivSend: "Yuborish", ivPh: "Javobingizni yozing…",
      ivTyping: "HR bo'limi yozmoqda…", ivFinish: "⏹ Yakunlash", ivFinishQ: "Suhbat yakunlansinmi? Hozirgacha bergan javoblaringiz HR ga yuboriladi.",
      ivDone: "Rahmat! Javoblaringiz HR mutaxassislariga yuborildi.", ivDoneH: "Arizangiz ko'rib chiqilgach, siz bilan bog'lanamiz.",
      ivExpired: "Suhbat yopilgan.", ivProgress: "{0} / {1} savol", ivVoice: "🎙 Ovozli javob — faqat botda", ivDelay: "Javobingiz saqlandi. Keyingi savol biroz kechikmoqda — «Davom etish» ni bosing.",
      ivYou: "Siz", ivHr: "HR bo'limi", ivTooLong: "Javob 1500 belgidan oshmasin.",
      aiTitle: "AI xulosasi", aiHint: "AI tavsiyasi — yakuniy qaror sizda.",
      aiNone: "Bu nomzod bilan AI suhbat o'tkazilmagan.", aiInvite: "🤖 Suhbatga taklif", aiEval: "🧠 Anketani baholash",
      aiEvalRun: "AI baholamoqda… (20–60 soniya)",
      aiWaiting: "Nomzod javob bermoqda: {0} ta javob", aiPending: "Baholanmoqda — bir ozdan so'ng yangilang.",
      aiRefresh: "🔄 Yangilash", aiRe: "🔄 Qayta baholash", aiReQ: "Nomzod AI bilan qayta baholansinmi?",
      aiStrengths: "Kuchli tomonlari", aiRisks: "Xavfli tomonlari", aiContra: "Qarama-qarshiliklar",
      aiQuestions: "Suhbatda so'rang", aiTranscript: "Yozishma ({0} ta javob)", aiResume: "Rezyume",
      aiManip: "Nomzod baholashga ta'sir qilishga urindi — e'tibor bering.",
      aiMore: "Batafsil: mezonlar va savollar", aiConf: "Ma'lumot: {0}", aiOff: "Nomzod {0} marta mavzudan chetga chiqdi.",
      aiOffTag: "mavzudan tashqari",
      rec_trial: "🧪 Sinovga olish mumkin", rec_invite: "📞 Suhbatga chaqiring", rec_clarify: "❓ Avval aniqlang", rec_reject: "⛔ Mos emas",
      conf_high: "yetarli", conf_medium: "o'rtacha", conf_low: "kam",
      aiFb: "AI to'g'ri baholadimi?", aiFbYes: "👍 Ha", aiFbNo: "👎 Yo'q", aiFbThanks: "Rahmat — fikringiz saqlandi.",
      aiErr: "Oxirgi urinishda xato: {0}", aiModel: "{0} · {1}", aiVoice: "ovozli",
      vStrong: "🔥 Kuchli", vPossible: "🤔 Ko'rib chiqsa bo'ladi", vWeak: "⚠️ Zaif",
      sortNew: "🕒 Yangilari", sortScore: "🤖 Ball bo'yicha", sortStrong: "🔥 Kuchlilar",
      tPool: "🧲 Nomzodlar zaxirasi", hPool: "Yaxshi, lekin olinmagan nomzodlar · vakansiyaga taklif",
      poolVac: "Vakansiya", poolAll: "— Vakansiya tanlang —", poolHint: "AI bali {0}+ yoki ⭐ saralangan, ishga olinmagan nomzodlar. Vakansiya tanlansa — moslik bo'yicha saralanadi.",
      poolInvite: "📨 Taklif yuborish ({0})", poolPickVac: "Avval vakansiyani tanlang.", poolPickOne: "Kamida bitta nomzodni belgilang.",
      poolQ: "{0} ta nomzodga «{1}» vakansiyasi taklifi yuborilsinmi?", poolRes: "Yuborildi: {0} · o'tkazildi: {1} · yetmadi: {2}",
      poolMatch: "moslik {0}%", inv_sent: "📨 taklif yuborilgan", inv_interested: "✅ qiziqdi", inv_declined: "❌ rad etdi", inv_failed: "⚠️ yetmadi",
      poolEmpty: "Zaxirada mos nomzod yo'q", poolEmptyH: "AI baholagan yoki ⭐ saralangan nomzodlar shu yerda to'planadi.",
      tAi: "🤖 AI sozlamalari", hAi: "Claude · ChatGPT · Gemini, kalit, model, mezonlar",
      stOn: "AI ishlayapti", stOff: "AI o'chirilgan", stNo: "AI ulanmagan", stOnH: "{0} · {1}",
      stNoH: "Quyidan provayder tanlab, kalitni (API key) kiriting — avtomatik tekshiriladi.",
      master: "AI yoqilgan", masterH: "Suhbat, baholash, zaxira va direktor tahlili",
      provs: "Provayderlar", active: "Faol", makeActive: "Faol qilish", keyNone: "Kalit kiritilmagan",
      keyEnv: "server muhitidan", keyDb: "ilovadan kiritilgan", keyPh: "API kalitni qo'ying ({0})",
      connect: "🔗 Ulash", connecting: "Tekshirilmoqda…", connected: "Ulandi ✅ · {0} ta model",
      keyDel: "🗑 Kalitni o'chirish", keyDelQ: "{0} kaliti o'chirilsinmi?", keyChange: "🔑 Kalitni almashtirish",
      getKey: "Kalit olish ↗", test: "🧪 Sinash", testOk: "Ishlayapti ✅ · {0} ms", model: "Model", modelSaved: "Model saqlandi ✅",
      voiceNote: "🎙 ovozni ham taniydi",
      ivSet: "Saralash suhbati", ivOn: "Nomzod bilan suhbat", ivOnH: "Ariza kelgach savollar beriladi",
      ivAuto: "Avtomatik taklif", ivAutoH: "O'chirilsa — faqat HR qo'lda taklif qiladi",
      ivAutoStart: "AI suhbatni o'zi boshlaydi", ivAutoStartH: "Ariza kelishi bilan AI uni tahlil qiladi va lavozimga mos birinchi savolni darhol yuboradi",
      // 💬 HR: nomzodlar chatlari
      tChats: "💬 AI suhbatlar", hChats: "Nomzod yozgani, AI savollari va moslik bali",
      chAll: "Hammasi", chUnread: "Yangi", chActive: "Suhbatda", chEvaluated: "Baholangan", chStrong: "🔥 Kuchli", chNone: "AI'siz",
      chEmpty: "Hozircha chat yo'q", chEmptyH: "Nomzod ariza yuborishi bilan AI suhbatni o'zi boshlaydi — u shu yerda ko'rinadi.",
      chNotFound: "Hech narsa topilmadi",
      chOff: "AI o'chirilgan yoki ulanmagan — yangi arizalar bilan suhbat boshlanmaydi. Administrator «🤖 AI sozlamalari»ni tekshirsin.",
      chApp: "Ariza", chAppSent: "Ariza yuborildi", chFull: "To'liq ariza ›", chAiWho: "🤖 AI · HR bo'limi", chAiShort: "AI",
      chAnalysis: "AI arizani tahlil qildi", chFit: "Dastlabki moslik (faqat ariza bo'yicha)", chGaps: "Suhbatda aniqlanadi",
      chPlan: "Savollar rejasi", chInvited: "Taklif yuborildi — nomzod hali boshlamadi",
      chWaitCand: "Nomzod javobini kutmoqda · {0}/{1}", chStuck: "Nomzod javob berdi, lekin AI keyingi savolni yozolmadi.",
      chResume: "🔄 AI ni qayta turtish", chClose: "⏹ Yakunlash",
      chCloseQ: "Suhbat yakunlansinmi? Bor javoblar asosida baholanadi va nomzodga rahmat xabari boradi.",
      chEvaluating: "AI javoblarni baholamoqda…", chScore: "Moslik darajasi", chNoIv: "Bu nomzod bilan AI suhbat bo'lmagan",
      chExpired: "Suhbat yopildi", chFinished: "Suhbat yakunlandi", chReject: "❌ Rad etish", chMsg: "✉️ Xabar",
      chMsgPh: "Nomzodga xabar yozing…", chMsgOk: "Xabar yuborildi ✅", chRejTitle: "❌ HR · rad javobi",
      chYesterday: "kecha", chTurns: "{0} javob", chVoice: "ovozli", chLive: "AI yozmoqda…",
      aiOpenChat: "💬 Chat ko'rinishi",
      voiceOn: "Ovozli javoblar", voiceOnH: "ChatGPT, Groq yoki Gemini kaliti kerak (Claude ovozni qabul qilmaydi)",
      ecoT: "Token tejash", eco: "💰 Tejamkor rejim",
      ecoH: "Nomzod bilan suhbat arzon tezkor modelda, javoblar qisqa — sarf bir necha barobar kamayadi. Baholash asosiy modelda qoladi.",
      fastModel: "⚡ Suhbat modeli (tejamkor rejimda)", fastMain: "— asosiy model bilan —", fastSaved: "Suhbat modeli saqlandi ✅",
      tokLimit: "Oylik token limiti", tokLimitH: "Limitga yetganda AI shu oy oxirigacha to'xtaydi (ariza va bot ishlayveradi).",
      tokUnlim: "Cheklanmagan", tokUsed: "Shu oy: {0} / {1} token", tokUsedNo: "Shu oy: {0} token", tokOver: "Limit tugadi — AI to'xtatilgan",
      tokOwn: "Boshqa…", tokPh: "Masalan: 2000000",
      uTokens: "Tokenlar", uWhere: "Token qayerga ketyapti",
      p_interview: "💬 Suhbat savollari", p_evaluate: "🧠 Baholash", p_report: "📊 Direktor tahlili", p_voice: "🎙 Ovoz → matn", p_test: "🧪 Sinov",
      dirOn: "Direktorga oylik tahlil", dirOnH: "Har oyning 1-kuni 09:00 da",
      maxQ: "Savollar soni", strongT: "«Kuchli nomzod» chegarasi", poolT: "Zaxira chegarasi", limit: "Oylik limit (suhbat)",
      save: "💾 Saqlash", saved: "Saqlandi ✅", rubrics: "Lavozim mezonlari", rubricsH: "AI har lavozim nomzodini shu talablar bo'yicha baholaydi.",
      rubricCommon: "🌐 Umumiy (barcha lavozimlar)", rubricPh: "Masalan: retsept bo'yicha dorilarni bilish, kassa bilan ishlash, smenada ishlashga tayyorlik…",
      rubricSet: "mezon kiritilgan", rubricEmpty: "kiritilmagan",
      usage: "Shu oydagi sarf", uCalls: "So'rovlar", uCost: "Xarajat (Claude)", uIv: "Suhbatlar", uAcc: "AI aniqligi",
      uLastErr: "Oxirgi xato ({0}): {1}", privacy: "Maxfiylik: AI ga ism, telefon, manzil, jins, yosh, oilaviy holat, farzandlar, sudlanganlik va rasm yuborilmaydi. Kalitlar bazada saqlanadi va hech kimga to'liq ko'rsatilmaydi.",
      tDirAi: "🧠 AI tahlil", hDirAi: "Kim ketyapti va nega · jarimalar dinamikasi",
      drNone: "Bu oy uchun tahlil hali tuzilmagan", drBuild: "🧠 Tahlilni tuzish", drRebuild: "🔄 Qayta tuzish",
      drBuilding: "AI tayyorlamoqda… (30–90 soniya)", drNotReady: "AI ulanmagan — administrator «🤖 AI sozlamalari»da kalitni kiritsin.",
      drRisk: "E'tibor talab qiladigan filiallar", drRecs: "Tavsiyalar", drTable: "Filiallar kesimi",
      drLeft: "Ketdi", drHired: "Olindi", drFines: "Jarimalar", drApps: "Arizalar", drPrev: "o'tgan oy: {0}",
      drHead: "Xodim", drFoot: "{0} · {1}", drMonths: ["Yan", "Fev", "Mar", "Apr", "May", "Iyun", "Iyul", "Avg", "Sen", "Okt", "Noy", "Dek"],
    },
    ru: {
      ivTitle: "Вопросы отдела кадров", ivSub: "Около 5 минут · ответы получат специалисты отдела кадров",
      ivNone: "Пока вопросов нет", ivNoneH: "После подачи анкеты отдел кадров может прислать короткие вопросы.",
      ivStartT: "Несколько коротких вопросов", ivStartH: "5–7 вопросов по должности. Ответы помогут быстрее рассмотреть анкету. Не спешите — пишите своими словами.",
      ivStart: "▶️ Начать", ivContinue: "▶️ Продолжить", ivSend: "Отправить", ivPh: "Напишите ответ…",
      ivTyping: "Отдел кадров печатает…", ivFinish: "⏹ Завершить", ivFinishQ: "Завершить беседу? Уже данные ответы будут переданы в отдел кадров.",
      ivDone: "Спасибо! Ваши ответы переданы специалистам отдела кадров.", ivDoneH: "После рассмотрения анкеты мы свяжемся с вами.",
      ivExpired: "Беседа закрыта.", ivProgress: "{0} / {1} вопросов", ivVoice: "🎙 Голосовой ответ — только в боте", ivDelay: "Ответ сохранён. Следующий вопрос задерживается — нажмите «Продолжить».",
      ivYou: "Вы", ivHr: "Отдел кадров", ivTooLong: "Ответ не длиннее 1500 символов.",
      aiTitle: "Заключение AI", aiHint: "Рекомендация AI — решение за вами.",
      aiNone: "С кандидатом не было AI-беседы.", aiInvite: "🤖 Пригласить к беседе", aiEval: "🧠 Оценить анкету",
      aiEvalRun: "AI оценивает… (20–60 секунд)",
      aiWaiting: "Кандидат отвечает: {0} ответов", aiPending: "Идёт оценка — обновите чуть позже.",
      aiRefresh: "🔄 Обновить", aiRe: "🔄 Переоценить", aiReQ: "Переоценить кандидата с помощью AI?",
      aiStrengths: "Сильные стороны", aiRisks: "Риски", aiContra: "Противоречия",
      aiQuestions: "Спросите на собеседовании", aiTranscript: "Переписка ({0} ответов)", aiResume: "Резюме",
      aiManip: "Кандидат пытался повлиять на оценку — обратите внимание.",
      aiMore: "Подробнее: критерии и вопросы", aiConf: "Данных: {0}", aiOff: "Кандидат {0} раз уходил от темы.",
      aiOffTag: "не по теме",
      rec_trial: "🧪 Можно взять на испытание", rec_invite: "📞 Пригласите на собеседование", rec_clarify: "❓ Сначала уточните", rec_reject: "⛔ Не подходит",
      conf_high: "достаточно", conf_medium: "средне", conf_low: "мало",
      aiFb: "AI оценил верно?", aiFbYes: "👍 Да", aiFbNo: "👎 Нет", aiFbThanks: "Спасибо — отзыв сохранён.",
      aiErr: "Ошибка последней попытки: {0}", aiModel: "{0} · {1}", aiVoice: "голосом",
      vStrong: "🔥 Сильный", vPossible: "🤔 Можно рассмотреть", vWeak: "⚠️ Слабый",
      sortNew: "🕒 Новые", sortScore: "🤖 По баллу", sortStrong: "🔥 Сильные",
      tPool: "🧲 Резерв кандидатов", hPool: "Хорошие, но не принятые · пригласить на вакансию",
      poolVac: "Вакансия", poolAll: "— Выберите вакансию —", poolHint: "Кандидаты с баллом AI {0}+ или ⭐, не принятые на работу. При выборе вакансии — сортировка по соответствию.",
      poolInvite: "📨 Отправить приглашение ({0})", poolPickVac: "Сначала выберите вакансию.", poolPickOne: "Отметьте хотя бы одного кандидата.",
      poolQ: "Отправить {0} кандидатам приглашение на «{1}»?", poolRes: "Отправлено: {0} · пропущено: {1} · не доставлено: {2}",
      poolMatch: "соответствие {0}%", inv_sent: "📨 приглашён", inv_interested: "✅ интересно", inv_declined: "❌ отказался", inv_failed: "⚠️ не доставлено",
      poolEmpty: "В резерве нет подходящих кандидатов", poolEmptyH: "Здесь собираются кандидаты с оценкой AI или отмеченные ⭐.",
      tAi: "🤖 Настройки AI", hAi: "Claude · ChatGPT · Gemini, ключ, модель, критерии",
      stOn: "AI работает", stOff: "AI выключен", stNo: "AI не подключён", stOnH: "{0} · {1}",
      stNoH: "Выберите провайдера ниже и вставьте ключ (API key) — он будет проверен автоматически.",
      master: "AI включён", masterH: "Беседа, оценка, резерв и аналитика для директора",
      provs: "Провайдеры", active: "Активный", makeActive: "Сделать активным", keyNone: "Ключ не введён",
      keyEnv: "из окружения сервера", keyDb: "введён в приложении", keyPh: "Вставьте API-ключ ({0})",
      connect: "🔗 Подключить", connecting: "Проверка…", connected: "Подключено ✅ · моделей: {0}",
      keyDel: "🗑 Удалить ключ", keyDelQ: "Удалить ключ {0}?", keyChange: "🔑 Сменить ключ",
      getKey: "Получить ключ ↗", test: "🧪 Проверить", testOk: "Работает ✅ · {0} мс", model: "Модель", modelSaved: "Модель сохранена ✅",
      voiceNote: "🎙 распознаёт голос",
      ivSet: "Отборочная беседа", ivOn: "Беседа с кандидатом", ivOnH: "После анкеты задаются вопросы",
      ivAuto: "Автоприглашение", ivAutoH: "Если выключено — приглашает только HR вручную",
      ivAutoStart: "AI сам начинает беседу", ivAutoStartH: "Сразу после анкеты AI анализирует её и отправляет первый вопрос по должности",
      tChats: "💬 AI-беседы", hChats: "Что написал кандидат, вопросы AI и балл соответствия",
      chAll: "Все", chUnread: "Новые", chActive: "В беседе", chEvaluated: "Оценены", chStrong: "🔥 Сильные", chNone: "Без AI",
      chEmpty: "Пока бесед нет", chEmptyH: "Как только кандидат подаст анкету, AI сам начнёт беседу — она появится здесь.",
      chNotFound: "Ничего не найдено",
      chOff: "AI выключен или не подключён — с новыми кандидатами беседа не начнётся. Администратору нужно проверить «🤖 Настройки AI».",
      chApp: "Анкета", chAppSent: "Анкета отправлена", chFull: "Полная анкета ›", chAiWho: "🤖 AI · отдел кадров", chAiShort: "AI",
      chAnalysis: "AI проанализировал анкету", chFit: "Предварительное соответствие (только по анкете)", chGaps: "Уточнить в беседе",
      chPlan: "План вопросов", chInvited: "Приглашение отправлено — кандидат ещё не начал",
      chWaitCand: "Ждём ответа кандидата · {0}/{1}", chStuck: "Кандидат ответил, но AI не смог написать следующий вопрос.",
      chResume: "🔄 Повторить запрос к AI", chClose: "⏹ Завершить",
      chCloseQ: "Завершить беседу? Оценка будет по уже данным ответам, кандидату придёт благодарность.",
      chEvaluating: "AI оценивает ответы…", chScore: "Уровень соответствия", chNoIv: "С этим кандидатом не было AI-беседы",
      chExpired: "Беседа закрыта", chFinished: "Беседа завершена", chReject: "❌ Отклонить", chMsg: "✉️ Сообщение",
      chMsgPh: "Напишите кандидату…", chMsgOk: "Сообщение отправлено ✅", chRejTitle: "❌ HR · ответ об отказе",
      chYesterday: "вчера", chTurns: "{0} ответов", chVoice: "голосом", chLive: "AI печатает…",
      aiOpenChat: "💬 Как чат",
      voiceOn: "Голосовые ответы", voiceOnH: "Нужен ключ ChatGPT, Groq или Gemini (Claude не принимает аудио)",
      ecoT: "Экономия токенов", eco: "💰 Экономный режим",
      ecoH: "Беседа с кандидатом идёт на дешёвой быстрой модели, ответы короче — расход в разы меньше. Оценка остаётся на основной модели.",
      fastModel: "⚡ Модель для беседы (экономный режим)", fastMain: "— основная модель —", fastSaved: "Модель беседы сохранена ✅",
      tokLimit: "Месячный лимит токенов", tokLimitH: "При достижении лимита AI останавливается до конца месяца (анкеты и бот работают).",
      tokUnlim: "Без лимита", tokUsed: "В этом месяце: {0} / {1} токенов", tokUsedNo: "В этом месяце: {0} токенов", tokOver: "Лимит исчерпан — AI остановлен",
      tokOwn: "Другое…", tokPh: "Например: 2000000",
      uTokens: "Токены", uWhere: "Куда уходят токены",
      p_interview: "💬 Вопросы беседы", p_evaluate: "🧠 Оценка", p_report: "📊 Аналитика директора", p_voice: "🎙 Голос → текст", p_test: "🧪 Проверка",
      dirOn: "Ежемесячная аналитика директору", dirOnH: "1-го числа в 09:00",
      maxQ: "Количество вопросов", strongT: "Порог «сильного кандидата»", poolT: "Порог резерва", limit: "Лимит в месяц (бесед)",
      save: "💾 Сохранить", saved: "Сохранено ✅", rubrics: "Критерии по должностям", rubricsH: "AI оценивает кандидатов по этим требованиям.",
      rubricCommon: "🌐 Общие (все должности)", rubricPh: "Например: знание рецептурных препаратов, работа с кассой, готовность к сменам…",
      rubricSet: "критерии заданы", rubricEmpty: "не задано",
      usage: "Расход за месяц", uCalls: "Запросы", uCost: "Расход (Claude)", uIv: "Беседы", uAcc: "Точность AI",
      uLastErr: "Последняя ошибка ({0}): {1}", privacy: "Конфиденциальность: в AI не передаются ФИО, телефон, адрес, пол, возраст, семейное положение, дети, судимость и фото. Ключи хранятся в базе и никому полностью не показываются.",
      tDirAi: "🧠 AI-аналитика", hDirAi: "Кто уходит и почему · динамика штрафов",
      drNone: "Аналитика за этот месяц ещё не составлена", drBuild: "🧠 Составить", drRebuild: "🔄 Пересоставить",
      drBuilding: "AI готовит… (30–90 секунд)", drNotReady: "AI не подключён — администратор должен ввести ключ в «🤖 Настройки AI».",
      drRisk: "Филиалы, требующие внимания", drRecs: "Рекомендации", drTable: "По филиалам",
      drLeft: "Ушли", drHired: "Приняты", drFines: "Штрафы", drApps: "Анкеты", drPrev: "прошлый месяц: {0}",
      drHead: "Штат", drFoot: "{0} · {1}", drMonths: ["Янв", "Фев", "Мар", "Апр", "Май", "Июн", "Июл", "Авг", "Сен", "Окт", "Ноя", "Дек"],
    },
  };
  const A = (key, ...args) => {
    const L = (G() && G().lang()) || "uz";
    let s = (AX[L] && AX[L][key]) || AX.uz[key];
    if (s === undefined) return key;
    if (Array.isArray(s)) return s;
    args.forEach((a, i) => { s = s.replace(`{${i}}`, a); });
    return s;
  };
  const h = (...a) => G().h(...a);
  const api = (...a) => G().api(...a);
  const VERDICT = { strong: "vStrong", possible: "vPossible", weak: "vWeak" };
  const toneOf = (v) => ({ strong: "ok", possible: "warn", weak: "off" }[v] || "");

  /** Ball halqasi (0–100). */
  function ring(score, verdict) {
    const s = Math.max(0, Math.min(100, Number(score) || 0));
    return h("div", { class: "ai-ring " + (verdict || ""), style: `--p:${s}`, role: "img", "aria-label": `${s}/100` },
      h("b", null, String(s)), h("span", null, "/100"));
  }
  /** Ro'yxatdagi ball belgisi. */
  function scorePill(a) {
    if (a.ai_score === null || a.ai_score === undefined) {
      if (a.ai_status === "invited" || a.ai_status === "active") return h("span", { class: "ai-pill wait", "aria-label": "AI" }, "💬");
      if (a.ai_status === "finished") return h("span", { class: "ai-pill wait", "aria-label": "AI" }, "…");
      return null;
    }
    return h("span", { class: "ai-pill " + (a.ai_verdict || ""), "aria-label": `AI ${a.ai_score}/100` }, String(a.ai_score));
  }
  function bullets(icon, title, items, cls) {
    if (!items || !items.length) return null;
    return h("div", { class: "ai-block " + (cls || "") },
      h("div", { class: "ai-bt" }, h("span", { "aria-hidden": "true" }, icon), h("span", null, title)),
      h("ul", null, ...items.map((x) => h("li", null, x))));
  }
  const offTag = (m) => m.kind === "off_topic" ? h("span", { class: "b-off" }, A("aiOffTag")) : null;
  function bubbles(messages, hr) {
    return h("div", { class: "chat" }, ...messages.map((m) => h("div", { class: "bubble " + (m.role === "ai" ? "in" : "out") },
      h("div", { class: "b-who" }, m.role === "ai" ? A("ivHr") : A("ivYou") + (m.voice ? " · 🎙 " + A("aiVoice") : ""), hr ? offTag(m) : null),
      h("div", { class: "b-tx", "data-raw": "1" }, m.text))));
  }
  function busyBtn(label, cls, fn, opts = {}) {
    return h("button", { class: "btn " + (cls || ""), type: "button", onclick: async (ev) => {
      const el = ev.currentTarget;
      if (opts.confirm && !(await G().ask(opts.confirm))) return;
      el.disabled = true;
      const old = el.textContent;
      if (opts.busy) el.textContent = opts.busy;
      try { await fn(); G().haptic("success"); }
      catch (e) { G().toast(e.message, true); }
      finally { if (el.isConnected) { el.disabled = false; el.textContent = old; } }
    } }, label);
  }

  // =====================================================================
  //                      NOMZOD: HR BO'LIMI SAVOLLARI
  // =====================================================================
  P.routes.interview = async () => {
    const g = G();
    const content = h("div", { class: "iv-page" });
    g.mount(g.pageHead("#/", "🤖", A("ivTitle"), A("ivSub")), content);
    content.append(h("div", { class: "skeleton" }), h("div", { class: "skeleton" }));
    let data;
    try { data = await api("GET", "/interview", undefined, { fresh: true }); } catch (e) { return g.renderError(e); }
    drawChat(content, data.interview);
  };

  function drawChat(box, iv, opts = {}) {
    const g = G();
    g.hideMain();
    if (!iv) { box.replaceChildren(g.emptyState("💬", A("ivNone"), A("ivNoneH"))); return; }
    const nodes = [];
    if (iv.status === "active" || iv.status === "invited") {
      const pct = Math.min(100, Math.round(((iv.turns || 0) / (iv.max || 7)) * 100));
      nodes.push(h("div", { class: "ai-progress", role: "progressbar", "aria-valuenow": String(pct), "aria-valuemin": "0", "aria-valuemax": "100" },
        h("div", { class: "bar" }, h("i", { style: `width:${pct}%` })), h("span", null, A("ivProgress", iv.turns || 0, iv.max || 7))));
    }
    if (iv.can_answer && !iv.messages.length) {
      nodes.push(h("div", { class: "ai-intro" }, h("div", { class: "big", "aria-hidden": "true" }, "💬"),
        h("h3", null, A("ivStartT")), h("p", null, A("ivStartH"))));
      box.replaceChildren(...nodes);
      g.setMain(A("ivStart"), () => startChat(box));
      return;
    }
    const chat = bubbles(iv.messages);
    const typing = h("div", { class: "bubble in typing", hidden: true, "aria-live": "polite" },
      h("div", { class: "b-who" }, A("ivHr")), h("div", { class: "dots", "aria-label": A("ivTyping") }, h("i"), h("i"), h("i")));
    chat.append(typing);
    nodes.push(chat);
    if (!iv.can_answer) {
      const closed = iv.status === "expired" && !iv.turns;
      nodes.push(h("div", { class: "notice ok", style: "margin-top:14px" },
        h("b", null, closed ? A("ivExpired") : A("ivDone")), closed ? null : h("div", null, A("ivDoneH"))));
      box.replaceChildren(...nodes);
      scrollEnd();
      return;
    }
    if (iv.waiting || opts.delayed) {
      nodes.push(g.hintBox(A("ivDelay"), "⏳"));
      box.replaceChildren(...nodes);
      g.setMain(A("ivContinue"), () => startChat(box));
      scrollEnd();
      return;
    }
    const ta = h("textarea", { class: "field composer-ta", maxlength: 1500, rows: 1, placeholder: A("ivPh"), enterkeyhint: "send",
                               "aria-label": A("ivPh") });
    const send = h("button", { class: "send-btn", type: "button", "aria-label": A("ivSend") }, g.icon("send"));
    const grow = () => { ta.style.height = "auto"; ta.style.height = Math.min(ta.scrollHeight, 160) + "px"; };
    ta.addEventListener("input", grow);
    const submit = async () => {
      const text = ta.value.trim();
      if (!text) return ta.focus();
      if (text.length > 1500) return g.toast(A("ivTooLong"), true);
      send.disabled = true; ta.disabled = true;
      typing.before(h("div", { class: "bubble out pending" }, h("div", { class: "b-who" }, A("ivYou")), h("div", { class: "b-tx", "data-raw": "1" }, text)));
      typing.hidden = false;
      scrollEnd();
      try {
        const r = await api("POST", "/interview/answer", { text });
        g.haptic("light");
        drawChat(box, r.interview, { delayed: r.delayed });
        if (!r.finished && !r.delayed) setTimeout(() => { const t = box.querySelector(".composer-ta"); if (t) t.focus(); }, 60);
      } catch (e) {
        typing.hidden = true;
        const pend = box.querySelector(".bubble.pending");
        if (pend) pend.remove();
        send.disabled = false; ta.disabled = false;
        g.toast(e.message, true);
        if (e.status === 409) {
          const d = await api("GET", "/interview", undefined, { fresh: true }).catch(() => null);
          if (d) drawChat(box, d.interview);
        }
      }
    };
    send.addEventListener("click", submit);
    ta.addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); submit(); } });
    nodes.push(h("div", { class: "composer" }, ta, send),
      h("div", { class: "composer-foot" }, h("span", null, A("ivVoice")),
        h("button", { class: "link-btn small", type: "button", onclick: async () => {
          if (!(await g.ask(A("ivFinishQ")))) return;
          try { const r = await api("POST", "/interview/finish"); drawChat(box, r.interview); } catch (e) { g.toast(e.message, true); }
        } }, A("ivFinish"))));
    box.replaceChildren(...nodes);
    scrollEnd();
  }
  function scrollEnd() { setTimeout(() => window.scrollTo({ top: document.body.scrollHeight, behavior: "smooth" }), 40); }
  async function startChat(box) {
    const g = G();
    const t = h("div", { class: "bubble in typing" }, h("div", { class: "b-who" }, A("ivHr")),
      h("div", { class: "dots", "aria-label": A("ivTyping") }, h("i"), h("i"), h("i")));
    (box.querySelector(".chat") || box).append(t);
    scrollEnd();
    try {
      const r = await api("POST", "/interview/start");
      drawChat(box, r.interview);
    } catch (e) {
      g.toast(e.message, true);
      const d = await api("GET", "/interview", undefined, { fresh: true }).catch(() => null);
      if (d) drawChat(box, d.interview, { delayed: e.status === 503 });
      else t.remove();
    }
  }

  // =====================================================================
  //                      HR: ARIZADAGI AI KARTASI
  // =====================================================================
  function appCard(aid) {
    const wrap = h("div", { class: "ai-card-wrap" });
    const load = async (fresh) => {
      try {
        const d = await api("GET", `/hr/applications/${aid}/ai`, undefined, { fresh: !!fresh });
        wrap.replaceChildren(...[draw(d)].filter(Boolean));
      } catch (_) { /* AI kartasi ixtiyoriy — sahifaning qolgani ishlayversin */ }
    };
    const post = async (path, body) => wrap.replaceChildren(...[draw(await api("POST", `/hr/applications/${aid}/ai/${path}`, body))].filter(Boolean));
    load();
    return wrap;

    function draw(d) {
      const U_ = U();
      if (!d.enabled) return null;
      const head = (right) => h("div", { class: "sec-head" }, h("span", { class: "sec-ic", "aria-hidden": "true" }, "🤖"),
        h("span", { class: "sec-t" }, A("aiTitle")), right || null,
        h("button", { class: "link-btn small ch-open", type: "button", onclick: () => G().go(`#/hr/chat/${aid}`) }, A("aiOpenChat")));
      const evalBtn = (label, confirm) => busyBtn(label, "secondary", () => post("evaluate"), { confirm, busy: A("aiEvalRun") });
      const inviteBtn = () => busyBtn(A("aiInvite"), "", () => post("invite"));
      if (!d.status) {
        if (!d.can_invite && !d.can_evaluate) return null;
        return h("section", { class: "sec ai-sec" }, head(),
          h("div", { class: "sec-hint" }, A("aiNone")),
          h("div", { class: "card-actions wrap" }, d.can_invite ? inviteBtn() : null, d.can_evaluate ? evalBtn(A("aiEval")) : null));
      }
      const answers = (d.messages || []).filter((m) => m.role !== "ai" && !m.kind).length;   // savol / mavzudan tashqari — javob emas
      const transcript = d.messages && d.messages.length ? h("details", { class: "ai-tr" },
        h("summary", null, A("aiTranscript", answers)), bubbles(d.messages, true)) : null;
      if (d.status !== "evaluated") {
        const text = d.status === "finished" ? A("aiPending") : d.status === "expired" ? d.status_label : A("aiWaiting", d.turns || 0);
        return h("section", { class: "sec ai-sec" }, head(U_.badge(d.status_label, d.status === "expired" ? "off" : "warn")),
          h("div", { class: "sec-hint" }, text),
          d.error ? h("div", { class: "notice" }, A("aiErr", d.error)) : null, transcript,
          h("div", { class: "card-actions wrap" },
            h("button", { class: "btn secondary", type: "button", onclick: () => load(true) }, A("aiRefresh")),
            d.can_invite ? inviteBtn() : null, d.can_evaluate ? evalBtn(A("aiEval")) : null));
      }
      return h("section", { class: "sec ai-sec" }, head(U_.badge(A(VERDICT[d.verdict] || "vPossible"), toneOf(d.verdict))),
        ...reportNodes(d), transcript, feedbackRow(d, (body) => post("feedback", body)),
        h("div", { class: "ai-foot" }, h("span", null, A("aiModel", d.model || d.provider || "AI", U_.dt(d.evaluated_at))),
          d.can_evaluate ? evalBtn(A("aiRe"), A("aiReQ")) : null));
    }
  }
  /** Baholash hisoboti — ixcham: ball + tavsiya + bir gaplik xulosa, 3 tadan kuchli/xavfli
   *  tomon; mezonlar, HR savollari va rezyume «Batafsil» ichida (HR telefonda tez o'qiydi). */
  function reportNodes(d) {
    const r = d.report || {};
    const crit = (r.criteria || []).map((c) => {
      const v = c.score === null || c.score === undefined ? null : c.score;
      return h("div", { class: "crit" },
        h("div", { class: "crit-row" }, h("span", { class: "crit-l" }, c.label || c.key),
          h("span", { class: "crit-v" }, v === null ? "—" : `${v}/10`)),
        h("div", { class: "crit-bar" }, h("i", { style: `width:${(v || 0) * 10}%`, class: v >= 7 ? "hi" : v >= 4 ? "mid" : "lo" })),
        c.evidence ? h("div", { class: "crit-q", "data-raw": "1" }, `«${c.evidence}»`) : null,
        c.comment ? h("div", { class: "crit-c" }, c.comment) : null);
    });
    const head = r.headline || r.summary;   // eski hisobotlarda headline yo'q
    const more = [
      r.headline && r.summary ? h("p", { class: "ai-why" }, r.summary) : null,
      crit.length ? h("div", { class: "crits" }, ...crit) : null,
      bullets("❓", A("aiQuestions"), r.hr_questions, "ask"),
      r.resume_notes ? h("div", { class: "ai-block" }, h("div", { class: "ai-bt" }, h("span", { "aria-hidden": "true" }, "📄"), h("span", null, A("aiResume"))),
        h("p", null, r.resume_notes)) : null,
    ].filter(Boolean);
    return [
      h("div", { class: "ai-top" }, ring(d.score, d.verdict),
        h("div", { class: "ai-sum" },
          r.recommendation ? h("div", { class: "ai-rec " + r.recommendation }, A("rec_" + r.recommendation)) : null,
          head ? h("p", { class: "ai-head" }, head) : null,
          h("div", { class: "ai-disc" }, U().join(r.confidence ? A("aiConf", A("conf_" + r.confidence)) : null, A("aiHint"))))),
      r.manipulation_attempt ? h("div", { class: "notice" }, "🛡 " + A("aiManip")) : null,
      d.offtopic ? h("div", { class: "notice" }, "💬 " + A("aiOff", d.offtopic)) : null,
      bullets("✅", A("aiStrengths"), r.strengths, "good"),
      bullets("⚠️", A("aiRisks"), r.risks, "bad"),
      bullets("🔀", A("aiContra"), r.contradictions, "bad"),
      more.length ? h("details", { class: "ai-more" }, h("summary", null, A("aiMore")), ...more) : null,
    ].filter(Boolean);
  }
  /** «AI to'g'ri baholadimi?» 👍/👎 — aniqlik statistikasi uchun. */
  function feedbackRow(d, send) {
    return h("div", { class: "ai-fb" }, h("span", null, A("aiFb")),
      h("div", { class: "chips" }, ...[["correct", A("aiFbYes")], ["wrong", A("aiFbNo")]].map(([val, label]) =>
        h("button", { class: "chip-opt" + (d.feedback === val ? " selected" : ""), type: "button",
                      "aria-pressed": d.feedback === val ? "true" : "false",
                      onclick: async () => {
                        try { await send({ value: val }); G().toast(A("aiFbThanks")); }
                        catch (e) { G().toast(e.message, true); }
                      } }, label))));
  }

  // =====================================================================
  //          HR: 💬 NOMZODLAR CHATLARI (Telegram'dagi chatlar ro'yxati kabi)
  // =====================================================================
  const CHAT = { filter: "all", q: "", timer: null };
  const FILTERS = [["all", "chAll"], ["unread", "chUnread"], ["active", "chActive"], ["evaluated", "chEvaluated"],
                   ["strong", "chStrong"], ["none", "chNone"]];
  /** Toshkent vaqti bo'yicha «bugun» (server vaqtlari ham Toshkentda). */
  const tkToday = (shift = 0) => new Date(Date.now() + 5 * 3600e3 - shift * 864e5).toISOString().slice(0, 10);
  /** Telegram kabi: bugun — 14:05, kecha — «kecha», shu yil — 12.03, aks holda 12.03.25. */
  function when(s) {
    if (!s) return "";
    const day = String(s).slice(0, 10);
    if (day === tkToday()) return String(s).slice(11, 16);
    if (day === tkToday(1)) return A("chYesterday");
    const [y, m, d] = day.split("-");
    return y === tkToday().slice(0, 4) ? `${d}.${m}` : `${d}.${m}.${y.slice(2)}`;
  }
  const hm = (s) => (s ? String(s).slice(11, 16) : "");
  const toneIdx = (seed) => (Array.from(String(seed || "?")).reduce((a, c) => (a * 31 + c.codePointAt(0)) >>> 0, 7) % 8) + 1;
  function avatar(name, live, big) {
    return h("span", { class: `ch-av tone-${toneIdx(name)}` + (big ? " big" : ""), "aria-hidden": "true" },
      U().initials(name), live ? h("i", { class: "ch-live" }) : null);
  }
  function stopPoll() { if (CHAT.timer) { clearTimeout(CHAT.timer); CHAT.timer = null; } }
  /** Sahifa ochiq turgan paytda jim yangilash (boshqa sahifaga o'tilsa — to'xtaydi). */
  function poll(hash, ms, fn) {
    stopPoll();
    CHAT.timer = setTimeout(async () => {
      CHAT.timer = null;
      if (location.hash !== hash) return;
      if (document.hidden) return poll(hash, ms, fn);
      try { await fn(); } catch (_) { poll(hash, ms * 2, fn); }
    }, ms);
  }

  function chatRow(it) {
    const U_ = U();
    const last = it.last || {};
    let preview;
    if (last.role === "ai") preview = [h("span", { class: "ch-who" }, A("chAiShort") + ": "), last.text];
    else if (last.role === "candidate") preview = [last.voice ? "🎙 " : "", last.text];
    else if (it.iid) preview = [h("span", { class: "ch-who" }, it.ai_status_label || "")];
    else preview = [h("span", { class: "ch-who" }, "📄 " + A("chAppSent"))];
    const tag = it.app_status && it.app_status !== "new"
      ? h("span", { class: "ch-tag" + (it.app_status === "rejected" ? " off" : it.app_status === "accepted" ? " ok" : "") },
        it.app_status_label) : null;
    const score = it.score !== null && it.score !== undefined
      ? h("span", { class: "ai-pill " + (it.verdict || ""), "aria-label": `${A("chScore")} ${it.score}/100` }, String(it.score))
      : it.awaiting_ai && it.error ? h("span", { class: "ch-warn", "aria-label": A("chStuck") }, "!") : null;
    return h("button", { class: "row ch-row" + (it.unread ? " unread" : ""), type: "button",
                         onclick: () => G().go(`#/hr/chat/${it.aid}`) },
      avatar(it.full_name, it.ai_status === "active" || it.awaiting_ai),
      h("span", { class: "ch-body" },
        h("span", { class: "ch-top" },
          h("span", { class: "ch-name" }, it.full_name || "—", it.favorite ? h("span", { class: "ch-star", "aria-hidden": "true" }, " ★") : null),
          h("span", { class: "ch-time" }, when(it.at))),
        h("span", { class: "ch-sub" }, h("span", { class: "ch-pos" }, U_.join(it.position, it.branch) || `#${it.aid}`), tag),
        h("span", { class: "ch-bot" }, h("span", { class: "ch-prev", "data-raw": "1" }, ...preview),
          score, it.unread ? h("span", { class: "ch-unread", "aria-label": `+${it.unread}` }, String(it.unread)) : null)));
  }

  async function chatList(box) {
    const g = G();
    const U_ = U();
    const hash = location.hash;
    const listBox = h("div");
    const chipsBox = h("div", { class: "ch-filters", role: "tablist" });
    const load = async (silent) => {
      const d = await api("GET", `/hr/ai-chats${U_.qs({ filter: CHAT.filter, q: CHAT.q })}`, undefined, { fresh: true });
      const c = d.counts || {};
      U_.fill(chipsBox, ...FILTERS.filter(([k]) => k === "all" || k === CHAT.filter || c[k]).map(([k, key]) =>
        h("button", { class: "ch-chip" + (k === CHAT.filter ? " on" : ""), type: "button", role: "tab",
                      "aria-selected": k === CHAT.filter ? "true" : "false",
                      onclick: () => { CHAT.filter = k; g.haptic("light"); load(); } },
          A(key), c[k] ? h("span", { class: "n" }, String(c[k])) : null)));
      const nodes = [d.ai && !d.ai.ready ? U_.notice(A("chOff")) : null];
      if (!d.items.length) {
        nodes.push(g.emptyState("💬", A(CHAT.q ? "chNotFound" : "chEmpty"), CHAT.q || CHAT.filter !== "all" ? null : A("chEmptyH")));
      } else nodes.push(h("div", { class: "list ch-list" }, ...d.items.map(chatRow)));
      U_.fill(listBox, ...nodes);
      if (!silent) listBox.classList.remove("loading");
      poll(hash, 15000, () => load(true));
    };
    U_.fill(box, U_.searchBar(CHAT.q, (v) => { CHAT.q = v; listBox.classList.add("loading"); load(); }), chipsBox, listBox);
    await load();
  }

  /** Nomzod tomonidagi «📄 Ariza» pufakchasi — u anketada nima yozgani. */
  function appBubble(app) {
    const U_ = U();
    const rows = [["💼", U_.join(app.position, app.position_extra)], ["🏢", app.branch], ["⏳", app.exp_years],
      ["🎓", app.education], ["🌍", app.languages], ["💻", app.computer_level],
      ["💰", app.expected_salary || app.prev_salary], ["🕒", app.shift], ["🌆", U_.join(app.city, app.district)],
      ["✍️", app.reason]].filter(([, v]) => v);
    return h("div", { class: "bubble in ch-appb" },
      h("div", { class: "b-who" }, app.full_name || "—"),
      h("div", { class: "ch-app-t" }, "📄 " + A("chApp") + ` #${app.id}`),
      h("div", { class: "ch-kv" }, ...rows.map(([k, v]) => h("div", { class: "ch-kv-r" },
        h("span", { class: "k", "aria-hidden": "true" }, k), h("span", { class: "v", "data-raw": "1" }, String(v))))),
      h("div", { class: "b-foot" }, h("button", { class: "link-btn small", type: "button",
        onclick: () => G().go(`#/hr/app/${app.id}`) }, A("chFull")), h("span", { class: "b-time" }, hm(app.created_at))));
  }
  /** «🧠 AI arizani tahlil qildi» — suhbatdan oldingi dastlabki xulosa (faqat HR ko'radi). */
  function analysisCard(an) {
    const fit = Number.isFinite(an.fit) ? Math.max(0, Math.min(100, an.fit)) : null;
    const tone = fit === null ? "" : fit >= 70 ? "hi" : fit >= 45 ? "mid" : "lo";
    const list = (icon, title, items) => items && items.length ? h("div", { class: "ch-an-b" },
      h("div", { class: "ch-an-bt" }, icon + " " + title), h("ul", null, ...items.map((x) => h("li", null, x)))) : null;
    return h("div", { class: "ch-an" },
      h("div", { class: "ch-an-h" }, h("span", { "aria-hidden": "true" }, "🧠"), h("b", null, A("chAnalysis"))),
      fit !== null ? h("div", { class: "ch-fit" }, h("div", { class: "crit-row" }, h("span", null, A("chFit")),
        h("b", { class: "ch-fit-v " + tone }, `${fit}%`)),
        h("div", { class: "crit-bar" }, h("i", { class: tone, style: `width:${fit}%` }))) : null,
      an.summary ? h("p", { class: "ch-an-s" }, an.summary) : null,
      list("🔎", A("chGaps"), an.gaps), list("🗺", A("chPlan"), an.plan));
  }
  const sysPill = (text, cls) => h("div", { class: "ch-sys" + (cls ? " " + cls : "") }, h("span", null, text));
  function msgBubble(m, name) {
    const ai_ = m.role === "ai";
    return h("div", { class: "bubble " + (ai_ ? "out ai" : "in") },
      h("div", { class: "b-who" }, ai_ ? A("chAiWho") : U().join(name, m.voice ? "🎙 " + A("chVoice") : null), offTag(m)),
      h("div", { class: "b-tx", "data-raw": "1" }, m.text),
      h("div", { class: "b-foot" }, h("span", { class: "b-time" }, hm(m.at))));
  }
  const typingBubble = () => h("div", { class: "bubble out ai typing", "aria-live": "polite" },
    h("div", { class: "b-who" }, A("chAiWho")), h("div", { class: "dots", "aria-label": A("chLive") }, h("i"), h("i"), h("i")));

  async function hrChat(aid) {
    const g = G();
    const U_ = U();
    const hash = location.hash;
    stopPoll();
    const content = U_.page("#/hr/chats", "💬 " + A("tChats").replace(/^💬\s*/, ""), `#${aid}`);
    let d;
    try { d = await api("GET", `/hr/ai-chats/${aid}`, undefined, { fresh: true }); } catch (e) { return g.renderError(e); }
    const sig = (x) => JSON.stringify([x.app.status, x.ai.status, (x.ai.messages || []).length, x.ai.score, x.ai.error,
                                       x.ai.awaiting_ai, x.ai.analysis ? 1 : 0]);
    let last = sig(d);
    const redraw = async (fresh) => {
      if (fresh) d = await api("GET", `/hr/ai-chats/${aid}`, undefined, { fresh: true });
      last = sig(d);
      draw();
    };
    const call = async (path, body) => {
      const r = await api("POST", `/hr/applications/${aid}/${path}`, body);
      await redraw(true);
      return r;
    };
    draw(true);

    function draw(first) {
      const app = d.app;
      const iv = d.ai || {};
      const msgs = iv.messages || [];
      const open = iv.status === "invited" || iv.status === "active";
      if (first) {
        g.mount(g.pageHead("#/hr/chats", avatar(app.full_name, false, true), app.full_name || "—",
          U_.join(app.position, app.branch)), content);
      }

      // --- Holat qatori ---
      const appTone = { new: "warn", waiting: "warn", rejected: "off" }[app.status] || "";
      const strip = h("div", { class: "ch-strip" }, U_.badge(app.status_label || app.status, appTone),
        iv.status ? U_.badge(iv.status_label, iv.status === "expired" ? "off" : iv.status === "evaluated" ? "ok" : "warn") : null,
        iv.status && open ? h("span", { class: "ch-prog" }, A("chTurns", `${iv.turns || 0}/${iv.max || 7}`)) : null,
        iv.score !== null && iv.score !== undefined
          ? h("span", { class: "ai-pill " + (iv.verdict || "") }, `${iv.score}/100`) : null);

      // --- Yozishma ---
      const chat = h("div", { class: "chat ch-chat" + (first ? "" : " static") });
      chat.append(sysPill(`📄 ${A("chAppSent")} · ${U_.dt(app.created_at)}`), appBubble(app));
      if (iv.analysis) chat.append(analysisCard(iv.analysis));
      if (iv.status && !msgs.length && iv.status === "invited" && !iv.awaiting_ai) chat.append(sysPill("📨 " + A("chInvited")));
      msgs.forEach((m) => chat.append(msgBubble(m, app.full_name)));
      if (iv.awaiting_ai || (open && !msgs.length && iv.status === "active")) {
        if (iv.error) {
          chat.append(h("div", { class: "ch-stuck" }, h("div", null, "⚠️ " + A("chStuck")),
            h("div", { class: "muted" }, iv.error),
            iv.can_resume ? busyBtn(A("chResume"), "secondary", () => call("ai/resume")) : null));
        } else chat.append(typingBubble());
      } else if (open && msgs.length) {
        chat.append(sysPill("⏳ " + A("chWaitCand", iv.turns || 0, iv.max || 7)));
      }
      if (iv.status === "finished") chat.append(sysPill("🏁 " + A("chFinished")), typingBubble());
      if (iv.status === "expired") chat.append(sysPill("🔒 " + A("chExpired")));
      if (!iv.status) chat.append(sysPill(iv.enabled === false ? A("chOff") : A("chNoIv"), "muted"));
      if (app.status === "rejected" && app.hr_comment) {
        chat.append(h("div", { class: "bubble out hr" }, h("div", { class: "b-who" }, A("chRejTitle")),
          h("div", { class: "b-tx", "data-raw": "1" }, app.hr_comment),
          h("div", { class: "b-foot" }, h("span", { class: "b-time" }, hm(app.handled_at)))));
      }

      // --- Eng pastda: moslik darajasi (ball) ---
      const score = iv.status === "evaluated" ? h("section", { class: "sec ai-sec ch-score" },
        h("div", { class: "sec-head" }, h("span", { class: "sec-ic", "aria-hidden": "true" }, "🎯"),
          h("span", { class: "sec-t" }, A("chScore")), U_.badge(A(VERDICT[iv.verdict] || "vPossible"), toneOf(iv.verdict))),
        ...reportNodes(iv), feedbackRow(iv, (body) => call("ai/feedback", body)),
        h("div", { class: "ai-foot" }, h("span", null, A("aiModel", iv.model || iv.provider || "AI", U_.dt(iv.evaluated_at))),
          iv.can_evaluate ? busyBtn(A("aiRe"), "secondary", () => call("ai/evaluate"), { confirm: A("aiReQ"), busy: A("aiEvalRun") }) : null))
        : null;

      // --- Amallar: HR qarori shu yerning o'zida ---
      const sheet = h("div", { class: "sheet ch-sheet", hidden: true });
      const openSheet = (title, ...nodes) => {
        if (!sheet.hidden && sheet.dataset.t === title) { sheet.hidden = true; return; }
        sheet.dataset.t = title;
        U_.fill(sheet, h("div", { class: "sheet-head" }, h("b", null, title),
          h("button", { class: "sheet-x", type: "button", "aria-label": "✕", onclick: () => { sheet.hidden = true; } }, "✕")), ...nodes);
        sheet.hidden = false;
        setTimeout(() => sheet.scrollIntoView({ behavior: "smooth", block: "nearest" }), 30);
      };
      const rejectSheet = () => {
        const done = { ok: U_.T("rejected"), after: () => redraw(true), refresh: () => redraw(true) };
        const [toggle, form] = U_.withReason(U_.T("ownReason"), "secondary", U_.T("reasonPh"), "❌ " + U_.T("reject"),
          (reason) => api("POST", `/hr/applications/${aid}/reject`, { reason }), done);
        openSheet(A("chReject"), h("div", { class: "sec-hint" }, U_.T("appRejectHint")),
          h("div", { class: "options" }, ...(app.reject_templates || []).map((tpl) => U_.act(tpl.label, "secondary opt-btn",
            () => api("POST", `/hr/applications/${aid}/reject`, { template: tpl.key }), { ...done, confirm: U_.T("rejectQ") }))),
          h("div", { class: "stack" }, toggle, form));
      };
      const msgSheet = () => {
        const ta = g.textArea(3500, A("chMsgPh"));
        openSheet(A("chMsg"), ta.ta, ta.counter, h("div", { class: "stack" }, U_.act("📤 " + U_.T("send"), "", () => {
          if (!ta.ta.value.trim()) throw new Error(U_.T("bcEmpty"));
          return api("POST", `/hr/applications/${aid}/message`, { text: ta.ta.value.trim() });
        }, { ok: A("chMsgOk"), after: () => { sheet.hidden = true; } })));
        setTimeout(() => ta.ta.focus(), 60);
      };
      const btn = (label, cls, fn) => h("button", { class: "btn " + (cls || ""), type: "button", onclick: fn }, label);
      const actions = h("div", { class: "ch-actions" },
        btn("📄 " + A("chApp"), "secondary", () => g.go(`#/hr/app/${aid}`)),
        app.can_reject ? btn(A("chReject"), "secondary danger-t", rejectSheet) : null,
        iv.can_resume && !iv.error ? busyBtn(A("chResume"), "secondary", () => call("ai/resume")) : null,
        iv.can_close ? busyBtn(A("chClose"), "secondary", () => call("ai/close"), { confirm: A("chCloseQ"), busy: A("aiEvalRun") }) : null,
        iv.can_invite ? busyBtn(A("aiInvite"), "secondary", () => call("ai/invite")) : null,
        iv.can_evaluate && iv.status !== "evaluated"
          ? busyBtn(A("aiEval"), "secondary", () => call("ai/evaluate"), { busy: A("aiEvalRun") }) : null,
        app.has_tg ? btn(A("chMsg"), "secondary", msgSheet) : null);

      U_.fill(content, strip, chat, score, sheet, h("div", { class: "ch-dock" }, actions));
      if (first || open || iv.status === "finished") scrollEnd();
      // Jonli: nomzod yozsa / AI javob bersa / baho chiqsa — o'zi yangilanadi
      const live = open || iv.status === "finished" || iv.awaiting_ai;
      const tick = async () => {
        const nd = await api("GET", `/hr/ai-chats/${aid}`, undefined, { fresh: true });
        if (sig(nd) !== last) { d = nd; last = sig(d); g.haptic("light"); draw(); }
        else poll(hash, 6000, tick);
      };
      if (live) poll(hash, 6000, tick); else stopPoll();
    }
  }

  // =====================================================================
  //                      HR: 🧲 NOMZODLAR ZAXIRASI
  // =====================================================================
  async function pool(box, vid0) {
    const U_ = U();
    let vid = vid0 ? Number(vid0) : null;
    const picked = new Set();
    const draw = async () => {
      const d = await api("GET", "/hr/pool" + U_.qs({ vacancy_id: vid }), undefined, { fresh: true });
      const sel = G().select([["", A("poolAll")], ...d.vacancies.map((v) => [String(v.id), U_.join(v.title, v.branch)])], vid ? String(vid) : "");
      sel.addEventListener("change", () => { vid = sel.value ? Number(sel.value) : null; picked.clear(); U_.view(box, draw); });
      const inviteBtn = h("button", { class: "btn", type: "button", disabled: true }, A("poolInvite", 0));
      const sync = () => { inviteBtn.textContent = A("poolInvite", picked.size); inviteBtn.disabled = !picked.size || !vid; };
      inviteBtn.addEventListener("click", async () => {
        if (!vid) return G().toast(A("poolPickVac"), true);
        if (!picked.size) return G().toast(A("poolPickOne"), true);
        const v = d.vacancies.find((x) => x.id === vid) || {};
        if (!(await G().ask(A("poolQ", picked.size, v.title || "")))) return;
        inviteBtn.disabled = true;
        try {
          const r = await api("POST", "/hr/pool/invite", { vacancy_id: vid, application_ids: [...picked] });
          G().toast(A("poolRes", r.sent, r.skipped, r.failed));
          picked.clear();
          await U_.view(box, draw);
        } catch (e) { G().toast(e.message, true); sync(); }
      });
      const rows = d.items.map((it) => {
        const cb = h("input", { type: "checkbox", class: "pick", "aria-label": it.full_name || "" });
        cb.checked = picked.has(it.id);
        cb.disabled = !it.has_tg || !vid || it.invite === "interested";
        cb.addEventListener("change", () => { if (cb.checked) picked.add(it.id); else picked.delete(it.id); sync(); });
        const pill = it.score !== null && it.score !== undefined
          ? h("span", { class: "ai-pill " + (it.verdict || "") }, String(it.score)) : h("span", { class: "ai-pill fav" }, "★");
        return h("div", { class: "row pool-row" },
          vid ? h("label", { class: "pick-wrap" }, cb) : null,
          h("button", { class: "body link", type: "button", onclick: () => G().go(`#/hr/app/${it.id}`) },
            h("div", { class: "title" }, it.full_name || "—"),
            h("div", { class: "meta" }, U_.join(it.position, it.branch, it.match !== null && it.match !== undefined ? A("poolMatch", it.match) : null)),
            it.summary ? h("div", { class: "meta clamp2" }, it.summary) : null,
            it.invite ? h("div", { class: "meta" }, A("inv_" + it.invite)) : null),
          pill);
      });
      U_.fill(box, G().hintBox(A("poolHint", d.threshold), "🧲"), G().labeled(A("poolVac"), sel),
        rows.length ? h("div", { class: "list" }, ...rows) : G().emptyState("🧲", A("poolEmpty"), A("poolEmptyH")),
        rows.length && vid ? h("div", { class: "sticky-actions" }, inviteBtn) : null);
      sync();
    };
    await draw();
  }

  // =====================================================================
  //                      ADMIN: 🤖 AI SOZLAMALARI
  // =====================================================================
  const PROV_IC = { claude: "A", openai: "O", gemini: "G", groq: "⚡" };
  /** 1234567 → «1.2M», 35400 → «35k». */
  const fmtTok = (n) => { n = Number(n) || 0; return n >= 1e6 ? (n / 1e6).toFixed(n >= 1e7 ? 0 : 1).replace(/\.0$/, "") + "M"
    : n >= 1e3 ? Math.round(n / 1e3) + "k" : String(n); };
  async function admin(box, data) {
    const U_ = U();
    const g = G();
    const d = data || await api("GET", "/admin/ai", undefined, { fresh: true });
    const s = d.settings;
    const active = d.providers.find((p) => p.active) || d.providers[0];
    const redraw = (nd) => U_.view(box, () => admin(box, nd && nd.settings ? nd : null));
    const put = (body) => api("PUT", "/admin/ai/settings", body);

    // --- Holat ---
    const state = !active.key_masked ? "no" : s.ai_enabled ? "on" : "off";
    const master = g.toggleSwitch(A("master"), A("masterH"), s.ai_enabled);
    master.input.addEventListener("change", async () => {
      try { await redraw(await put({ ai_enabled: master.input.checked })); g.toast(A("saved")); }
      catch (e) { master.input.checked = !master.input.checked; g.toast(e.message, true); }
    });
    const hero = h("div", { class: "ai-status " + state },
      h("div", { class: "ai-st-ic", "aria-hidden": "true" }, state === "on" ? "✅" : state === "off" ? "⏸" : "⚠️"),
      h("div", { class: "ai-st-tx" }, h("b", null, A(state === "on" ? "stOn" : state === "off" ? "stOff" : "stNo")),
        h("span", null, state === "no" ? A("stNoH") : A("stOnH", active.label, active.model || "—"))));

    // --- Provayder kartalari ---
    const provCards = d.providers.map((p) => {
      const keyIn = h("input", { class: "field", type: "password", autocomplete: "off", spellcheck: "false",
                                  placeholder: A("keyPh", p.key_hint), maxlength: 400, "aria-label": A("keyPh", p.label) });
      const connectBtn = busyBtn(A("connect"), "", async () => {
        const key = keyIn.value.trim();
        if (key.length < 10) { keyIn.focus(); return; }
        const nd = await api("POST", "/admin/ai/key", { provider: p.id, key });
        keyIn.value = "";
        g.toast(A("connected", (nd.models || []).length));
        await redraw(nd);
      }, { busy: A("connecting") });
      const keyForm = h("div", { class: "inline-form", hidden: !!p.key_masked }, keyIn,
        h("div", { class: "card-actions wrap" }, connectBtn,
          h("button", { class: "link-btn small", type: "button", onclick: () => openLink(p.console) }, A("getKey"))));
      const modelSel = G().select([[p.model || "", p.model || "—"]], p.model || "");
      let loaded = false;
      const loadModels = async () => {
        if (loaded || !p.key_masked) return;
        loaded = true;
        try {
          const r = await api("GET", `/admin/ai/models?provider=${p.id}`);
          const list = !p.model || r.models.includes(p.model) ? r.models : [p.model, ...r.models];
          modelSel.replaceChildren(...list.map((m) => h("option", { value: m }, m)));
          modelSel.value = p.model || list[0] || "";
        } catch (e) { loaded = false; g.toast(e.message, true); }
      };
      modelSel.addEventListener("focus", loadModels);
      modelSel.addEventListener("pointerdown", loadModels);
      // ⚡ Tejamkor rejimda suhbat savollari uchun alohida (arzon) model
      const fastSel = G().select([["", A("fastMain")], ...(p.fast_model ? [[p.fast_model, p.fast_model]] : [])], p.fast_model || "");
      let fastLoaded = false;
      const loadFast = async () => {
        if (fastLoaded || !p.key_masked) return;
        fastLoaded = true;
        try {
          const r = await api("GET", `/admin/ai/models?provider=${p.id}`);
          const list = !p.fast_model || r.models.includes(p.fast_model) ? r.models : [p.fast_model, ...r.models];
          fastSel.replaceChildren(h("option", { value: "" }, A("fastMain")), ...list.map((m) => h("option", { value: m }, m)));
          fastSel.value = p.fast_model || "";
        } catch (e) { fastLoaded = false; g.toast(e.message, true); }
      };
      fastSel.addEventListener("focus", loadFast);
      fastSel.addEventListener("pointerdown", loadFast);
      fastSel.addEventListener("change", async () => {
        try { await redraw(await api("PUT", "/admin/ai/fast-model", { provider: p.id, model: fastSel.value })); g.toast(A("fastSaved")); }
        catch (e) { g.toast(e.message, true); }
      });
      modelSel.addEventListener("change", async () => {
        try { await redraw(await api("PUT", "/admin/ai/model", { provider: p.id, model: modelSel.value })); g.toast(A("modelSaved")); }
        catch (e) { g.toast(e.message, true); }
      });
      const tools = p.key_masked ? h("div", { class: "card-actions wrap" },
        busyBtn(A("test"), "secondary", async () => {
          const r = await api("POST", "/admin/ai/test", { provider: p.id });
          g.toast(A("testOk", r.latency_ms));
        }, { busy: A("connecting") }),
        p.active ? null : busyBtn(A("makeActive"), "", async () => redraw(await put({ ai_provider: p.id }))),
        h("button", { class: "btn secondary", type: "button", onclick: () => { keyForm.hidden = !keyForm.hidden; if (!keyForm.hidden) keyIn.focus(); } }, A("keyChange")),
        p.key_source === "db" ? busyBtn(A("keyDel"), "danger", async () =>
          redraw(await api("POST", "/admin/ai/key", { provider: p.id, key: "" })), { confirm: A("keyDelQ", p.label) }) : null) : null;
      return h("div", { class: "prov" + (p.active ? " on" : "") },
        h("div", { class: "prov-head" }, h("span", { class: "prov-ic " + p.id, "aria-hidden": "true" }, PROV_IC[p.id] || "•"),
          h("div", { class: "prov-tx" }, h("b", null, p.label), h("span", null, U_.join(p.vendor, p.voice ? A("voiceNote") : null))),
          p.active ? U_.badge(A("active"), "ok") : null),
        h("div", { class: "prov-key" }, p.key_masked ? h("code", null, p.key_masked) : h("span", { class: "muted" }, A("keyNone")),
          p.key_source ? h("span", { class: "muted" }, " · " + A(p.key_source === "env" ? "keyEnv" : "keyDb")) : null),
        p.key_masked ? g.labeled(A("model"), modelSel) : null,
        p.key_masked && s.ai_economy ? g.labeled(A("fastModel"), fastSel) : null, keyForm, tools);
    });

    // --- Suhbat sozlamalari ---
    const sw = (key, label, hint) => Object.assign(g.toggleSwitch(label, hint, s[key]), { key });
    const toggles = [sw("ai_interview_enabled", A("ivOn"), A("ivOnH")), sw("ai_interview_auto", A("ivAuto"), A("ivAutoH")),
                     sw("ai_interview_autostart", A("ivAutoStart"), A("ivAutoStartH")),
                     sw("ai_voice", A("voiceOn"), A("voiceOnH")), sw("ai_director_report", A("dirOn"), A("dirOnH"))];
    const vals = { ai_max_questions: s.ai_max_questions, ai_strong_threshold: s.ai_strong_threshold, ai_pool_threshold: s.ai_pool_threshold };
    const chipRow = (key, opts) => g.chips(opts.map((n) => [n, String(n)]), vals[key], (v) => { vals[key] = Number(v); });
    const limitIn = h("input", { class: "field", type: "number", min: 0, max: 100000, inputmode: "numeric", value: String(s.ai_monthly_limit) });
    const saveBtn = busyBtn(A("save"), "", async () => {
      const body = { ...vals, ai_monthly_limit: Number(limitIn.value) || 0 };
      toggles.forEach((t) => { body[t.key] = t.input.checked; });
      await redraw(await put(body));
      g.toast(A("saved"));
    });
    const ivSec = U_.sec("💬", A("ivSet"), null, ...toggles.map((t) => t.el),
      g.group(A("maxQ"), chipRow("ai_max_questions", [5, 7, 10])),
      g.group(A("strongT"), chipRow("ai_strong_threshold", [70, 75, 80, 85, 90])),
      g.group(A("poolT"), chipRow("ai_pool_threshold", [55, 60, 65, 70, 75])),
      g.labeled(A("limit"), limitIn), h("div", { class: "card-actions" }, saveBtn));

    // --- 💰 Token tejash ---
    const eco = g.toggleSwitch(A("eco"), A("ecoH"), s.ai_economy);
    eco.input.addEventListener("change", async () => {
      try { await redraw(await put({ ai_economy: eco.input.checked })); g.toast(A("saved")); }
      catch (e) { eco.input.checked = !eco.input.checked; g.toast(e.message, true); }
    });
    const lim = d.usage.token_limit || 0;
    const used = d.usage.tokens || 0;
    const pct = lim ? Math.min(100, Math.round((used / lim) * 100)) : 0;
    const PRESETS = [0, 1000000, 3000000, 10000000];
    const own = h("input", { class: "field", type: "number", min: 0, inputmode: "numeric", placeholder: A("tokPh"),
                             value: PRESETS.includes(lim) ? "" : String(lim), hidden: PRESETS.includes(lim) });
    const saveLimit = async (v) => {
      try { await redraw(await put({ ai_monthly_tokens: Math.max(0, Number(v) || 0) })); g.toast(A("saved")); }
      catch (e) { g.toast(e.message, true); }
    };
    own.addEventListener("change", () => saveLimit(own.value));
    const limitChips = g.chips([...PRESETS.map((n) => [n, n ? fmtTok(n) : A("tokUnlim")]), ["own", A("tokOwn")]],
      PRESETS.includes(lim) ? lim : "own", (v) => {
        if (v === "own") { own.hidden = false; own.focus(); return; }
        own.hidden = true;
        saveLimit(v);
      });
    const ecoSec = U_.sec("💰", A("ecoT"), null, eco.el,
      g.group(A("tokLimit"), limitChips, own, h("div", { class: "form-note" }, A("tokLimitH"))),
      h("div", { class: "tok-meter" + (lim && used >= lim ? " over" : pct >= 80 ? " warn" : "") },
        h("div", { class: "tok-line" }, h("span", null, lim ? A("tokUsed", fmtTok(used), fmtTok(lim)) : A("tokUsedNo", fmtTok(used))),
          lim ? h("b", null, pct + "%") : null),
        lim ? h("div", { class: "crit-bar" }, h("i", { style: `width:${pct}%`, class: used >= lim ? "lo" : pct >= 80 ? "mid" : "hi" })) : null,
        lim && used >= lim ? h("div", { class: "notice" }, A("tokOver")) : null));

    // --- Mezonlar ---
    const rubricMap = Object.fromEntries((d.rubrics || []).map((r) => [r.position, r]));
    const rows = [{ name: "*", key: "*", label: A("rubricCommon") },
      ...d.positions.map((p) => ({ name: p.name, key: p.key, label: p.name }))];
    const rubricList = h("div", { class: "list" }, ...rows.map((r) => {
      const cur = rubricMap[r.key];
      const ta = h("textarea", { class: "field", maxlength: 4000, rows: 4, placeholder: A("rubricPh"), "aria-label": r.label });
      ta.value = (cur && cur.requirements) || "";
      const meta = h("div", { class: "meta" }, cur ? A("rubricSet") : A("rubricEmpty"));
      const form = h("div", { class: "inline-form", hidden: true }, ta,
        busyBtn(A("save"), "", async () => {
          await api("PUT", "/admin/ai/rubrics", { position: r.name, requirements: ta.value });
          meta.textContent = ta.value.trim() ? A("rubricSet") : A("rubricEmpty");
          form.hidden = true;
          g.toast(A("saved"));
        }));
      return h("div", { class: "rub" },
        h("button", { class: "row", type: "button", "aria-expanded": "false", onclick: (ev) => {
          form.hidden = !form.hidden;
          ev.currentTarget.setAttribute("aria-expanded", form.hidden ? "false" : "true");
          if (!form.hidden) ta.focus();
        } }, h("span", { class: "body" }, h("div", { class: "title" }, r.label), meta), G().chev()), form);
    }));

    // --- Sarf ---
    const fbTotal = d.feedback.correct + d.feedback.wrong;
    const acc = fbTotal ? Math.round((d.feedback.correct / fbTotal) * 100) + "%" : "—";
    const usage = U_.sec("📊", A("usage"), null,
      U_.kpis([[A("uCalls"), d.usage.calls], [A("uTokens"), fmtTok(d.usage.tokens)], [A("uCost"), "$" + (d.usage.cost_usd || 0)],
               [A("uIv"), d.interviews.total], [A("uAcc"), acc]], "five"),
      d.usage.rows.length ? h("div", { class: "kv" }, ...d.usage.rows.flatMap((u) => [
        h("div", { class: "k" }, `${u.provider} · ${u.model}`),
        h("div", { class: "v" }, `${u.calls} · ${Math.round((u.input_tokens + u.output_tokens) / 1000)}k tok`
          + (u.cost_usd !== null && u.cost_usd !== undefined ? ` · $${u.cost_usd}` : ""))])) : null,
      (d.usage.purposes || []).length ? h("div", { class: "tok-where" }, h("div", { class: "grp-label" }, A("uWhere")),
        ...d.usage.purposes.map((u) => {
          const t = u.input_tokens + u.output_tokens;
          const share = used ? Math.round((t / used) * 100) : 0;
          return h("div", { class: "tok-row" },
            h("div", { class: "crit-row" }, h("span", { class: "crit-l" }, A("p_" + u.purpose) === "p_" + u.purpose ? u.purpose : A("p_" + u.purpose)),
              h("span", { class: "crit-v" }, `${fmtTok(t)} · ${u.calls}× · ${share}%`)),
            h("div", { class: "crit-bar" }, h("i", { style: `width:${share}%`, class: "hi" })));
        })) : null,
      d.usage.last_error ? h("div", { class: "notice" }, A("uLastErr", U_.dt(d.usage.last_error.created_at), d.usage.last_error.error)) : null);

    U_.fill(box, hero, h("div", { class: "grp-card" }, master.el),
      U_.sec("🔌", A("provs"), null, ...provCards), ecoSec, ivSec,
      U_.sec("🎯", A("rubrics"), null, h("div", { class: "sec-hint" }, A("rubricsH")), rubricList),
      usage, G().hintBox(A("privacy"), "🔐"));
  }
  function openLink(url) {
    const tg = window.Telegram && window.Telegram.WebApp;
    try { if (tg && tg.openLink) { tg.openLink(url); return; } } catch (_) { /* eski klient */ }
    window.open(url, "_blank", "noopener");
  }

  // =====================================================================
  //                      DIREKTOR: 🧠 OYLIK AI TAHLIL
  // =====================================================================
  const monthLabel = (p) => { const [y, m] = p.split("-"); return `${A("drMonths")[Number(m) - 1]} ${y}`; };
  async function director(box, period0) {
    const U_ = U();
    const g = G();
    const asked = period0 && /^\d{4}-\d{2}$/.test(period0) ? period0 : null;
    const d = await api("GET", "/director/ai-report" + U_.qs({ period: asked }), undefined, { fresh: true });
    const period = d.period;
    const months = [...new Set([d.current_period, d.default_period, period, ...d.history.map((x) => x.period)])].sort().reverse().slice(0, 8);
    const picker = g.chips(months.map((p) => [p, monthLabel(p)]), period, (p) => U_.view(box, () => director(box, p)));
    const build = (label, cls) => busyBtn(label, cls, async () => {
      await api("POST", "/director/ai-report", { period });
      await U_.view(box, () => director(box, period));
    }, { busy: A("drBuilding") });
    if (!d.report) {
      U_.fill(box, h("div", { class: "month-pick" }, picker),
        g.emptyState("🧠", A("drNone"), d.ready ? null : A("drNotReady")),
        d.ready ? h("div", { class: "card-actions center" }, build(A("drBuild"))) : null);
      return;
    }
    const r = d.report.report || {};
    const t = (d.report.data && d.report.data.totals) || {};
    const f = t.fines || {};
    const fp = t.fines_prev || {};
    const branches = Object.entries((d.report.data && d.report.data.branches) || {});
    const table = branches.length ? U_.sec("🏢", A("drTable"), null, h("div", { class: "dr-table", role: "table" },
      h("div", { class: "dr-tr th", role: "row" }, ...["", A("drHead"), A("drLeft"), A("drHired"), A("drFines")].map((x) => h("span", { role: "columnheader" }, x))),
      ...branches.map(([name, b]) => h("div", { class: "dr-tr", role: "row" },
        h("span", { class: "nm", role: "cell" }, name), h("span", { role: "cell" }, String(b.headcount || 0)),
        h("span", { class: b.left ? "bad" : "", role: "cell" }, String(b.left || 0)), h("span", { role: "cell" }, String(b.hired || 0)),
        h("span", { class: (b.fines || 0) > (b.fines_prev || 0) ? "bad" : (b.fines || 0) < (b.fines_prev || 0) ? "good" : "", role: "cell" },
          `${b.fines || 0} (${b.fines_prev || 0})`))))) : null;
    U_.fill(box, h("div", { class: "month-pick" }, picker),
      r.headline ? h("div", { class: "dr-head" }, h("span", { "aria-hidden": "true" }, "🧠"), h("p", null, r.headline)) : null,
      U_.kpis([[A("drLeft"), t.left || 0, null, t.left ? "warn" : ""], [A("drHired"), t.hired || 0],
               [A("drFines"), f.count || 0, null, (f.count || 0) > (fp.count || 0) ? "warn" : ""], [A("drApps"), t.applications || 0]], "four"),
      h("div", { class: "sec-hint", style: "margin:6px 4px 0" }, `${A("drFines")} — ${A("drPrev", fp.count || 0)}`),
      r.risk_branches && r.risk_branches.length ? U_.sec("⚠️", A("drRisk"), null,
        h("div", { class: "list" }, ...r.risk_branches.map((x) => h("div", { class: "row static" },
          h("span", { class: "body" }, h("div", { class: "title" }, x.branch), h("div", { class: "meta wrap" }, x.why)))))) : null,
      ...(r.sections || []).map((sct) => U_.sec("📌", sct.title, null, h("ul", { class: "dr-ul" }, ...sct.points.map((p) => h("li", null, p))))),
      r.recommendations && r.recommendations.length ? U_.sec("✅", A("drRecs"), null,
        h("ol", { class: "dr-ul" }, ...r.recommendations.map((p) => h("li", null, p)))) : null,
      table,
      h("div", { class: "ai-foot" }, h("span", null, A("drFoot", d.report.model || "AI", U_.dt(d.report.created_at))),
        d.ready ? build(A("drRebuild"), "secondary") : null));
  }

  window.GFAI = { appCard, pool, admin, director, scorePill, A, chatList, hrChat };
})();
