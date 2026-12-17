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
      efFilters: "Filtrlar", efAll: "Barchasi", efBranch: "🏢 Filial", efRole: "💼 Lavozim",
      efStatus: "🏷 Maqom", efUniform: "👕 Forma", efDiploma: "🎓 Diplom", efClear: "↺ Tozalash",
      efFound: "👥 Topildi: {0} ta", efRemove: "Filtrni olib tashlash",
      reasonPh: "Sababini yozing (xodimga yuboriladi)", reasonReq: "Sababini yozing.",
      done: "Bajarildi ✅", approved: "Tasdiqlandi ✅", rejected: "Rad etildi", sent: "Yuborildi ✅",
      saved: "Saqlandi ✅", handledRefresh: "Ro'yxat yangilandi.", allBranches: "Barcha filiallar",
      noBranch: "Filialsiz", branch: "Filial", position: "Lavozim", phone: "Telefon", back: "Orqaga",
      botOnly: "Bu amal botda bajariladi (tugmalar botdagi kartochkada).",
      prev: "‹ Oldingi", next: "Keyingi ›", more: "Yana",
      // HR
      tRegs: "🧾 Xodim so'rovlari", tReqs: "📨 Xodim murojaatlari", tApps: "📥 Arizalar",
      tProb: "🧪 Sinov", tStaff: "👥 Xodimlar", tDismissed: "🧑‍💼 Bo'shaganlar",
      kApps: "Yangi arizalar", kAppsToday: "Bugungi arizalar", kRegs: "Xodim so'rovlari",
      kReqs: "Ochiq so'rovlar", kProb: "Ishga kelishi kutilmoqda", kProbActive: "Sinov / o'rganuvchi",
      kEmployees: "Xodimlar", kMgrReq: "Rahbar so'rovlari",
      regsNew: "Yangi", regsHandled: "Ko'rib chiqilgan", regsMissing: "Ro'yxatda yo'q",
      approveRegQ: "{0} xodim sifatida tasdiqlansinmi? Unga panel ochiladi.",
      docsToBot: "🪪 Hujjatlarni botga", docsSent: "Hujjatlar bot chatingizga yuborildi ✅ ({0} ta fayl)", docsFailed: "Hujjatni ko'rsatib bo'lmadi — bot chatingizdagi xabarga qarang ⚠️",
      reqHours: "🕒 Ish vaqti", reqTransfer: "🏢 Filial almashtirish", reqRaise: "💸 Maosh", reqDayoff: "🔄 Dam olish kuni",
      now: "Hozir", wants: "So'raydi", offerPh: "Taklif summasi (masalan 4 500 000)", offer: "Taklif berish",
      approveRaiseQ: "{0} ga so'ralgan {1} maosh tasdiqlansinmi?",
      waitingEmployee: "HR taklif bergan — xodim javobi kutilmoqda",
      approveTransferQ: "{0} — {1} filialiga o'tkazilsinmi?",
      appsNew: "🆕 Yangi", appsInterview: "📅 Suhbat", appsWaiting: "⏳ Kutuv", appsAccepted: "✅ Qabul", appsRejected: "❌ Rad",
      appRejectHint: "Nomzodga qanday javob yuborilsin?", ownReason: "✍️ O'z sababim", rejectQ: "Ariza rad etilsinmi? Nomzodga javob yuboriladi.",
      // 📄 Ariza sahifasi (bot kartochkasidagi barcha amallar)
      pipeNew: "Ariza", pipeInterview: "Suhbat", pipeSalary: "Oylik", pipeAccepted: "Qabul",
      decideTitle: "Qaror", decideHint: "Amalni tanlang — kerakli forma shu yerda ochiladi.",
      aHire: "Ishga", aTrial: "Sinovga", aLearner: "O'rganuvchi", aInterview: "Suhbat", aReschedule: "Qayta suhbat",
      aWait: "Kutish", aReject: "Rad etish", aReaccept: "Boshidan qabul qilish",
      secInfo: "Nomzod ma'lumotlari", secInterview: "Suhbat", secSalary: "Oylik kelishuvi", secNote: "HR izohi",
      secPresence: "Ishga chiqish", secTools: "Qo'shimcha",
      secRejected: "Rad javobi", rejSentText: "Nomzodga aynan shu matn yuborildi:",
      favAdd: "Saralanganlarga qo'shish", favOn: "Saralangan", favAdded: "Saralanganlarga qo'shildi ⭐",
      favRemoved: "Saralanganlardan olindi",
      toBot: "📨 Kartochkani botga", toBotOk: "Kartochka bot chatingizga yuborildi ✅",
      msgCand: "💬 Nomzodga xabar", msgPh: "Nomzodga yuboriladigan xabar…", msgSent: "Xabar nomzodga yuborildi ✅",
      noTg: "Nomzod bot orqali yozilmagan — unga bot xabari yetib bormaydi.",
      commentPh: "Ichki izoh — nomzod ko'rmaydi", commentSave: "📝 Saqlash", noComment: "Hozircha izoh yo'q.",
      edit: "✏️ Tahrirlash",
      ivDate: "Sana", ivTime: "Vaqt", ivPlace: "Manzil", ivPlacePh: "Masalan: Bosh ofis, 2-qavat",
      ivPlaceReq: "Suhbat manzilini yozing.", ivComment: "Izoh (ixtiyoriy)", ivCommentPh: "Masalan: pasportingizni olib keling",
      ivSend: "📅 Taklifnoma yuborish", ivSent: "Suhbatga taklif yuborildi ✅", ivChannelFail: "kanalga joylab bo'lmadi ⚠️",
      ivAnswer: "Nomzod javobi", ivCame: "✅ Keldi", ivAbsent: "❌ Kelmadi", ivMarked: "Belgilandi ✅",
      today: "Bugun", tomorrowD: "Ertaga", dayAfter: "Indinga",
      salNone: "Hali taklif berilmagan.", salHr: "Siz taklif qildingiz: {0} — nomzod javobi kutilmoqda.",
      salCand: "Nomzod taklifi: {0}", salAgreed: "Kelishildi: {0}", salYourTurn: "Navbat sizda",
      salOfferPh: "Masalan: 4 500 000 so'm", salOffer: "💰 Taklif yuborish", salNewOffer: "✏️ Boshqa summa",
      salAgree: "✅ Rozi bo'lish", salAgreeQ: "Nomzod taklif qilgan {0} ga rozimisiz? Nomzodga xabar boradi.",
      salAgreedOk: "Oylik kelishildi ✅", salOfferOk: "Taklif nomzodga yuborildi ✅",
      savedNoTg: "Saqlandi, lekin nomzodga xabar yetmadi ⚠️",
      waitQ: "Ariza kutuvchilar bazasiga qo'shilsinmi? Nomzodga xabar boradi.", waitOk: "Kutuv ro'yxatiga qo'shildi ⏳",
      acKind: "Qabul turi", acStart: "Ishga chiqish sanasi", acShift: "Smena", acDays: "O'rganish muddati",
      acTrialNote: "🧪 Sinov muddati — {0} kun. Tugashiga yaqin eslatma keladi.",
      acHireNote: "✅ Doimiy xodim sifatida qabul qilinadi.", acLearnerNote: "🎓 O'rganuvchi — muddatini quyida tanlang.",
      acConfirm: "✅ Qabul qilish", acQ: "{0} — «{1}». Tasdiqlaysizmi? Nomzod va filial rahbariga xabar boradi.",
      acPickShift: "Smenani tanlang.", acPickDate: "Sanani tanlang.", acPickDays: "Kun sonini kiriting (1–365).",
      acDone: "{0} — bajarildi", acRole: "Panel", acSalary: "Oylik", acPeriod: "Muddat", acEnd: "Tugash sanasi",
      acMgrUnreached: "Filial rahbariga xabar yetmadi — «Ishga keldi?» so'rovi bot chatingizga yuborildi.",
      acNoMgr: "Bu filialda rahbar yo'q — ishga kelganini «🧪 Sinov» bo'limida o'zingiz tasdiqlaysiz.",
      acChannelFail: "Kanaldagi post yangilanmadi ⚠️",
      reacceptHint: "Xato kiritilgan bo'lsa — turini, filialini, sanasini yoki smenasini qaytadan belgilang.",
      toProbation: "🧪 Sinov bo'limiga o'tish",
      probSoon: "⚠️ Yaqinda tugaydi", probActive: "🟢 Sinovda", probAwaiting: "⏳ Ishga kelishi kutilmoqda", probEnded: "🏁 Tugagan",
      permanent: "✅ Doimiy qilish", permanentQ: "{0} doimiy xodim qilinsinmi?", nudge: "🔔 Rahbarga eslatish",
      arrived: "✅ Ishga keldi", notArrived: "❌ Kelmadi", arrivedQ: "{0} ishga keldi deb tasdiqlansinmi? Xodimlar ro'yxatiga qo'shiladi.",
      notArrivedQ: "{0} ishga kelmadi deb belgilansinmi?",
      extend: "🔁 Uzaytirish", extendDays: "Necha kunga uzaytiramiz?",
      extendQ: "{0} — muddat yana {1} kunga uzaytirilsinmi? Xodimga xabar boradi.", extendOk: "Uzaytirildi: {0} gacha ✅",
      daysN: "{0} kun", customDays: "Boshqa son",
      manage: "🛠 O'zgartirish", role: "Rol", status: "Maqom", changeRole: "Rolni saqlash", changeStatus: "Maqomni saqlash",
      changeBranch: "Filialni saqlash", roleQ: "Rol «{0}» ga o'zgartirilsinmi?", branchQ: "Xodim «{0}» filialiga ko'chirilsinmi?",
      dismissedAt: "Bo'shatilgan", reason: "Sabab",
      rehire: "♻️ Qayta olish", rehireGo: "♻️ Ishga qayta olish", rehireSalary: "Oylik", salaryReq: "Oylikni kiriting.",
      rehireQ: "{0} qayta ishga olinsinmi? Filial: {1}.", rehireOk: "{0} qayta ishga olindi ✅",
      salarySet: "💰 Oylik belgilash", salaryChange: "✏️ Oylikni o'zgartirish", salaryPh: "Masalan: 4 500 000",
      salaryQ: "{0} oyligi «{1}» qilib belgilansinmi? Xodimga xabar boradi.", salarySaved: "Oylik saqlandi ✅",
      // Moliya
      tControl: "⚖️ Nazorat", tDigest: "🗓 10 kunlik", tSalary: "🧮 Yakuniy oylik", tAdvance: "💵 Avans", tReports: "📑 Hisobotlar",
      curMonth: "Shu oy", allTime: "Barcha davr", stPending: "⏳ Kutilmoqda", stExecuted: "✅ Ijro etilgan", stCancelled: "🚫 Bekor",
      execute: "✅ Ijro etildi", executeQ: "{0} — {1} jarima ijro etildi deb belgilansinmi?", cancelFine: "🚫 Bekor qilish",
      cancelPh: "Bekor qilish sababi (kamida 3 harf)", writtenBy: "Yozgan", olderPending: "Oldingi davrlardan kutilayotgan: {0} ta · {1}",
      executeAll: "✅ Hammasini ijro etish", executeAllQ: "{0} ning shu davrdagi kutilayotgan jarimalari ijro etilsinmi?",
      inProgress: "davom etmoqda", salaryBase: "Asosiy oylik", dFines: "Jarimalar", dAdvance: "Olingan avans",
      dMedicines: "Dorilar", dKpi: "KPI kesish", finalSalary: "Qo'lga tegadigan oylik", noSalary: "Oylik hali belgilanmagan — quyida kiriting.",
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
      // 👁 Ma'lumot yangilash kuzatuvi (admin + HR)
      tUpdTrack: "🔄 Ma'lumot yangilash", hUpdTrack: "Kim yangiladi, kim yo'q · eslatma yuborish",
      updDone: "Yangiladi", updWaiting: "Kutilmoqda", updAllState: "Hammasi", updTotal: "Jami so'ralgan",
      updRemind: "Eslatma", updRemindBtn: "⏰ Eslatma yuborish",
      updBulkT: "{0} kishi hali yangilamadi", updBulkTBr: "{1}: {0} kishi hali yangilamadi",
      updBulkH: "«Ma'lumotingizni yangilang va tasdiqlang» xabari boradi",
      updRemindQ: "{0} ta xodimga eslatma yuborilsinmi? Ularga «ma'lumotlaringizni yangilang va tasdiqlang» xabari boradi.",
      updReminded: "{0} ga eslatma yuborildi ✅", updRemindQueued: "Eslatma yuborilmoqda: {0} ta xodim ✅",
      updRemindFailed: "Xabar yetib bormadi — xodim botni to'xtatgan bo'lishi mumkin ⚠️",
      updCancel: "🚫 So'rovni bekor qilish", updCancelQ: "{0} uchun yangilash so'rovi bekor qilinsinmi? U botdan yana foydalana oladi.",
      updCancelled: "So'rov bekor qilindi ✅", updProfile: "👤 Profil",
      updRequested: "So'ralgan", updUpdatedAt: "Yangilagan", updRemindedAt: "Oxirgi eslatma", updTimes: "{0} ({1} marta)",
      updNoneWaiting: "Hamma ma'lumotini yangiladi 🎉", updNoneWaitingH: "Kutilayotgan xodim qolmadi.",
      updNoneDone: "Hali hech kim yangilamadi", updNoneDoneH: "Xodimlar yangilagach shu yerda ko'rinadi.",
      updNoCampaign: "Hali so'rov yuborilmagan",
      updNoCampaignH: "Xodimlardan ma'lumotlarini yangilash va tasdiqlashni so'rang — kim yangilagani shu yerda ko'rinadi.",
      updByBranch: "Filiallar bo'yicha", updPeople: "Xodimlar", updAllBr: "Barcha filiallar",
      updNewReq: "📨 Yangi so'rov yuborish", updNewReqH: "Tanlangan xodimlar ma'lumotini yangilamaguncha botning boshqa bo'limlari yopiq turadi.",
      updShown: "Ko'rsatildi: {0} ta", updCooldown: "Har bir xodimga eslatma 30 daqiqada bir marta yuboriladi.",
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
      mediaToBot: "📎 Rasm/videoni botga", mediaSent: "Bot chatingizga yuborildi ✅",
      resultPhoto: "📷 Natija rasmi (ixtiyoriy)", photoRemove: "O'chirish",
      rate: "⭐ Baholash", reviewPh: "Otziv (ixtiyoriy)", rateQ: "{0} yulduz bilan baholansinmi?", deadline: "Muddat",
      urgent: "🚨 Shoshilinch", manager: "Rahbar", tech: "Texnik", cost: "Xarajat",
      // Menyu plitkalari izohlari
      hRegs: "Yangi xodimlarni tasdiqlash", hReqs: "Ish vaqti, filial, maosh, dam kuni",
      hMgrReq: "Xodim kerak va texnik nosozliklar", hApps: "Ishga arizalar va javob",
      hProb: "Sinovdagilar va ishga chiqish", hStaff: "Qidirish, rol, maqom, filial",
      hDismissed: "Ishdan ketganlar arxivi", hBroadcast: "Hammaga yoki guruhga xabar",
      hControl: "Ijro etish yoki bekor qilish", hDigest: "10 kunlik jarimalar ro'yxati",
      hSalary: "Qo'lga tegadigan oylik hisobi", hAdvance: "Avans oluvchilar ro'yxati", hReports: "Excel hisobotlar",
      hStats: "Umumiy raqamlar", hBranches: "Filiallar va reyting", hStaffView: "Xodimlarni ko'rish",
      hFines: "Jarimalar (faqat ko'rish)", hFine: "Xodimga jarima yozish", hAdmBranches: "Dam olish hisobotiga kiritish",
      hUpdate: "Kim yangiladi, kim yo'q · eslatma", hReport: "Kadrlar harakati (14 → 14)",
      hItStaff: "Ism va filialni o'zgartirish", hNames: "Ism o'zgarishlari tarixi",
      tItEvents: "✅ Ishga olindi / bo'shatildi", hItEvents: "Dasturlarga kiritish / o'chirish",
      tMStaff: "🛠 Xodimlarni boshqarish", hMStaff: "Rol, maqom, filial, oylik, hujjatlar",
      tDayoffRep: "🗓 Dam olish hisoboti",
      itPending: "⏳ Kutilmoqda", itHiredP: "🟢 Ishga olindi", itLeftP: "🔴 Bo'shatildi",
      itDone: "✅ Bajarilgan", itAll: "📋 Hammasi", evHired: "Ishga olindi", evLeft: "Ishdan bo'shatildi",
      itEvHelp: "Yangi xodim ishga olinsa — uni dasturlarga kiriting; bo'shatilsa — dasturlardan o'chiring. Bajargach «✅ Bajarildi» ni bosing.",
      itNothing: "Kutilayotgan ish yo'q — hammasi bajarilgan 🎉", itMarkDone: "✅ Bajarildi", itMarked: "✅ Bajarildi deb belgilandi",
      itUndo: "↩️ Qaytarish", itUndoQ: "Bajarilmagan deb qaytarilsinmi?", itDoneBy: "Bajardi",
      hNew: "Qabul qiling yoki boshlang", hActive: "Boshlangan ishlar", hDone: "Tugatilgan ishlar",
      hCancelled: "Bekor qilinganlar", thisMonth: "Shu oy",
      // 🏢 Rahbar so'rovlari (HR)
      tMgrReq: "🏢 Rahbar so'rovlari", mrNew: "🆕 Yangi", mrAccepted: "✅ Qabul qilingan", mrClosed: "🚫 Yopilgan",
      mrTech: "Texnik nosozlik", mrToTech: "🔧 Texnikka yuborish",
      mrToTechQ: "Nosozlik tasdiqlanib, barcha texnik xodimlarga yuborilsinmi?",
      mrOpenVac: "📢 Vakansiya ochish", mrOpenVacQ: "«{0}» uchun vakansiya ochilib, kanalga joylansinmi?",
      mrClose: "❌ Yopish", mrCloseQ: "So'rov yopilsinmi? Rahbarga xabar boradi.", mrClosedOk: "So'rov yopildi",
      mrSentTech: "Texnik xodimlarga yuborildi: {0} ta ✅", mrNoTech: "Tasdiqlandi, lekin texnik xodim topilmadi ⚠️",
      mrVacPosted: "Vakansiya #{0} ochildi va kanalga joylandi ✅",
      mrVacFailed: "Vakansiya #{0} ochildi, lekin kanalga joylab bo'lmadi ⚠️",
      mrVacOpened: "Vakansiya #{0} ochildi ✅ (kanal sozlanmagan)",
      gMale: "👨 Erkak", gFemale: "👩 Ayol", gAny: "👥 Farqi yo'q", staffNeed: "👥 {0} nafar",
      // 📢 Xabarnoma (HR)
      tBroadcast: "📢 Xabarnoma",
      bcHint: "Xabar bot orqali yuboriladi. Ko'p odamga yuborish bir necha daqiqa olishi mumkin — natija bot chatingizga keladi.",
      bcTarget: "Kimga yuboramiz?", bcStaff: "👥 Barcha xodimlar", bcBranch: "🏢 Bitta filial",
      bcManagers: "🧑‍💼 Filial rahbarlari", bcCandidates: "🧑 Nomzodlar", bcAll: "🌐 Hammaga",
      bcText: "Xabar matni", bcPh: "Masalan: Ertaga soat 9:00 da umumiy yig'ilish bo'ladi.",
      bcTrust: "🔐 Ishonch xabari", bcTrustHint: "«✅ Ko'rib chiqdim» tugmasi qo'shiladi — kim o'qiganini ko'rasiz",
      bcEmpty: "Xabar matnini yozing.", bcQ: "Xabar «{0}» ga yuborilsinmi?",
      bcQueued: "Yuborilmoqda: {0} ta qabul qiluvchi ✅", bcSend: "📢 Yuborish",
    },
    ru: {
      hrTitle: "Панель HR", financeTitle: "Финансовый отдел", directorTitle: "Панель директора",
      adminTitle: "Администратор", itTitle: "Панель IT", techTitle: "Панель техника",
      som: "сум", total: "Всего", refresh: "Обновить", search: "Найти", searchPh: "Имя, телефон, должность…",
      empty: "Пока ничего нет.", nothingFound: "Никого не найдено.", error: "Произошла ошибка",
      approve: "Подтвердить", reject: "Отклонить", send: "Отправить", cancel: "Отменить",
      efFilters: "Фильтры", efAll: "Все", efBranch: "🏢 Филиал", efRole: "💼 Должность",
      efStatus: "🏷 Статус", efUniform: "👕 Форма", efDiploma: "🎓 Диплом", efClear: "↺ Сбросить",
      efFound: "👥 Найдено: {0}", efRemove: "Убрать фильтр",
      reasonPh: "Укажите причину (будет отправлена сотруднику)", reasonReq: "Укажите причину.",
      done: "Готово ✅", approved: "Подтверждено ✅", rejected: "Отклонено", sent: "Отправлено ✅",
      saved: "Сохранено ✅", handledRefresh: "Список обновлён.", allBranches: "Все филиалы",
      noBranch: "Без филиала", branch: "Филиал", position: "Должность", phone: "Телефон", back: "Назад",
      botOnly: "Это действие выполняется в боте (кнопки в карточке бота).",
      prev: "‹ Назад", next: "Далее ›", more: "Ещё",
      tRegs: "🧾 Заявки сотрудников", tReqs: "📨 Обращения сотрудников", tApps: "📥 Анкеты",
      tProb: "🧪 Испытательный", tStaff: "👥 Сотрудники", tDismissed: "🧑‍💼 Уволенные",
      kApps: "Новые анкеты", kAppsToday: "Анкеты сегодня", kRegs: "Заявки сотрудников",
      kReqs: "Открытые запросы", kProb: "Ожидают выхода", kProbActive: "Испытательный / обучение",
      kEmployees: "Сотрудники", kMgrReq: "Запросы руководителей",
      regsNew: "Новые", regsHandled: "Рассмотренные", regsMissing: "Нет в списке",
      approveRegQ: "Подтвердить {0} как сотрудника? Ему откроется панель.",
      docsToBot: "🪪 Документы в бот", docsSent: "Документы отправлены в чат бота ✅ (файлов: {0})", docsFailed: "Не удалось показать документы — смотрите сообщение в чате бота ⚠️",
      reqHours: "🕒 Рабочее время", reqTransfer: "🏢 Смена филиала", reqRaise: "💸 Зарплата", reqDayoff: "🔄 Выходной",
      now: "Сейчас", wants: "Просит", offerPh: "Сумма предложения (например 4 500 000)", offer: "Предложить",
      approveRaiseQ: "Утвердить {0} запрошенную зарплату {1}?",
      waitingEmployee: "HR сделал предложение — ждём ответа сотрудника",
      approveTransferQ: "{0} — перевести в филиал {1}?",
      appsNew: "🆕 Новые", appsInterview: "📅 Собеседование", appsWaiting: "⏳ Резерв", appsAccepted: "✅ Приняты", appsRejected: "❌ Отказ",
      appRejectHint: "Какой ответ отправить кандидату?", ownReason: "✍️ Своя причина", rejectQ: "Отклонить анкету? Кандидату будет отправлен ответ.",
      pipeNew: "Анкета", pipeInterview: "Собеседование", pipeSalary: "Зарплата", pipeAccepted: "Приём",
      decideTitle: "Решение", decideHint: "Выберите действие — нужная форма откроется здесь же.",
      aHire: "На работу", aTrial: "Испытание", aLearner: "Стажёр", aInterview: "Собеседование", aReschedule: "Перенести",
      aWait: "В ожидание", aReject: "Отклонить", aReaccept: "Принять заново",
      secInfo: "Данные кандидата", secInterview: "Собеседование", secSalary: "Согласование зарплаты", secNote: "Заметка HR",
      secPresence: "Выход на работу", secTools: "Дополнительно",
      secRejected: "Ответ об отказе", rejSentText: "Кандидату отправлен именно этот текст:",
      favAdd: "В избранное", favOn: "В избранном", favAdded: "Добавлено в избранное ⭐", favRemoved: "Убрано из избранного",
      toBot: "📨 Карточку в бот", toBotOk: "Карточка отправлена в чат бота ✅",
      msgCand: "💬 Сообщение кандидату", msgPh: "Текст сообщения кандидату…", msgSent: "Сообщение отправлено кандидату ✅",
      noTg: "Кандидат подал анкету не через бот — сообщение бота до него не дойдёт.",
      commentPh: "Внутренняя заметка — кандидат не видит", commentSave: "📝 Сохранить", noComment: "Заметок пока нет.",
      edit: "✏️ Изменить",
      ivDate: "Дата", ivTime: "Время", ivPlace: "Место", ivPlacePh: "Например: главный офис, 2 этаж",
      ivPlaceReq: "Укажите место собеседования.", ivComment: "Комментарий (необязательно)", ivCommentPh: "Например: возьмите паспорт",
      ivSend: "📅 Отправить приглашение", ivSent: "Приглашение отправлено ✅", ivChannelFail: "не удалось опубликовать в канале ⚠️",
      ivAnswer: "Ответ кандидата", ivCame: "✅ Пришёл", ivAbsent: "❌ Не пришёл", ivMarked: "Отмечено ✅",
      today: "Сегодня", tomorrowD: "Завтра", dayAfter: "Послезавтра",
      salNone: "Предложения ещё не было.", salHr: "Вы предложили: {0} — ждём ответа кандидата.",
      salCand: "Предложение кандидата: {0}", salAgreed: "Согласовано: {0}", salYourTurn: "Ваш ход",
      salOfferPh: "Например: 4 500 000 сум", salOffer: "💰 Отправить предложение", salNewOffer: "✏️ Другая сумма",
      salAgree: "✅ Согласиться", salAgreeQ: "Согласиться на {0}, предложенные кандидатом? Кандидат получит сообщение.",
      salAgreedOk: "Зарплата согласована ✅", salOfferOk: "Предложение отправлено кандидату ✅",
      savedNoTg: "Сохранено, но сообщение кандидату не доставлено ⚠️",
      waitQ: "Добавить анкету в базу ожидания? Кандидат получит сообщение.", waitOk: "Добавлено в ожидание ⏳",
      acKind: "Тип приёма", acStart: "Дата выхода", acShift: "Смена", acDays: "Срок обучения",
      acTrialNote: "🧪 Испытательный срок — {0} дн. Перед окончанием придёт напоминание.",
      acHireNote: "✅ Принимается как постоянный сотрудник.", acLearnerNote: "🎓 Стажёр — выберите срок ниже.",
      acConfirm: "✅ Принять", acQ: "{0} — «{1}». Подтверждаете? Кандидат и руководитель филиала получат сообщение.",
      acPickShift: "Выберите смену.", acPickDate: "Выберите дату.", acPickDays: "Укажите число дней (1–365).",
      acDone: "{0} — готово", acRole: "Панель", acSalary: "Зарплата", acPeriod: "Срок", acEnd: "Дата окончания",
      acMgrUnreached: "Руководителю филиала сообщение не дошло — запрос «Вышел на работу?» отправлен в ваш чат бота.",
      acNoMgr: "В этом филиале нет руководителя — выход на работу подтвердите сами в разделе «🧪 Испытание».",
      acChannelFail: "Пост в канале не обновлён ⚠️",
      reacceptHint: "Если что-то указано неверно — заново выберите тип, филиал, дату или смену.",
      toProbation: "🧪 Перейти в раздел испытания",
      probSoon: "⚠️ Скоро заканчивается", probActive: "🟢 На испытании", probAwaiting: "⏳ Ожидают выхода", probEnded: "🏁 Завершён",
      permanent: "✅ Сделать постоянным", permanentQ: "Сделать {0} постоянным сотрудником?", nudge: "🔔 Напомнить руководителю",
      arrived: "✅ Вышел", notArrived: "❌ Не вышел", arrivedQ: "Подтвердить выход {0}? Сотрудник будет добавлен в список.",
      notArrivedQ: "Отметить, что {0} не вышел?",
      extend: "🔁 Продлить", extendDays: "На сколько дней продлить?",
      extendQ: "{0} — продлить срок ещё на {1} дн.? Сотрудник получит сообщение.", extendOk: "Продлено до {0} ✅",
      daysN: "{0} дн.", customDays: "Другое число",
      manage: "🛠 Изменить", role: "Роль", status: "Статус", changeRole: "Сохранить роль", changeStatus: "Сохранить статус",
      changeBranch: "Сохранить филиал", roleQ: "Изменить роль на «{0}»?", branchQ: "Перевести сотрудника в филиал «{0}»?",
      dismissedAt: "Уволен", reason: "Причина",
      rehire: "♻️ Вернуть", rehireGo: "♻️ Принять повторно", rehireSalary: "Зарплата", salaryReq: "Укажите зарплату.",
      rehireQ: "{0} — принять повторно? Филиал: {1}.", rehireOk: "{0} снова принят(а) на работу ✅",
      salarySet: "💰 Указать оклад", salaryChange: "✏️ Изменить оклад", salaryPh: "Например: 4 500 000",
      salaryQ: "Установить оклад {0}: «{1}»? Сотрудник получит сообщение.", salarySaved: "Оклад сохранён ✅",
      tControl: "⚖️ Контроль", tDigest: "🗓 10 дней", tSalary: "🧮 Итоговая зарплата", tAdvance: "💵 Аванс", tReports: "📑 Отчёты",
      curMonth: "Этот месяц", allTime: "Весь период", stPending: "⏳ Ожидают", stExecuted: "✅ Исполнены", stCancelled: "🚫 Отменены",
      execute: "✅ Исполнено", executeQ: "Отметить штраф {0} — {1} как исполненный?", cancelFine: "🚫 Отменить",
      cancelPh: "Причина отмены (минимум 3 буквы)", writtenBy: "Выписал", olderPending: "Ожидают с прошлых периодов: {0} · {1}",
      executeAll: "✅ Исполнить все", executeAllQ: "Исполнить все ожидающие штрафы {0} за этот период?",
      inProgress: "идёт сейчас", salaryBase: "Оклад", dFines: "Штрафы", dAdvance: "Аванс",
      dMedicines: "Лекарства", dKpi: "KPI удержание", finalSalary: "К выплате", noSalary: "Оклад ещё не указан — введите его ниже.",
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
      tUpdTrack: "🔄 Обновление данных", hUpdTrack: "Кто обновил, кто нет · напоминание",
      updDone: "Обновили", updWaiting: "Ожидается", updAllState: "Все", updTotal: "Всего запрошено",
      updRemind: "Напомнить", updRemindBtn: "⏰ Напомнить",
      updBulkT: "{0} чел. ещё не обновили", updBulkTBr: "{1}: {0} чел. ещё не обновили",
      updBulkH: "Придёт сообщение «обновите и подтвердите данные»",
      updRemindQ: "Отправить напоминание {0} сотрудникам? Им придёт сообщение «обновите и подтвердите данные».",
      updReminded: "Напоминание отправлено: {0} ✅", updRemindQueued: "Напоминание отправляется: {0} сотрудников ✅",
      updRemindFailed: "Сообщение не доставлено — возможно, сотрудник остановил бота ⚠️",
      updCancel: "🚫 Отменить запрос", updCancelQ: "Отменить запрос обновления для {0}? Он снова сможет пользоваться ботом.",
      updCancelled: "Запрос отменён ✅", updProfile: "👤 Профиль",
      updRequested: "Запрошено", updUpdatedAt: "Обновил", updRemindedAt: "Последнее напоминание", updTimes: "{0} ({1} раз)",
      updNoneWaiting: "Все обновили данные 🎉", updNoneWaitingH: "Ожидающих сотрудников нет.",
      updNoneDone: "Пока никто не обновил", updNoneDoneH: "Обновившие сотрудники появятся здесь.",
      updNoCampaign: "Запрос ещё не отправлялся",
      updNoCampaignH: "Попросите сотрудников обновить и подтвердить данные — здесь будет видно, кто обновил.",
      updByBranch: "По филиалам", updPeople: "Сотрудники", updAllBr: "Все филиалы",
      updNewReq: "📨 Отправить новый запрос", updNewReqH: "Пока сотрудник не обновит данные, остальные разделы бота для него закрыты.",
      updShown: "Показано: {0}", updCooldown: "Напоминание одному сотруднику — не чаще раза в 30 минут.",
      topHr: "⭐ Самые активные HR", pickEmployee: "Найдите сотрудника",
      tReport: "📊 Отчёт", tNames: "✏️ Смена имён", curPeriod: "Текущий период", prevPeriod: "Прошлый период",
      hired: "🟢 Принято", left: "🔴 Уволилось", transferred: "🔄 Сменили филиал", nameChanged: "✏️ Смена имени",
      trial: "🧪 На испытании (сейчас)", learner: "🎓 Обучаются (сейчас)", rename: "✏️ Изменить имя", newName: "Новое имя и фамилия",
      renameQ: "Изменить имя на «{0}»?", moveBranch: "🔄 Перевести",
      tNew: "🆕 Новые", tActive: "🔧 В работе", tDone: "✅ Выполнены", tCancelled: "🚫 Отменены",
      accept: "🤝 Принять", tomorrow: "🕗 Завтра", start: "▶️ Начал", finish: "✅ Завершил",
      costPh: "Расходы, сум (необязательно)", finishQ: "Отметить задачу #{0} выполненной? Руководителю придёт запрос на оценку.",
      mediaToBot: "📎 Фото/видео в бот", mediaSent: "Отправлено в чат бота ✅",
      resultPhoto: "📷 Фото результата (необязательно)", photoRemove: "Удалить",
      rate: "⭐ Оценить", reviewPh: "Отзыв (необязательно)", rateQ: "Поставить {0} звёзд?", deadline: "Срок",
      urgent: "🚨 Срочно", manager: "Руководитель", tech: "Техник", cost: "Расходы",
      hRegs: "Подтверждение новых сотрудников", hReqs: "Время, филиал, зарплата, выходной",
      hMgrReq: "Нужен сотрудник и неисправности", hApps: "Анкеты и ответы кандидатам",
      hProb: "Испытательный срок и выход", hStaff: "Поиск, роль, статус, филиал",
      hDismissed: "Архив уволенных", hBroadcast: "Сообщение всем или группе",
      hControl: "Исполнить или отменить", hDigest: "Штрафы за 10 дней",
      hSalary: "Расчёт зарплаты к выплате", hAdvance: "Список получающих аванс", hReports: "Отчёты Excel",
      hStats: "Общие цифры", hBranches: "Филиалы и рейтинг", hStaffView: "Просмотр сотрудников",
      hFines: "Штрафы (только просмотр)", hFine: "Оштрафовать сотрудника", hAdmBranches: "Включение в отчёт выходных",
      hUpdate: "Кто обновил, кто нет · напоминание", hReport: "Движение кадров (14 → 14)",
      hItStaff: "Смена имени и филиала", hNames: "История смены имён",
      tItEvents: "✅ Принят / уволен", hItEvents: "Внести в программы / удалить",
      tMStaff: "🛠 Управление сотрудниками", hMStaff: "Роль, статус, филиал, оклад, документы",
      tDayoffRep: "🗓 Отчёт по выходным",
      itPending: "⏳ Ожидают", itHiredP: "🟢 Приняты", itLeftP: "🔴 Уволены",
      itDone: "✅ Выполнено", itAll: "📋 Все", evHired: "Принят на работу", evLeft: "Уволен",
      itEvHelp: "Нового сотрудника внесите в рабочие программы, уволенного — удалите из них. После этого нажмите «✅ Выполнено».",
      itNothing: "Ожидающих задач нет — всё выполнено 🎉", itMarkDone: "✅ Выполнено", itMarked: "✅ Отмечено как выполнено",
      itUndo: "↩️ Вернуть", itUndoQ: "Вернуть в «не выполнено»?", itDoneBy: "Выполнил(а)",
      hNew: "Примите или начните", hActive: "Начатые работы", hDone: "Завершённые работы",
      hCancelled: "Отменённые", thisMonth: "Этот месяц",
      tMgrReq: "🏢 Запросы руководителей", mrNew: "🆕 Новые", mrAccepted: "✅ Принятые", mrClosed: "🚫 Закрытые",
      mrTech: "Неисправность", mrToTech: "🔧 Отправить технику",
      mrToTechQ: "Подтвердить неисправность и отправить всем техникам?",
      mrOpenVac: "📢 Открыть вакансию", mrOpenVacQ: "Открыть вакансию «{0}» и опубликовать в канале?",
      mrClose: "❌ Закрыть", mrCloseQ: "Закрыть запрос? Руководитель получит уведомление.", mrClosedOk: "Запрос закрыт",
      mrSentTech: "Отправлено техникам: {0} ✅", mrNoTech: "Подтверждено, но техники не найдены ⚠️",
      mrVacPosted: "Вакансия #{0} открыта и опубликована ✅",
      mrVacFailed: "Вакансия #{0} открыта, но публикация в канал не удалась ⚠️",
      mrVacOpened: "Вакансия #{0} открыта ✅ (канал не настроен)",
      gMale: "👨 Мужчина", gFemale: "👩 Женщина", gAny: "👥 Неважно", staffNeed: "👥 {0} чел.",
      tBroadcast: "📢 Рассылка",
      bcHint: "Сообщение отправляется через бота. Большая рассылка может занять несколько минут — итог придёт в ваш чат с ботом.",
      bcTarget: "Кому отправить?", bcStaff: "👥 Все сотрудники", bcBranch: "🏢 Один филиал",
      bcManagers: "🧑‍💼 Руководители филиалов", bcCandidates: "🧑 Кандидаты", bcAll: "🌐 Всем",
      bcText: "Текст сообщения", bcPh: "Например: Завтра в 9:00 общее собрание.",
      bcTrust: "🔐 Сообщение с подтверждением", bcTrustHint: "Добавится кнопка «✅ Ko'rib chiqdim» — увидите, кто прочитал",
      bcEmpty: "Напишите текст сообщения.", bcQ: "Отправить сообщение: «{0}»?",
      bcQueued: "Отправляется: {0} получателей ✅", bcSend: "📢 Отправить",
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
  const fmtNum = (n) => (Number(n) || 0).toLocaleString("ru-RU").replace(/\s/g, " ");
  const money = (n) => `${fmtNum(n)} ${T("som")}`;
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
  /** 🤖 AI bo'limlari (ai.js) — yuklanmagan bo'lsa ham panel ishlayveradi. */
  const AI = () => window.GFAI || null;
  const X = () => window.GFX || null;     // 7-bosqich (extra.js): avans, vakansiyalar
  const FC = () => window.GFForms || null; // 📝 anketa savollari/tugmalari/smenalar (formcfg.js)
  const AT = (key, ...a) => (AI() ? AI().A(key, ...a) : key);

  /** Panel ikki darajali: bo'lim tanlanmagan bo'lsa — plitkali MENYU chiziladi va null
   *  qaytadi; tanlangan bo'lsa — ichki sahifa sarlavhasi (‹ menyuga) va kontent qutisi.
   *  tabs: [kalit, "🧾 Nom", kutayotganlar soni, izoh, neytral raqam]. */
  function shell(name, icon, tabs, active, opts = {}) {
    const g = G();
    const me = g.me() || {};
    const cur = tabs.find(([key]) => key === active);
    if (!cur) {
      g.mount(g.pageHead("#/", icon, T(name + "Title"), join(me.name, me.role_title)),
        opts.summary || null,
        g.tiles(tabs.map(([key, label, count, hint, note]) => {
          const [ic, title] = g.splitIcon(label);
          return { icon: ic, title, hint, count, note, href: `#/${name}/${key}` };
        })));
      return null;
    }
    const [, label, , hint] = cur;
    const [ic, title] = g.splitIcon(label);
    const content = h("div");
    g.mount(g.pageHead(`#/${name}`, ic || icon, title, hint || T(name + "Title")), content);
    return content;
  }
  /** Ichki (tafsilot) sahifa: «‹ orqaga» + sarlavha. */
  function page(back, title, sub) {
    const g = G();
    const content = h("div");
    const [ic, text] = g.splitIcon(title);
    g.mount(g.pageHead(back, ic, text, sub), content);
    return content;
  }
  function skeleton(box, n = 3) {
    fill(box, ...Array.from({ length: n }, () => h("div", { class: "skeleton" })));
  }
  const clean = (nodes) => nodes.filter((n) => n !== null && n !== undefined && n !== false);
  const fill = (el, ...nodes) => el.replaceChildren(...clean(nodes));
  const add = (el, ...nodes) => el.append(...clean(nodes));
  const emptyEl = (text, icon) => G().emptyState(icon || "🗂", text || T("empty"));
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
  /** fn shuni qaytarsa — foydalanuvchi o'zi voz kechdi: toast/after ishlamaydi. */
  const SKIP = Symbol("skip");
  /** Amal tugmasi: (tasdiq so'rash) → bajarish → toast; 404/409 da ro'yxat yangilanadi. */
  function act(label, cls, fn, opts = {}) {
    return h("button", { class: "btn " + (cls || ""), type: "button", onclick: async (ev) => {
      const el = ev.currentTarget;
      if (opts.confirm && !(await G().ask(opts.confirm))) return;
      el.disabled = true;
      try {
        const res = await fn();
        if (res === SKIP) return;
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
  function kpis(items, cls) {
    return h("div", { class: "kpis" + (cls ? " " + cls : "") }, ...items.filter(Boolean).map(([label, value, go, tone]) => {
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
      G().chev());
  }
  function empList(box, list, onClick) {
    if (!list.length) return add(box, emptyEl(T("nothingFound")));
    add(box, h("div", { class: "list" }, ...list.map((e) => empRow(e, () => onClick(e)))));
  }

  // ---------------- 🔎 XODIM QIDIRUVI + FILTRLAR (botdagi «🔍 Xodim qidirish» kabi) ----------------
  // Ism / telefon / lavozim matni + filial, lavozim (rol), maqom, forma, diplom.
  const EF_KEYS = ["branch_id", "role", "status", "uniform", "diploma"];
  const EF_LIMIT = 200;   // server shu sondan ko'pini qaytarmaydi
  let EF_OPTS = null;
  async function empSearch(box, { path, stateKey, onPick }) {
    const st = STATE[stateKey] || (STATE[stateKey] = { q: "" });
    const o = EF_OPTS || (EF_OPTS = await api("GET", "/employee-filters"));
    const results = h("div");
    const defs = [
      ["branch_id", T("efBranch"), [["0", T("noBranch")], ...o.branches.map((b) => [String(b.id), b.name])]],
      ["role", T("efRole"), o.roles.map((x) => [x.value, x.label])],
      ["status", T("efStatus"), o.statuses.map((x) => [x.value, x.label])],
      ["uniform", T("efUniform"), o.uniforms.map((x) => [x.value, x.label])],
      ["diploma", T("efDiploma"), o.diplomas.map((x) => [x.value, x.label])],
    ];
    const labelOf = (key, value) => {
      const d = defs.find(([k]) => k === key);
      const hit = d && d[2].find(([v]) => v === String(value));
      return hit ? hit[1] : String(value);
    };
    const sels = {};
    const grid = h("div", { class: "ef-grid" }, ...defs.map(([key, label, items]) => {
      const el = G().select([["", T("efAll")], ...items], st[key] || "");
      el.addEventListener("change", () => { st[key] = el.value; sync(); run(); });
      sels[key] = el;
      return h("label", { class: "ef-f" }, h("span", null, label), el);
    }));
    const setAll = (value) => EF_KEYS.forEach((k) => { st[k] = value; if (sels[k]) sels[k].value = value; });
    const panel = h("div", { class: "ef-panel", hidden: true }, grid,
      h("button", { class: "btn ghost sm", type: "button", onclick: () => { setAll(""); sync(); run(); } }, T("efClear")));
    const toggle = h("button", { class: "btn secondary sm ef-toggle", type: "button", "aria-expanded": "false",
      onclick: () => { panel.hidden = !panel.hidden; toggle.setAttribute("aria-expanded", String(!panel.hidden)); } });
    const chips = h("div", { class: "ef-chips" });
    const bar = h("div", { class: "ef-bar" }, toggle, chips);
    function sync() {
      const active = EF_KEYS.filter((k) => st[k]);
      toggle.textContent = `⚙️ ${T("efFilters")}${active.length ? ` · ${active.length}` : ""}`;
      toggle.classList.toggle("on", active.length > 0);
      fill(chips, ...active.map((k) => h("button", { class: "ef-chip", type: "button",
        "aria-label": `${T("efRemove")}: ${labelOf(k, st[k])}`,
        onclick: () => { st[k] = ""; sels[k].value = ""; sync(); run(); } }, labelOf(k, st[k]), h("span", { "aria-hidden": "true" }, "×"))));
    }
    async function run() {
      skeleton(results, 2);
      try {
        const params = { q: st.q };
        EF_KEYS.forEach((k) => { if (st[k]) params[k] = st[k]; });
        const list = await api("GET", `${path}${qs(params)}`);
        fill(results);
        if (list.length) add(results, h("div", { class: "hint ef-count" },
          T("efFound", list.length >= EF_LIMIT ? `${EF_LIMIT}+` : list.length)));
        empList(results, list, (e) => onPick(e, results));
      } catch (e) { fill(results, notice(e.message)); }
    }
    fill(box, searchBar(st.q, (v) => { st.q = v; run(); }), bar, panel, results);
    sync();
    await run();
  }

  // ---------------- FORMA BLOKLARI (ariza, sinov, oylik, texnik) ----------------
  /** Toshkent vaqti bo'yicha bugundan `plus` kun keyingi sana (YYYY-MM-DD). */
  const tkIso = (plus = 0) => new Date(Date.now() + 5 * 3600 * 1000 + plus * 86400000).toISOString().slice(0, 10);
  const unselect = (chipsEl) => chipsEl.querySelectorAll(".chip-opt.selected").forEach((b) => {
    b.classList.remove("selected"); b.setAttribute("aria-checked", "false"); });
  /** Yashirin formani ochib-yopuvchi tugma. */
  function toggler(label, cls, form, focusEl) {
    return h("button", { class: "btn " + (cls || "secondary"), type: "button", "aria-expanded": "false", onclick: (ev) => {
      form.hidden = !form.hidden;
      ev.currentTarget.setAttribute("aria-expanded", form.hidden ? "false" : "true");
      if (!form.hidden && focusEl) setTimeout(() => focusEl.focus(), 30);
    } }, label);
  }
  /** Sana: «Bugun / Ertaga / Indinga» chiplari + kalendar. */
  function datePick(value) {
    const input = h("input", { class: "field", type: "date", min: tkIso(-30), value: value || tkIso(1) });
    const quick = G().chips([[tkIso(0), T("today")], [tkIso(1), T("tomorrowD")], [tkIso(2), T("dayAfter")]], input.value,
      (v) => { input.value = v; });
    input.addEventListener("input", () => unselect(quick));
    return { el: h("div", { class: "pick-col" }, quick, input), input };
  }
  /** Kun soni: tayyor chiplar + o'zi yozadigan raqam. get() → son yoki null. */
  function daysPick(presets, initial) {
    let val = initial || null;
    const own = h("input", { class: "field", type: "number", min: 1, max: 365, inputmode: "numeric", placeholder: T("customDays") });
    const ch = G().chips(presets.map((n) => [n, T("daysN", n)]), val, (v) => { val = Number(v); own.value = ""; });
    own.addEventListener("input", () => { if (own.value) { val = null; unselect(ch); } });
    return { el: h("div", { class: "pick-col" }, ch, own), get: () => Number(own.value) || val };
  }
  /** Sarlavhali bo'lim kartasi: ikon · nom · (o'ngda belgi/tugma) + tana. */
  function sec(icon, title, right, ...body) {
    return h("section", { class: "sec" },
      h("div", { class: "sec-head" }, h("span", { class: "sec-ic", "aria-hidden": "true" }, icon),
        h("span", { class: "sec-t" }, title), right || null),
      ...clean(body));
  }
  const badge = (text, tone) => h("span", { class: "badge" + (tone ? " " + tone : "") }, text);
  /** Rasm tanlash (siqib, base64). get() → base64 yoki null. */
  function photoPicker(label) {
    const g = G();
    const st = { data: null, url: null };
    const el = h("div");
    const draw = () => {
      if (st.url) {
        return el.replaceChildren(h("div", { class: "photo-preview" }, h("img", { src: st.url, alt: "" }),
          h("button", { class: "remove", type: "button", onclick: () => {
            URL.revokeObjectURL(st.url); st.data = null; st.url = null; draw();
          } }, "✕ " + T("photoRemove"))));
      }
      const input = h("input", { type: "file", accept: "image/*" });
      const lb = h("div", null, label);
      input.addEventListener("change", async () => {
        const file = input.files && input.files[0];
        if (!file) return;
        lb.textContent = g.t("uploading");
        try {
          const blob = await g.compressImage(file, 1600, 0.85);
          if (blob.size > g.maxBytes) throw new Error(g.t("tooBig"));
          st.data = await g.toBase64(blob);
          st.url = URL.createObjectURL(blob);
          draw();
        } catch (e) {
          lb.textContent = label;
          g.toast(e && e.message === g.t("tooBig") ? e.message : g.t("badFormat"), true);
        }
      });
      el.replaceChildren(h("label", { class: "upload small" }, h("span", { class: "big", "aria-hidden": "true" }, "📷"), lb, input));
    };
    draw();
    return { el, get: () => st.data };
  }
  /** 💰 Oylik belgilash formasi: [tugma, forma]. send(value) → Promise. */
  function salaryBox(name, current, send, after) {
    const input = h("input", { class: "field", inputmode: "numeric", maxlength: 100, placeholder: T("salaryPh"),
                               value: current || "" });
    const form = h("div", { class: "inline-form", hidden: !!current }, input, act(T("salarySet"), "", async () => {
      const v = input.value.trim();
      if (!/\d/.test(v)) throw new Error(T("salaryReq"));
      if (!(await G().ask(T("salaryQ", name || "", v)))) return SKIP;
      return send(v);
    }, { ok: T("salarySaved"), after }));
    return [current ? toggler(T("salaryChange"), "secondary", form, input) : null, form];
  }
  /** 🪪 Pasport/diplomni bot chatiga: birorta fayl ham yetmasa — xato sifatida ko'rsatiladi. */
  const docsBtn = (path) => act(T("docsToBot"), "secondary", async () => {
    const r = await api("POST", path);
    if (!r || !r.sent) throw new Error(T("docsFailed"));
    return r;
  }, { ok: (r) => T("docsSent", r.sent) });
  /** Faylni bot chatiga yuborish tugmasi (hujjat, kartochka, rasm). */
  const toBotBtn = (label, path, okText) => act(label, "secondary", () => api("POST", path),
    { ok: (r) => (typeof okText === "function" ? okText(r || {}) : okText) });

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
    const tab = parts[0];
    if (tab === "emp" && parts[1]) return hrEmployee(Number(parts[1]));
    if (tab === "app" && parts[1]) return hrApplication(Number(parts[1]));
    if (tab === "reg" && parts[1]) return hrStaffReg(Number(parts[1]));
    if (tab === "vacancies" && parts[1] && X()) return X().hrVacancyPage(parts[1]);
    if (tab === "chat" && parts[1] && AI()) return AI().hrChat(Number(parts[1]));
    if (tab === "forms" && parts[1] && FC()) return FC().route("#/hr/forms", parts.slice(1));
    STATE.ret = tab ? `#/hr/${tab}` : null;
    const home = HR.home || (HR.home = await api("GET", "/hr"));
    HR.branches = home.branches;
    const c = home.counts;
    const reqs = c.work_hours + c.transfers + c.raises + c.dayoff;
    const box = shell("hr", "👨‍💼", [
      ["regs", T("tRegs"), c.staff_regs, T("hRegs")], ["requests", T("tReqs"), reqs, T("hReqs")],
      ["mreq", T("tMgrReq"), c.manager_requests, T("hMgrReq")], ["apps", T("tApps"), c.apps_new, T("hApps")],
      AI() ? ["chats", AT("tChats"), c.ai_unread || 0, AT("hChats")] : null,
      ["probation", T("tProb"), c.prob_awaiting, T("hProb")], ["staff", T("tStaff"), 0, T("hStaff"), c.employees],
      ["dismissed", T("tDismissed"), 0, T("hDismissed")], ["broadcast", T("tBroadcast"), 0, T("hBroadcast")],
      ["update", T("tUpdTrack"), 0, T("hUpdTrack")],
      X() ? ["vacancies", X().X("tVac"), 0, X().X("hVac")] : null,
      X() ? ["advance", X().X("tAdvance"), 0, X().X("hAdvance")] : null,
      AI() ? ["pool", AT("tPool"), 0, AT("hPool")] : null,
      FC() ? ["forms", FC().F("tForms"), 0, FC().F("hForms")] : null,
    ].filter(Boolean), tab, { summary: kpis([[T("kAppsToday"), c.apps_today, "#/hr/apps"],
      [T("kProbActive"), c.prob_active, "#/hr/probation"], [T("kEmployees"), c.employees, "#/hr/staff"]], "three") });
    HR.home = null;   // keyingi ochilishda yangi raqamlar
    if (!box) return;
    const views = { regs: hrRegs, requests: hrRequests, mreq: hrMgrReqs, apps: hrApps, probation: hrProbation,
                    staff: hrStaff, dismissed: hrDismissed, broadcast: hrBroadcast,
                    update: (b) => updTracker(b, "/hr"), pool: (b) => AI().pool(b, parts[1]),
                    chats: (b) => AI().chatList(b), forms: (b) => FC().list(b, "#/hr/forms"),
                    vacancies: (b) => X().hrVacancies(b), advance: (b) => X().hrAdvance(b) };
    await view(box, () => views[tab](box, home));
  };

  // ---------- 🏢 Rahbar so'rovlari: xodim kerak (vakansiya) / texnik nosozlik ----------
  const GENDERS = { male: "gMale", female: "gFemale", any: "gAny" };
  function mrResult(r, res) {
    if (r.kind === "technical") return res.delivered ? T("mrSentTech", res.delivered) : T("mrNoTech");
    if (res.vacancy_id) {
      return T(res.channel === "posted" ? "mrVacPosted" : res.channel === "failed" ? "mrVacFailed" : "mrVacOpened", res.vacancy_id);
    }
    return T("approved");
  }
  async function hrMgrReqs(box) {
    const status = STATE.mrStatus || "new";
    const list = await api("GET", `/hr/manager-requests${qs({ status })}`);
    const refresh = () => view(box, () => hrMgrReqs(box));
    fill(box, subTabs([["new", T("mrNew")], ["accepted", T("mrAccepted")], ["closed", T("mrClosed")]], status,
      (k) => { STATE.mrStatus = k; refresh(); }));
    if (!list.length) return add(box, emptyEl(null, status === "new" ? "✅" : "🗂"));
    list.forEach((r) => {
      const tech = r.kind === "technical";
      const who = join(r.branch ? `🏢 ${r.branch}` : null, r.manager ? `👤 ${r.manager}` : null);
      const metas = tech
        ? [who, join(r.deadline ? `⏰ ${T("deadline")}: ${r.deadline}` : null), r.details ? `📝 ${r.details}` : null]
        : [who, join(r.staff_count ? T("staffNeed", r.staff_count) : null, GENDERS[r.gender] ? T(GENDERS[r.gender]) : null, r.shift),
           r.experience ? `🎓 ${r.experience}` : null, r.details ? `📝 ${r.details}` : null];
      metas.push(`🗓 ${dt(r.created_at)}`);
      const ok = (res) => mrResult(r, res || {});
      const actions = r.status === "new" ? [
        act(tech ? T("mrToTech") : T("mrOpenVac"), "", () => api("POST", `/hr/manager-requests/${r.id}`, { approve: true }),
          { confirm: tech ? T("mrToTechQ") : T("mrOpenVacQ", r.title || ""), ok, after: refresh, refresh }),
        act(T("mrClose"), "danger", () => api("POST", `/hr/manager-requests/${r.id}`, { approve: false }),
          { confirm: T("mrCloseQ"), ok: T("mrClosedOk"), after: refresh, refresh }),
      ] : [];
      if (tech && r.has_media && r.task_id) actions.push(toBotBtn(T("mediaToBot"), `/tech/tasks/${r.task_id}/media`, T("mediaSent")));
      const title = `${tech ? "🔧" : "➕"} #${r.id} · ${tech ? (r.category || T("mrTech")) : (r.title || "—")}`;
      // Belgi sarlavha yonida: shoshilinch — qizil; yangi bo'lmaganlarda — holati
      const tag = r.urgent && r.status === "new" ? h("span", { class: "badge tag-urgent" }, T("urgent"))
        : r.status !== "new" ? h("span", { class: r.status === "closed" ? "badge off" : "badge" }, r.status_label) : null;
      add(box, h("div", { class: "req" },
        h("div", { class: "req-head" }, h("div", { class: "title" }, title), tag),
        ...metas.filter(Boolean).map((m) => h("div", { class: "meta" }, m)),
        actions.length ? h("div", { class: "card-actions wrap" }, ...actions) : null));
    });
  }

  // ---------- 📢 Xabarnoma (bot «📢 Xabarnoma» / «🔐 Ishonch xabari» bilan bir xil) ----------
  async function hrBroadcast(box) {
    const g = G();
    const branches = HR.branches.length ? HR.branches : (await api("GET", "/hr")).branches;
    const targets = [["staff", T("bcStaff")], ["branch", T("bcBranch")], ["manager", T("bcManagers")],
                     ["candidate", T("bcCandidates")], ["all", T("bcAll")]];
    let target = "staff";
    const brSel = branchSelect(branches, branches[0] ? branches[0].id : "", false);
    const brWrap = h("div", { class: "inline-form", hidden: true }, brSel);
    const msg = g.textArea(3500, T("bcPh"));
    const trust = g.toggleSwitch(T("bcTrust"), T("bcTrustHint"), false);
    fill(box, g.hintBox(T("bcHint")),
      g.group(T("bcTarget"), g.chips(targets, target, (k) => { target = k; brWrap.hidden = k !== "branch"; }), brWrap),
      g.group(T("bcText"), msg.ta, msg.counter), trust.el,
      h("div", { class: "stack" }, act(T("bcSend"), "", async () => {
        const text = msg.ta.value.trim();
        if (text.length < 2) throw new Error(T("bcEmpty"));
        let label = (targets.find(([k]) => k === target) || [, ""])[1];
        if (target === "branch") label = brSel.options[brSel.selectedIndex] ? brSel.options[brSel.selectedIndex].text : label;
        if (!(await g.ask(T("bcQ", label)))) return null;
        const res = await api("POST", "/hr/broadcast", {
          target, text, trust: trust.input.checked, branch_id: target === "branch" ? Number(brSel.value) : null });
        g.toast(T("bcQueued", res.queued));
        msg.reset();
        trust.input.checked = false;
        return res;
      })));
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
      ]), r.has_documents ? h("div", { class: "card-actions wrap" },
        docsBtn(`/hr/staff-regs/${rid}/documents`)) : null);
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
    const order = STATE.appOrder || "new";
    const list = await api("GET", `/hr/applications${qs({ status, sort: order === "new" ? null : "score",
                                                         ai: order === "strong" ? "strong" : null })}`);
    const again = () => view(box, () => hrApps(box));
    const hasAi = !!AI() && list.some((a) => a.ai_status);
    fill(box, subTabs([["new", T("appsNew")], ["interview", T("appsInterview")], ["waiting", T("appsWaiting")],
      ["accepted", T("appsAccepted")], ["rejected", T("appsRejected")]], status, (k) => { STATE.appStatus = k; again(); }),
      hasAi || order !== "new" ? h("div", { class: "order-row" }, G().chips([["new", AT("sortNew")], ["score", AT("sortScore")],
        ["strong", AT("sortStrong")]], order, (k) => { STATE.appOrder = k; again(); })) : null);
    if (!list.length) return add(box, emptyEl());
    add(box, h("div", { class: "list" }, ...list.map((a) => h("button", { class: "row", type: "button",
      onclick: () => G().go(`#/hr/app/${a.id}`) },
      h("span", { class: "ico", "aria-hidden": "true" }, "📄"),
      h("span", { class: "body" }, h("div", { class: "title" }, `#${a.id} · ${a.full_name || "—"}`),
        h("div", { class: "meta" }, join(a.position, a.branch, dt(a.created_at)))),
      AI() ? AI().scorePill(a) : null,
      G().chev()))));
  }

  // ---------- 📄 Ariza sahifasi: nomzod kartasi + qaror paneli (botdagi barcha amallar) ----------
  const initials = (name) => (name || "?").split(/\s+/).filter(Boolean).slice(0, 2)
    .map((w) => Array.from(w)[0]).join("").toUpperCase();
  const PIPE = [["new", "📥", "pipeNew"], ["interview", "📅", "pipeInterview"], ["salary", "💰", "pipeSalary"],
                ["accepted", "✅", "pipeAccepted"]];
  /** Ariza bosqichlari: o'tilgani ✓, joriysi ajralib turadi. */
  function pipeline(a) {
    const iv = a.interview;
    const sal = a.salary.state;
    const accepted = a.status === "accepted";
    const done = { new: true, interview: accepted || !!(iv && iv.attendance === "came"), salary: sal === "agreed", accepted };
    const cur = accepted ? null : sal === "hr_offered" || sal === "candidate_offered" ? "salary"
      : iv && !iv.attendance ? "interview" : null;
    return h("ol", { class: "pipe" + (a.status === "rejected" ? " off" : "") }, ...PIPE.map(([k, ic, label]) =>
      h("li", { class: "pipe-step" + (done[k] ? " done" : "") + (k === cur ? " cur" : "") },
        h("span", { class: "dot", "aria-hidden": "true" }, done[k] ? "✓" : ic), h("span", { class: "lbl" }, T(label)))));
  }
  /** Qabul natijasi (bot HR ga ko'rsatadigan matn bilan bir xil ma'lumot). */
  function acceptResult(r) {
    const warns = [r.manager_unreached ? T("acMgrUnreached") : null, r.no_manager ? T("acNoMgr") : null,
                   r.channel_failed ? T("acChannelFail") : null].filter(Boolean);
    return h("div", { class: "result-card", role: "status" },
      h("div", { class: "rc-head" }, h("span", { class: "rc-ic", "aria-hidden": "true" }, r.emoji || "✅"),
        h("div", null, h("div", { class: "rc-t" }, T("acDone", r.kind_label || "")), h("div", { class: "rc-sub" }, r.full_name || ""))),
      kv([[T("branch"), r.branch], [T("acStart"), r.start_date],
          [T("acPeriod"), r.end_date ? `${r.start_date} — ${r.end_date} (${T("daysN", r.days)})` : null],
          [T("acShift"), r.shift], [T("acSalary"), r.salary], [T("acRole"), r.role_label]]),
      ...warns.map((w) => notice(w)));
  }

  async function hrApplication(aid, banner) {
    const g = G();
    const box = page("#/hr/apps", `📄 #${aid}`);
    const render = (b) => { window.scrollTo({ top: 0, behavior: "smooth" }); return hrApplication(aid, b); };
    const back = () => g.go("#/hr/apps");
    await view(box, async () => {
      const [a, opt] = await Promise.all([api("GET", `/hr/applications/${aid}`),
        HR.branches.length ? null : api("GET", "/hr/employee-options").catch(() => null)]);
      if (opt) HR.branches = opt.branches;
      const post = (path, body) => api("POST", `/hr/applications/${aid}/${path}`, body);
      const again = { after: () => render(), refresh: () => render() };

      // --- Sarlavha kartasi: ism, holat, ⭐ saralash, bosqichlar ---
      const fav = h("button", { class: "fav" + (a.favorite ? " on" : ""), type: "button",
                                "aria-pressed": a.favorite ? "true" : "false", "aria-label": T("favAdd") }, a.favorite ? "★" : "☆");
      fav.addEventListener("click", async () => {
        fav.disabled = true;
        try {
          const r = await post("favorite");
          fav.classList.toggle("on", r.favorite);
          fav.textContent = r.favorite ? "★" : "☆";
          fav.setAttribute("aria-pressed", r.favorite ? "true" : "false");
          g.haptic("light");
          g.toast(T(r.favorite ? "favAdded" : "favRemoved"));
        } catch (e) { g.toast(e.message || T("error"), true); } finally { fav.disabled = false; }
      });
      const tone = { new: "warn", waiting: "warn", rejected: "off" }[a.status] || "";
      const hero = h("div", { class: "app-hero" },
        h("div", { class: "ah-row" }, h("span", { class: "ah-av", "aria-hidden": "true" }, initials(a.full_name)),
          h("div", { class: "ah-tx" }, h("div", { class: "ah-name" }, a.full_name || "—"),
            h("div", { class: "ah-sub" }, join(a.position, a.branch))), fav),
        h("div", { class: "ah-chips" }, badge(a.status_label || a.status, tone),
          a.phone ? h("span", { class: "ah-chip sel" }, `📱 ${a.phone}`) : null,
          a.expected_salary ? h("span", { class: "ah-chip" }, `💰 ${a.expected_salary}`) : null,
          h("span", { class: "ah-chip" }, `🗓 ${dt(a.created_at)}`)),
        pipeline(a),
        a.handled_by ? h("div", { class: "ah-foot" }, `👔 ${join(a.handled_by, dt(a.handled_at))}`) : null);

      // --- Qaror paneli: plitka bosilganda forma shu kartaning ichida ochiladi ---
      const sheet = h("div", { class: "sheet", hidden: true });
      const tileEls = [];
      let openKey = null;
      const closeSheet = () => { openKey = null; sheet.hidden = true; tileEls.forEach((t) => t.classList.remove("on")); };
      const openSheet = (key, title, nodes) => {
        if (openKey === key) return closeSheet();
        openKey = key;
        tileEls.forEach((t) => t.classList.toggle("on", t.dataset.k === key));
        fill(sheet, h("div", { class: "sheet-head" }, h("b", null, title),
          h("button", { class: "sheet-x", type: "button", "aria-label": T("cancel"), onclick: closeSheet }, "✕")), ...nodes);
        sheet.hidden = false;
        setTimeout(() => sheet.scrollIntoView({ behavior: "smooth", block: "nearest" }), 30);
      };

      const acceptForm = (kind0, reaccept) => {
        const o = a.accept;
        let kind = kind0;
        let shift = null;
        const brSel = branchSelect(HR.branches, o.branch_id || (HR.branches[0] ? HR.branches[0].id : ""), false);
        const dp = datePick();
        const days = daysPick([7, 15, 30, 60], 15);
        const daysWrap = g.group(T("acDays"), days.el);
        const note = h("div", { class: "form-note" });
        const sync = () => {
          daysWrap.hidden = kind !== "learner";
          note.textContent = kind === "trial" ? T("acTrialNote", o.trial_days)
            : kind === "learner" ? T("acLearnerNote") : T("acHireNote");
        };
        sync();
        return [
          reaccept ? g.hintBox(T("reacceptHint"), "🔄") : null,
          g.group(T("acKind"), g.chips(o.kinds.map((k) => [k.key, k.label]), kind, (v) => { kind = v; sync(); }), note),
          g.group(T("branch"), brSel),
          g.group(T("acStart"), dp.el),
          g.group(T("acShift"), g.chips(o.shifts.map((s, i) => [i, s]), null, (v) => { shift = Number(v); })),
          daysWrap,
          h("div", { class: "stack" }, act(T("acConfirm"), "", async () => {
            if (shift === null) throw new Error(T("acPickShift"));
            if (!dp.input.value) throw new Error(T("acPickDate"));
            const d = kind === "learner" ? days.get() : null;
            if (kind === "learner" && !(d >= 1 && d <= 365)) throw new Error(T("acPickDays"));
            const label = (o.kinds.find((k) => k.key === kind) || {}).label || kind;
            if (!(await g.ask(T("acQ", a.full_name || "", label)))) return SKIP;
            return post("accept", { kind, branch_id: Number(brSel.value) || null, start_date: dp.input.value,
                                    shift, days: d, reaccept: !!reaccept });
          }, { after: (r) => render(acceptResult(r)), refresh: () => render() })),
        ];
      };

      const interviewForm = () => {
        const last = a.interview || {};
        const dp = datePick();
        const time = h("input", { class: "field", type: "time",
                                  value: /^\d{1,2}:\d{2}$/.test(last.time || "") ? last.time.padStart(5, "0") : "10:00" });
        const times = g.chips(["09:00", "10:00", "11:00", "14:00", "16:00"].map((x) => [x, x]), time.value,
          (v) => { time.value = v; });
        time.addEventListener("input", () => unselect(times));
        const place = h("input", { class: "field", maxlength: 300, placeholder: T("ivPlacePh"), value: last.location || "" });
        const cm = g.textArea(1000, T("ivCommentPh"));
        return [
          a.has_tg ? null : notice(T("noTg")),
          g.group(T("ivDate"), dp.el),
          g.group(T("ivTime"), h("div", { class: "pick-col" }, times, time)),
          g.group(T("ivPlace"), place),
          g.group(T("ivComment"), cm.ta, cm.counter),
          h("div", { class: "stack" }, act(T("ivSend"), "", () => {
            if (!place.value.trim()) throw new Error(T("ivPlaceReq"));
            if (!dp.input.value) throw new Error(T("acPickDate"));
            return post("interview", { date: dp.input.value, time: time.value || "10:00", location: place.value.trim(),
                                       comment: cm.ta.value.trim() || null });
          }, { ok: (r) => (r.channel === "failed" ? `${T("ivSent")} · ${T("ivChannelFail")}` : T("ivSent")), ...again })),
        ];
      };

      const rejectForm = () => {
        const done = { ok: T("rejected"), after: back, refresh: () => render() };
        const [toggle, form] = withReason(T("ownReason"), "secondary", T("reasonPh"), "❌ " + T("reject"),
          (reason) => post("reject", { reason }), done);
        return [h("div", { class: "sec-hint" }, T("appRejectHint")),
          h("div", { class: "options" }, ...a.reject_templates.map((tpl) => act(tpl.label, "secondary opt-btn",
            () => post("reject", { template: tpl.key }), { ...done, confirm: T("rejectQ") }))),
          h("div", { class: "stack" }, toggle, form)];
      };

      const decisions = [];
      if (a.can_accept) {
        decisions.push(["hire", "✅", T("aHire"), "ok"], ["trial", "🧪", T("aTrial"), "ok"],
                       ["learner", "🎓", T("aLearner"), "ok"]);
      }
      if (a.can_interview) {
        decisions.push(["interview", "📅", T(a.interview && !a.interview.attendance ? "aReschedule" : "aInterview"), "info"]);
      }
      if (a.can_wait) decisions.push(["wait", "⏳", T("aWait"), "warn"]);
      if (a.can_reject) decisions.push(["reject", "❌", T("aReject"), "off"]);
      if (a.can_reaccept) decisions.push(["reaccept", "🔄", T("aReaccept"), "info"]);
      const onDecide = async (key, label) => {
        if (key === "wait") {
          if (!(await g.ask(T("waitQ")))) return;
          try {
            await post("wait");
            g.haptic("success");
            g.toast(T("waitOk"));
            render();
          } catch (e) {
            g.toast(e.message || T("error"), true);
            if (e.status === 409 || e.status === 404) render();
          }
          return;
        }
        if (key === "interview") return openSheet(key, `📅 ${label}`, interviewForm());
        if (key === "reject") return openSheet(key, `❌ ${label}`, rejectForm());
        if (key === "reaccept") return openSheet(key, `🔄 ${label}`, acceptForm("hire", true));
        return openSheet(key, `✅ ${T("pipeAccepted")}`, acceptForm(key, false));
      };
      const grid = decisions.length ? h("div", { class: "act-grid" + (decisions.length === 1 ? " one" : "") },
        ...decisions.map(([key, ic, label, tn]) => {
          const b = h("button", { class: `act-tile t-${tn}`, type: "button", "data-k": key, onclick: () => onDecide(key, label) },
            h("span", { class: "at-ic", "aria-hidden": "true" }, ic), h("span", { class: "at-l" }, label));
          tileEls.push(b);
          return b;
        })) : null;
      const decide = grid ? sec("🧭", T("decideTitle"), null, h("div", { class: "sec-hint" }, T("decideHint")), grid, sheet) : null;

      // --- 📅 Suhbat: ✅ keldi / ❌ kelmadi ---
      const iv = a.interview;
      const ivSec = iv ? sec("📅", T("secInterview"),
        iv.attendance ? badge(iv.attendance_label, iv.attendance === "came" ? "" : "off") : null,
        kv([[T("ivDate"), iv.date], [T("ivTime"), iv.time], [T("ivPlace"), iv.location], [T("ivComment"), iv.comment],
            [T("ivAnswer"), iv.answer]]),
        iv.attendance ? null : h("div", { class: "card-actions wrap" },
          act(T("ivCame"), "", () => api("POST", `/hr/interviews/${iv.id}/attendance`, { came: true }), { ok: T("ivMarked"), ...again }),
          act(T("ivAbsent"), "danger", () => api("POST", `/hr/interviews/${iv.id}/attendance`, { came: false }),
            { ok: T("ivMarked"), ...again }))) : null;

      // --- 💰 Oylik kelishuvi: taklif ⇄ qarshi taklif ⇄ rozi ---
      const s = a.salary;
      const editable = !["accepted", "rejected"].includes(a.status);
      let salSec = null;
      if (editable || s.state !== "none") {
        const amt = s.amount || "—";
        const line = { none: T("salNone"), hr_offered: T("salHr", amt), candidate_offered: T("salCand", amt),
                       agreed: T("salAgreed", amt) }[s.state];
        const inp = h("input", { class: "field", maxlength: 100, inputmode: "text", placeholder: T("salOfferPh") });
        const offerForm = h("div", { class: "inline-form", hidden: s.state === "candidate_offered" || s.state === "agreed" }, inp,
          act(T("salOffer"), "", () => {
            if (!/\d/.test(inp.value)) throw new Error(T("salaryReq"));
            return post("salary-offer", { amount: inp.value.trim() });
          }, { ok: (r) => (r.delivered ? T("salOfferOk") : T("savedNoTg")), ...again }));
        salSec = sec("💰", T("secSalary"),
          editable && s.state === "candidate_offered" ? badge(T("salYourTurn"), "warn") : s.state === "agreed" ? badge("✓") : null,
          h("div", { class: "sal-line s-" + s.state }, line),
          editable && s.state === "candidate_offered" ? h("div", { class: "card-actions wrap" },
            act(T("salAgree"), "", () => post("salary-agree"), { confirm: T("salAgreeQ", amt), ok: T("salAgreedOk"), ...again }),
            toggler(T("salNewOffer"), "secondary", offerForm, inp)) : null,
          editable && s.state === "agreed" ? h("div", { class: "card-actions wrap" },
            toggler(T("salNewOffer"), "secondary", offerForm, inp)) : null,
          editable ? offerForm : null);
      }

      // --- 🏁 Qabul qilingan: sinov / ishga chiqish holati ---
      const pr = a.presence;
      const presSec = pr && pr.probation_state ? sec("🏁", T("secPresence"), null,
        kv([[T("status"), pr.probation_state], [T("acStart"), pr.start_date], [T("acEnd"), pr.end_date]]),
        h("button", { class: "link-btn small", type: "button", onclick: () => g.go("#/hr/probation") }, T("toProbation") + " ›"))
        : null;

      const info = sec("👤", T("secInfo"), null, kv([
        ["💼", a.position], ["🏢", a.branch], ["📱", a.phone], ["📅", a.birth_date],
        ["🌆", join(a.city, a.district)], ["📍", a.address], ["🕒", a.shift], ["🎓", a.education],
        ["⏳", a.exp_years], ["💰", a.expected_salary || a.prev_salary], ["🌍", a.languages],
        ["💻", a.computer_level], ["✍️", a.reason]]));

      // --- 🗒 Ichki izoh ---
      const note = g.textArea(1000, T("commentPh"));
      note.ta.value = a.hr_comment || "";
      note.ta.dispatchEvent(new Event("input"));
      const noteText = h("div", { class: "note-text" + (a.hr_comment ? "" : " muted") }, a.hr_comment || T("noComment"));
      const noteForm = h("div", { class: "inline-form", hidden: true }, note.ta, note.counter,
        act(T("commentSave"), "", () => post("comment", { text: note.ta.value.trim() }), { ok: T("saved"), after: (r) => {
          noteText.textContent = r.hr_comment || T("noComment");
          noteText.classList.toggle("muted", !r.hr_comment);
          noteForm.hidden = true;
        } }));
      // Rad etilgan arizada hr_comment — nomzodga yuborilgan matnning o'zi (sarlavhasiz):
      // tahrirlanmaydi, sabab alohida ko'rsatiladi
      const rejected = a.status === "rejected";
      const noteSec = rejected ? (a.hr_comment || a.reject_reason ? sec("❌", T("secRejected"),
        a.reject_reason ? badge(a.reject_reason, "off") : null,
        a.hr_comment ? h("div", { class: "sec-hint" }, T("rejSentText")) : null,
        a.hr_comment ? h("div", { class: "note-text sent-text" }, a.hr_comment) : null) : null)
        : sec("🗒", T("secNote"), h("button", { class: "link-btn small", type: "button", onclick: () => {
          noteForm.hidden = !noteForm.hidden;
          if (!noteForm.hidden) note.ta.focus();
        } }, T("edit")), noteText, noteForm);

      // --- 🧰 Nomzodga xabar · kartochkani botga ---
      const msg = g.textArea(3500, T("msgPh"));
      const msgForm = h("div", { class: "inline-form", hidden: true }, msg.ta, msg.counter,
        act("📤 " + T("send"), "", () => {
          if (!msg.ta.value.trim()) throw new Error(T("bcEmpty"));
          return post("message", { text: msg.ta.value.trim() });
        }, { ok: T("msgSent"), after: () => { msg.reset(); msgForm.hidden = true; } }));
      const tools = sec("🧰", T("secTools"), null,
        h("div", { class: "card-actions wrap" },
          a.has_tg ? toggler(T("msgCand"), "secondary", msgForm, msg.ta) : null,
          toBotBtn(T("toBot"), `/hr/applications/${aid}/send-card`, T("toBotOk"))),
        a.has_tg ? msgForm : h("div", { class: "sec-hint", style: "margin-top:10px" }, T("noTg")));

      fill(box, hero, banner || null, AI() ? AI().appCard(aid) : null, decide, ivSec, salSec, presSec, info, noteSec, tools);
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
        // 🔁 Uzaytirish — kun chiplari kartochka ichida ochiladi
        let extForm = null;
        if (key !== "awaiting") {
          const days = daysPick([3, 7, 10, 15, 30], 7);
          extForm = h("div", { class: "inline-form", hidden: true }, h("div", { class: "grp-label" }, T("extendDays")), days.el,
            act(T("extend"), "", async () => {
              const n = days.get();
              if (!(n >= 1 && n <= 365)) throw new Error(T("acPickDays"));
              if (!(await G().ask(T("extendQ", name, n)))) return SKIP;
              return api("POST", `/hr/probations/${p.id}/extend`, { days: n });
            }, { ok: (r) => T("extendOk", r.end_date), after: refresh, refresh }));
          actions.push(toggler(T("extend"), "secondary", extForm));
        }
        add(box, card(name, [join(p.position, p.branch), p.state, `📅 ${p.start_date} → ${p.end_date}`], actions, extForm));
      });
    }
    if (!any) add(box, emptyEl());
  }

  async function hrStaff(box, _home, opts = {}) {
    const ret = opts.ret || "#/hr/staff";
    await empSearch(box, { path: "/hr/employees", stateKey: "staff",
      onPick: (e) => { STATE.ret = ret; G().go(`#/hr/emp/${e.user_id}`); } });
  }

  async function hrEmployee(uid) {
    const back = STATE.ret && /staff|update/.test(STATE.ret) ? STATE.ret : "#/hr/staff";
    const box = page(back, "👤");
    await view(box, async () => {
      const [p, opt] = await Promise.all([api("GET", `/hr/employees/${uid}`), api("GET", "/hr/employee-options")]);
      const refresh = () => hrEmployee(uid);
      G().mount(G().pageHead(back, "👤", p.full_name || "—", join(p.position, p.branch_name)), box);
      fill(box, kv([
        ["💼", p.position], ["🏢", p.branch_name || T("noBranch")], ["🏷", p.emp_status_label], ["📱", p.phone],
        ["👪", p.parent_phone], ["📅", p.birth_date], ["📍", p.address], ["🕒", p.work_hours], ["🛌", p.rest_day],
        ["🎓", p.education], ["💰", p.monthly_salary], ["⏳", p.since], ["🧩", p.extra_info],
      ]));
      // 💰 Oylik belgilash (bot «💰 Oylik belgilash» bilan bir xil) · 🪪 hujjatlar bot chatiga
      const [salT, salF] = salaryBox(p.full_name, p.monthly_salary,
        (value) => api("POST", `/hr/employees/${uid}/salary`, { value }), refresh);
      const btns = clean([salT, p.has_documents
        ? docsBtn(`/hr/employees/${uid}/documents`) : null]);
      add(box, btns.length ? h("div", { class: "card-actions wrap" }, ...btns) : null,
      p.monthly_salary ? null : h("div", { class: "grp-label", style: "margin-top:14px" }, T("salarySet")), salF,
      h("h2", null, T("manage")));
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
        fill(results, ...(list.length ? list.map((d) => {
          // ♻️ Ishga qayta olish: filial (oldingisi tanlangan) + oylik (oldingisi yozilgan)
          const brSel = branchSelect(HR.branches, d.branch_id || (HR.branches[0] ? HR.branches[0].id : ""), false);
          const sal = h("input", { class: "field", maxlength: 100, inputmode: "numeric", placeholder: T("salaryPh"),
                                   value: d.monthly_salary || "" });
          const form = h("div", { class: "inline-form", hidden: true }, G().labeled(T("branch"), brSel),
            G().labeled(T("rehireSalary"), sal), act(T("rehireGo"), "", async () => {
              if (!brSel.value) throw new Error(T("pick"));
              if (!/\d/.test(sal.value)) throw new Error(T("salaryReq"));
              const bn = brSel.options[brSel.selectedIndex] ? brSel.options[brSel.selectedIndex].text : "";
              if (!(await G().ask(T("rehireQ", d.full_name || "", bn)))) return SKIP;
              return api("POST", `/hr/dismissed/${d.id}/rehire`, { branch_id: Number(brSel.value), salary: sal.value.trim() });
            }, { ok: (r) => T("rehireOk", r.full_name || d.full_name || ""), after: run, refresh: run }));
          return card(d.full_name || "—",
            [join(d.position, d.branch), d.phone, `${T("dismissedAt")}: ${dt(d.dismissed_at)}`,
             d.reason ? `${T("reason")}: ${d.reason}` : null, d.monthly_salary ? `💰 ${d.monthly_salary}` : null],
            [toggler(T("rehire"), "secondary", form, sal)], form);
        }) : [emptyEl(T("nothingFound"))]));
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
    const tab = parts[0];
    const views = { control: (b) => finesControl(b, "finance", true), digest: finDigest, salary: finSalary,
                    advance: finAdvance, reports: (b) => reportsView(b, "finance") };
    // Menyuda: shu oy jarimalari holati (kutilayotganlar plitkada raqam bilan)
    const ov = views[tab] ? null : await api("GET", `/finance${qs({ scope: "cur" })}`).catch(() => null);
    const c = ov ? ov.counts : null;
    const box = shell("finance", "🧮", [
      ["control", T("tControl"), c ? c.pending.count : 0, T("hControl")], ["digest", T("tDigest"), 0, T("hDigest")],
      ["salary", T("tSalary"), 0, T("hSalary")], ["advance", T("tAdvance"), 0, T("hAdvance")],
      ["reports", T("tReports"), 0, T("hReports")],
    ], tab, { summary: c ? kpis([[`${T("stPending")} · ${T("thisMonth")}`, c.pending.count, "#/finance/control", c.pending.count ? "warn" : null],
      [T("stExecuted"), c.executed.count], [T("stCancelled"), c.cancelled.count, null, c.cancelled.count ? "off" : null]], "three") : null });
    if (!box) return;
    await view(box, () => views[tab](box));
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
    await empSearch(box, { path: "/finance/employees", stateKey: "sal",
      onPick: (e, results) => salaryCard(results, e.user_id) });
  }
  async function salaryCard(box, uid) {
    skeleton(box, 2);
    const s = await api("GET", `/finance/employees/${uid}/salary`).catch((e) => { fill(box, notice(e.message)); return null; });
    if (!s) return;
    const names = { fines: T("dFines"), advance: T("dAdvance"), medicines: T("dMedicines"), kpi: T("dKpi") };
    // 💰 Oylik belgilash / ✏️ o'zgartirish (bot «💰 Oylik belgilash» bilan bir xil servis)
    const [salT, salF] = salaryBox(s.full_name, s.has_salary ? fmtNum(s.base) : null,
      (value) => api("POST", `/finance/employees/${uid}/salary/set`, { value, action: s.has_salary ? "raise" : "set" }),
      () => salaryCard(box, uid));
    fill(box, h("div", { class: "req" },
      h("div", { class: "title" }, `${s.full_name || "—"} · ${s.period}`),
      h("div", { class: "meta" }, join(s.position, s.branch)),
      s.has_salary ? kv([[T("salaryBase"), money(s.base)],
        ...s.deductions.filter((d) => d.amount).map((d) => [`➖ ${names[d.key]}${d.count ? ` (${d.count})` : ""}`, money(d.amount)]),
        [`✅ ${T("finalSalary")}`, money(s.final)]]) : notice(T("noSalary")),
      s.has_salary ? h("div", { class: "card-actions wrap" }, act(T("sendToEmp"), "secondary",
        () => api("POST", `/finance/employees/${uid}/salary/send`), { confirm: T("sendToEmpQ", s.full_name || ""), ok: T("sent") }),
        salT) : null, salF),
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
    const tab = parts[0];
    if (tab === "emp" && parts[1]) return dirEmployee(Number(parts[1]));
    if (tab === "forms" && parts[1] && FC()) return FC().route("#/director/forms", parts.slice(1));
    STATE.ret = tab ? `#/director/${tab}` : null;
    const AN = window.GFAN;
    // Bosh sahifada (bo'lim tanlanmagan) — «Bu oy qisqacha» puls kartasi (asinxron yuklanadi)
    const pulseSlot = !tab && AN ? h("div", { class: "an-pulse-slot" }) : null;
    const box = shell("director", "📈", [
      AN ? ["analytics", AN.N("tAn"), 0, AN.N("hAn")] : null,
      ["stats", T("tStats"), 0, T("hStats")], ["branches", T("tBranches"), 0, T("hBranches")],
      ["staff", T("tStaff"), 0, T("hStaffView")], ["fines", T("tFines"), 0, T("hFines")],
      ["fine", T("tFine"), 0, T("hFine")], ["reports", T("tReports"), 0, T("hReports")],
      AI() ? ["ai", AT("tDirAi"), 0, AT("hDirAi")] : null,
      // 👑 Administratorning funksiyalari — direktorda ham (rol/maqom/filial, yangilash
      // kampaniyasi, dam olish hisoboti, AI va anketa sozlamalari)
      ["mstaff", T("tMStaff"), 0, T("hMStaff")],
      ["update", T("tUpdate"), 0, T("hUpdate")],
      ["dayoff", T("tDayoffRep"), 0, T("hAdmBranches")],
      AI() ? ["aiset", AT("tAi"), 0, AT("hAi")] : null,
      FC() ? ["forms", FC().F("tForms"), 0, FC().F("hForms")] : null,
    ].filter(Boolean), tab, { summary: pulseSlot });
    if (!box) {
      if (pulseSlot) AN.pulse().then((n) => { if (n) pulseSlot.replaceChildren(n); });
      return;
    }
    const views = { analytics: (b) => AN.view(b), stats: dirStats, branches: dirBranches, staff: dirStaff,
                    fines: (b) => finesControl(b, "director", false),
                    fine: dirFine, reports: (b) => reportsView(b, "director"), ai: (b) => AI().director(b, parts[1]),
                    mstaff: (b) => hrStaff(b, null, { ret: "#/director/mstaff" }), update: admUpdate,
                    dayoff: admBranches, aiset: (b) => AI().admin(b), forms: (b) => FC().list(b, "#/director/forms") };
    await view(box, () => views[tab](box));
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
    await empSearch(box, { path: "/director/employees", stateKey: "dstaff",
      onPick: (e) => G().go(`#/director/emp/${e.user_id}`) });
  }

  async function dirEmployee(uid) {
    const box = page("#/director/staff", "👤");
    await view(box, async () => {
      const p = await api("GET", `/director/employees/${uid}`);
      G().mount(G().pageHead("#/director/staff", "👤", p.full_name || "—", join(p.position, p.branch_name)), box);
      fill(box, kv([["💼", p.position], ["🏢", p.branch_name], ["🏷", p.emp_status_label], ["📱", p.phone],
        ["🕒", p.work_hours], ["🛌", p.rest_day], ["🎓", p.education], ["💰", p.monthly_salary], ["⏳", p.since]]),
      p.has_documents ? h("div", { class: "card-actions wrap" },
        docsBtn(`/director/employees/${uid}/documents`)) : null);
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
    const tab = parts[0];
    if (tab === "forms" && parts[1] && FC()) return FC().route("#/admin/forms", parts.slice(1));
    STATE.ret = tab ? `#/admin/${tab}` : null;
    const box = shell("admin", "👑", [
      ["stats", T("tStats"), 0, T("hStats")], ["branches", T("tBranches"), 0, T("hAdmBranches")],
      ["update", T("tUpdate"), 0, T("hUpdate")], ["staff", T("tStaff"), 0, T("hStaff")],
      AI() ? ["ai", AT("tAi"), 0, AT("hAi")] : null,
      FC() ? ["forms", FC().F("tForms"), 0, FC().F("hForms")] : null,
    ].filter(Boolean), tab);
    if (!box) return;
    const views = { stats: admStats, branches: admBranches, update: admUpdate,
                    staff: (b) => hrStaff(b, null, { ret: "#/admin/staff" }), ai: (b) => AI().admin(b),
                    forms: (b) => FC().list(b, "#/admin/forms") };
    await view(box, () => views[tab](box));
  };

  async function admStats(box) {
    const s = await api("GET", "/admin");
    const a = s.applications;
    const r = s.roles || {};
    fill(box, kpis([
      [T("kUsers"), s.users], [T("kEmployees"), s.employees], [T("kBranches"), s.branches],
      [T("kVacancies"), `${s.vacancies.active} / ${s.vacancies.total}`], [T("kAppsTotal"), a.total],
      [T("kApps"), a.new, null, a.new ? "warn" : null], [T("kWeek"), a.week], [T("kAccepted"), a.accepted],
    ]), h("h2", null, T("tUpdTrack")), kpis([
      [T("updDone"), s.profile_update.done, "#/admin/update", "ok"],
      [T("updWaiting"), s.profile_update.waiting, "#/admin/update", s.profile_update.waiting ? "warn" : null],
    ]), h("h2", null, T("kUsers")),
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

  // ---------- 🔄 Ma'lumot yangilash kuzatuvi: kim yangiladi / kim yo'q + ⏰ eslatma ----------
  // Admin («🔄 Ma'lumot yangilash») va HR («🔄 Ma'lumot yangilash») uchun bitta ekran:
  // foiz halqasi, Kutilmoqda/Yangiladi/Hammasi segmenti, filial filtri, qidiruv,
  // ommaviy va birma-bir eslatma, so'rovni bekor qilish, filiallar kesimi.
  const UPD = { state: "waiting", branch: null, q: "", open: null };
  const AV_COLORS = ["#ff9500", "#34c759", "#007aff", "#af52de", "#ff2d55", "#30b0c7", "#5856d6", "#a2845e",
                     "#00c7be", "#ff3b30"];
  /** Ism bo'yicha doimiy rang (bir odam har doim bir xil rangda). */
  const avColor = (name) => {
    let x = 0;
    for (const ch of String(name || "")) x = (x * 31 + ch.codePointAt(0)) >>> 0;
    return AV_COLORS[x % AV_COLORS.length];
  };
  /** Foiz halqasi (Apple Activity uslubi) — ochilganda to'lib boradi. */
  function ring(percent) {
    const NS = "http://www.w3.org/2000/svg";
    const r = 42;
    const c = 2 * Math.PI * r;
    const svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "0 0 96 96");
    svg.setAttribute("aria-hidden", "true");
    const circle = (cls) => {
      const el = document.createElementNS(NS, "circle");
      el.setAttribute("cx", "48"); el.setAttribute("cy", "48"); el.setAttribute("r", String(r));
      el.setAttribute("class", cls);
      return el;
    };
    const val = circle("val");
    val.style.strokeDasharray = c.toFixed(2);
    val.style.strokeDashoffset = c.toFixed(2);
    if (!percent) val.style.opacity = "0";
    svg.append(circle("track"), val);
    requestAnimationFrame(() => requestAnimationFrame(() => {
      val.style.strokeDashoffset = (c * (1 - Math.min(100, percent) / 100)).toFixed(2);
    }));
    return h("div", { class: "ring", role: "img", "aria-label": `${percent}%` }, svg, h("b", null, `${percent}%`));
  }
  const updStat = (cls, label, n) => h("div", { class: "upd-stat" }, h("i", { class: "lg " + cls }),
    h("span", null, label), h("b", null, String(n)));

  function updPersonDetails(p, base, refresh, remind) {
    const done = p.state === "done";
    const actions = [];
    if (!done) actions.push(h("button", { class: "btn secondary", type: "button",
                                          onclick: (ev) => remind(ev.currentTarget) }, T("updRemindBtn")));
    actions.push(h("button", { class: "btn secondary", type: "button",
                               onclick: () => G().go(`#/hr/emp/${p.user_id}`) }, T("updProfile")));
    if (!done) {
      actions.push(act(T("updCancel"), "danger", () => api("POST", `${base}/profile-update/${p.user_id}/cancel`),
        { confirm: T("updCancelQ", p.full_name || ""), ok: T("updCancelled"), after: refresh, refresh }));
    }
    return [kv([
      [T("phone"), p.phone], [T("position"), p.position], [T("updRequested"), dt(p.requested_at)],
      [T("updUpdatedAt"), done ? dt(p.updated_at) : null],
      [T("updRemindedAt"), p.remind_count ? T("updTimes", dt(p.reminded_at), p.remind_count) : null],
    ]), h("div", { class: "card-actions" }, ...actions)];
  }

  /** Xodim qatori: avatar · ism-familiya · filial/lavozim · holat · ⏰ (bosilsa — tafsilot). */
  function updPersonRow(p, base, refresh, showPill) {
    const done = p.state === "done";
    const x = h("div", { class: "person-x", hidden: true });
    const remind = async (btn) => {
      btn.disabled = true;
      try {
        const res = await api("POST", `${base}/profile-update/remind`, { user_id: p.user_id });
        if (res.delivered === false) G().toast(T("updRemindFailed"), true);
        else G().toast(T("updReminded", p.full_name || ""));
        await refresh();
      } catch (e) {
        G().toast(e.message || T("error"), true);
        if (e.status === 409 || e.status === 404) await refresh();
      } finally { btn.disabled = false; }
    };
    const bell = done ? null : h("button", { class: "icon-btn warn", type: "button", "aria-label": T("updRemind"),
      title: T("updRemind"), onclick: (ev) => { ev.stopPropagation(); remind(ev.currentTarget); } }, G().icon("bell"));
    const row = h("div", { class: "row person", role: "button", tabindex: "0", "aria-expanded": "false" },
      h("span", { class: "av", style: `--av:${avColor(p.full_name)}`, "aria-hidden": "true" }, initials(p.full_name)),
      h("span", { class: "body" }, h("div", { class: "title" }, p.full_name || "—"),
        h("div", { class: "meta" }, join("🏢 " + (p.branch || T("noBranch")), p.position)),
        done ? h("div", { class: "meta" }, "✅ " + dt(p.updated_at)) : null),
      h("span", { class: "side" },
        showPill ? h("span", { class: "state-pill " + p.state }, done ? T("updDone") : T("updWaiting")) : null, bell),
      x);
    const setOpen = (open) => {
      if (open && !x.childNodes.length) fill(x, ...updPersonDetails(p, base, refresh, remind));
      x.hidden = !open;
      row.setAttribute("aria-expanded", open ? "true" : "false");
    };
    const toggle = () => {
      const open = x.hidden;
      setOpen(open);
      UPD.open = open ? p.user_id : null;
      G().haptic("light");
    };
    row.addEventListener("click", (ev) => { if (!x.contains(ev.target)) toggle(); });
    row.addEventListener("keydown", (ev) => {
      if ((ev.key === "Enter" || ev.key === " ") && ev.target === row) { ev.preventDefault(); toggle(); }
    });
    if (UPD.open === p.user_id) setOpen(true);
    return row;
  }

  async function updTracker(box, base, opts = {}) {
    const st = UPD;
    const rerender = () => updTracker(box, base, opts).catch((e) => G().toast(e.message || T("error"), true));
    const d = await api("GET", `${base}/profile-update/tracker${qs({ state: st.state, branch_id: st.branch, q: st.q })}`);
    const s = d.summary;
    fill(box);
    if (!s.total) {
      add(box, G().emptyState("🔄", T("updNoCampaign"), T("updNoCampaignH")));
      if (opts.extra) { add(box, opts.extra); if (opts.extra.openForm) opts.extra.openForm(); }
      return;
    }
    const brs = d.branches;
    const curBr = st.branch ? brs.find((b) => b.id === st.branch) : null;
    if (st.branch && !curBr) st.branch = null;
    const waitingHere = curBr ? curBr.waiting : s.waiting;

    add(box, h("div", { class: "upd-hero" }, ring(s.percent), h("div", { class: "upd-stats" },
      updStat("ok", T("updDone"), s.done), updStat("warn", T("updWaiting"), s.waiting),
      updStat("all", T("updTotal"), s.total))));
    add(box, subTabs([["waiting", T("updWaiting"), s.waiting], ["done", T("updDone")], ["all", T("updAllState")]],
      st.state, (k) => { st.state = k; st.open = null; G().haptic("light"); rerender(); }));
    const named = brs.filter((b) => b.id);
    if (named.length > 1) {
      const chip = (id, label, n) => h("button", { class: "tab" + (st.branch === id ? " active" : ""), type: "button",
        onclick: () => { st.branch = id; st.open = null; G().haptic("light"); rerender(); } },
        label, n ? h("span", { class: "n" }, String(n)) : null);
      add(box, h("div", { class: "tabs" }, chip(null, T("updAllBr")),
        ...named.map((b) => chip(b.id, b.name, st.state === "done" ? 0 : b.waiting))));
    }
    add(box, searchBar(st.q, (v) => { st.q = v; st.open = null; rerender(); }));
    if (waitingHere && st.state !== "done") {
      add(box, h("div", { class: "bulk" }, h("span", { class: "ic", "aria-hidden": "true" }, G().icon("bell")),
        h("div", { class: "tx" }, h("b", null, curBr ? T("updBulkTBr", waitingHere, curBr.name) : T("updBulkT", waitingHere)),
          T("updBulkH")),
        act(T("updRemind"), "", async () => {
          if (!(await G().ask(T("updRemindQ", waitingHere)))) return SKIP;
          return api("POST", `${base}/profile-update/remind`, curBr ? { branch_id: curBr.id } : {});
        }, { ok: (res) => T("updRemindQueued", res.total), after: rerender, refresh: rerender })));
    }

    const items = d.items;
    add(box, h("h2", null, `${T("updPeople")} · ${items.length}`));
    if (!items.length) {
      const allDone = st.state === "waiting" && !st.q;
      add(box, G().emptyState(allDone ? "🎉" : "🔍",
        st.q ? T("nothingFound") : allDone ? T("updNoneWaiting") : T("updNoneDone"),
        st.q ? null : allDone ? T("updNoneWaitingH") : T("updNoneDoneH")));
    } else {
      add(box, h("div", { class: "list" }, ...items.map((p) => updPersonRow(p, base, rerender, st.state === "all"))));
      if (st.state !== "done") add(box, h("div", { class: "list-foot" }, T("updCooldown")));
    }

    if (brs.length) {
      add(box, h("h2", null, T("updByBranch")), h("div", { class: "list" }, ...brs.map((b) => {
        const pct = b.total ? Math.round((b.done * 100) / b.total) : 0;
        const on = !!b.id && st.branch === b.id;
        return h("button", { class: "row br-row" + (on ? " on" : ""), type: "button", disabled: !b.id,
          onclick: () => { st.branch = on ? null : b.id; st.open = null; rerender(); window.scrollTo({ top: 0, behavior: "smooth" }); } },
          h("span", { class: "ico", "aria-hidden": "true" }, "🏢"),
          h("span", { class: "body" }, h("div", { class: "title" }, b.name || T("noBranch")),
            h("div", { class: "bar" }, h("i", { style: `width:${pct}%` })),
            h("div", { class: "meta" }, h("span", null, `${T("updDone")}: ${b.done} / ${b.total}`),
              b.waiting ? h("span", null, `${T("updWaiting")}: ${b.waiting}`) : null)),
          h("span", { class: "pct" }, `${pct}%`));
      })));
    }
    if (opts.extra) add(box, opts.extra);
  }

  /** Admin: «📨 Yangi so'rov yuborish» — ochiladigan forma (barcha / filial / bitta / HR). */
  async function updNewRequest(onSent) {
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
        empList(results, list, (e) => {
          picked = e;
          pickedLabel.textContent = `👤 ${e.full_name} · ${join(e.position, e.branch)}`;
          pickedLabel.hidden = false;
          fill(results);
        });
      } catch (e) { fill(results, notice(e.message)); }
    }), pickedLabel, results);
    const sync = () => { brWrap.hidden = scopeSel.value !== "branch"; empWrap.hidden = scopeSel.value !== "one"; };
    scopeSel.addEventListener("change", sync);
    const form = h("div", { class: "sheet", hidden: true },
      h("div", { class: "sheet-head" }, h("b", null, T("updNewReq")),
        h("button", { class: "sheet-x", type: "button", "aria-label": T("cancel"), onclick: () => { form.hidden = true; } },
          G().icon("x"))),
      h("div", { class: "form-note" }, T("updNewReqH")),
      G().labeled(T("updScope"), scopeSel), brWrap, empWrap,
      h("div", { class: "stack" }, act("📨 " + T("send"), "", async () => {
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
        if (!(await G().ask(T("updQ", label, count)))) return SKIP;
        return api("POST", "/admin/profile-update", body);
      }, { ok: (res) => T("updSent", res.total), after: async () => { form.hidden = true; await onSent(); } })));
    sync();
    const openBtn = h("button", { class: "btn secondary", type: "button", onclick: () => {
      form.hidden = !form.hidden;
      if (!form.hidden) setTimeout(() => form.scrollIntoView({ behavior: "smooth", block: "nearest" }), 30);
    } }, T("updNewReq"));
    const wrap = h("div", { style: "margin-top:22px" }, openBtn, form);
    wrap.openForm = () => { form.hidden = false; };
    return wrap;
  }

  async function admUpdate(box) {
    let extra = null;
    const reload = () => updTracker(box, "/admin", { extra });
    extra = await updNewRequest(reload);
    await reload();
  }

  // =====================================================================
  //                                IT
  // =====================================================================
  P.meta.it = { icon: "🖥", title: { uz: "IT xodim paneli", ru: "Панель IT" },
                hint: { uz: "Kadrlar harakati, ism va filial o'zgartirish", ru: "Движение кадров, смена имени и филиала" } };
  const IT = { branches: [] };

  P.routes.it = async (parts) => {
    const tab = parts[0];
    // Menyuda «⏳ kutilmoqda» soni ko'rinsin (moliyadagi jarimalar kabi)
    const pending = tab ? 0 : ((await api("GET", "/it/events")).counts || {}).pending || 0;
    const box = shell("it", "🖥", [["events", T("tItEvents"), pending, T("hItEvents")],
      ["report", T("tReport"), 0, T("hReport")], ["staff", T("tStaff"), 0, T("hItStaff")],
      ["names", T("tNames"), 0, T("hNames")]], tab);
    if (!box) return;
    const views = { events: itEvents, report: itReport, staff: itStaff, names: itNames };
    await view(box, () => views[tab](box));
  };

  // ---- ✅ Ishga olindi / bo'shatildi: IT dasturlarga kiritadi → ✅ ----
  async function itEvents(box, pageNo = 0) {
    const status = STATE.itEvStatus || "pending";
    const d = await api("GET", "/it/events" + qs({ status, page: pageNo }));
    const c = d.counts;
    const refresh = () => view(box, () => itEvents(box, status === "pending" ? 0 : pageNo));
    const pick = (k) => { STATE.itEvStatus = k; view(box, () => itEvents(box)); };
    fill(box,
      kpis([[T("itPending"), c.pending, null, c.pending ? "warn" : null],
            [T("itHiredP"), c.pending_hired], [T("itLeftP"), c.pending_left, null, c.pending_left ? "off" : null]], "three"),
      subTabs([["pending", T("itPending"), c.pending], ["done", T("itDone")], ["all", T("itAll")]], status, pick),
      status === "pending" ? notice(T("itEvHelp")) : null);
    if (!d.items.length) {
      return add(box, status === "pending" ? emptyEl(T("itNothing"), "🎉") : emptyEl());
    }
    d.items.forEach((e) => add(box, itEventCard(e, refresh)));
    if (pageNo > 0 || d.has_next) {
      const go = (n) => view(box, () => itEvents(box, n));
      add(box, h("div", { class: "pager" },
        h("button", { class: "btn secondary", type: "button", disabled: pageNo === 0, onclick: () => go(pageNo - 1) }, T("prev")),
        h("button", { class: "btn secondary", type: "button", disabled: !d.has_next, onclick: () => go(pageNo + 1) }, T("next"))));
    }
  }
  function itEventCard(e, refresh) {
    const hired = e.type === "hired";
    const title = h("span", { class: "req-head" }, h("span", null, `${e.done ? "✅" : "⏳"} ${e.full_name || "—"}`),
      badge(hired ? T("evHired") : T("evLeft"), hired ? "ok" : "off"));
    const metas = [
      join(e.position, e.branch || T("noBranch")),
      e.phone ? `📱 ${e.phone}` : null,
      `🗓 ${join(dt(e.created_at), e.created_by, e.details)}`,
      e.done ? `✅ ${T("itDoneBy")}: ${join(e.done_by, dt(e.done_at)) || "—"}` : `⏳ ${e.task}`,
    ];
    const btn = e.done
      ? act(T("itUndo"), "secondary", () => api("POST", `/it/events/${e.id}/undo`),
            { confirm: T("itUndoQ"), ok: T("saved"), after: refresh, refresh })
      : act(T("itMarkDone"), "", () => api("POST", `/it/events/${e.id}/done`),
            { ok: T("itMarked"), after: refresh, refresh });
    return card(title, metas, [btn]);
  }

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
    const tab = parts[0];
    const home = await api("GET", "/tech");
    const c = home.counts;
    const tabs = [["new", T("tNew"), c.new, T("hNew")], ["active", T("tActive"), c.active, T("hActive")],
                  ["done", T("tDone"), 0, T("hDone")]];
    if (home.is_admin) tabs.push(["cancelled", T("tCancelled"), 0, T("hCancelled")]);
    const box = shell("tech", "🔧", tabs, tab);
    if (!box) return;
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
      const photo = photoPicker(T("resultPhoto"));
      extras.push(h("div", { class: "inline-form" }, cost, photo.el,
        act(T("finish"), "", () => api("POST", `/tech/tasks/${t.id}/finish`, { cost: cost.value.trim() || null, photo: photo.get() }),
          { ...common, confirm: T("finishQ", t.id) })));
    }
    // 📎 Rahbar yuborgan rasm/video va natija rasmi — bot chatiga (fayl ilovaga berilmaydi)
    if (t.has_media || t.has_result) {
      actions.push(toBotBtn(T("mediaToBot"), `/tech/tasks/${t.id}/media`, T("mediaSent")));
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
    ];
    return card(`#${t.id}${t.urgent ? " · " + T("urgent") : ""}`, metas, actions,
      h("div", { class: "tags" }, h("span", { class: t.status === "assigned" ? "badge warn" : "badge" }, t.status_label)), ...extras);
  }

  // ai.js (va boshqa modullar) uchun umumiy yordamchilar
  P.ui = { T, qs, join, dt, view, fill, add, sec, badge, kpis, kv, card, act, notice, emptyEl, money, SKIP,
           page, subTabs, searchBar, branchSelect, withReason, initials };
})();
