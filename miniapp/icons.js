/* Gulnora Farm Mini App — ikonlar (SF Symbols uslubidagi chiziqli SVG).
 *
 * Emoji o'rniga butun ilovada bir xil, aniq ikonlar: matndagi emoji avtomatik
 * SVG ga almashtiriladi (MutationObserver), shuning uchun mavjud matnlar va
 * serverdan keladigan yorliqlar («✅ Tasdiqlandi», «🏢 Filial») ham ikon bilan
 * chiqadi. Telegram'ning tabiiy tugma/oynalariga (MainButton, showConfirm)
 * esa `GFIcons.strip()` — emojisiz toza matn.
 *
 * Hamma narsa createElementNS orqali quriladi (innerHTML yo'q). Foydalanuvchi
 * yozgan erkin matn (.note-text, [data-raw]) o'zgartirilmaydi.
 * 24×24 to'r, 1.8 chiziq, yumaloq uchlar. Ba'zi shakllar Lucide (ISC) dan
 * ilhomlangan.
 */
(() => {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";

  // ---- shakllar: "d" satri — path; {c:[cx,cy,r]} doira; {r:[x,y,w,h,rx]} to'rtburchak;
  //      {fc:[cx,cy,r]} to'ldirilgan doira; {f:"d"} to'ldirilgan path ----
  const C = (cx, cy, r) => ({ c: [cx, cy, r] });
  const R = (x, y, w, hh, rx) => ({ r: [x, y, w, hh, rx] });
  const RING = C(12, 12, 9.25);
  const STAR = "M12 3.2l2.7 5.6 6.1.8-4.5 4.2 1.1 6.1L12 17l-5.4 2.9 1.1-6.1-4.5-4.2 6.1-.8z";
  const ICONS = {
    check: ["M4.5 12.5l5 5L19.5 7"],
    checkCircle: [RING, "M8 12.4l2.7 2.7L16 9.6"],
    x: ["M6.5 6.5l11 11M17.5 6.5l-11 11"],
    xCircle: [RING, "M9.2 9.2l5.6 5.6M14.8 9.2l-5.6 5.6"],
    ban: [RING, "M5.6 5.6l12.8 12.8"],
    building: ["M4 20.5V5.5A1.5 1.5 0 0 1 5.5 4h8A1.5 1.5 0 0 1 15 5.5v15", "M15 9.5h3.5A1.5 1.5 0 0 1 20 11v9.5",
               "M2.5 20.5h19", "M8 8.5h3M8 12.5h3M8 16.5h3"],
    home: ["M3.5 10.5L12 3.5l8.5 7", "M5.5 9v11.5h13V9", "M10 20.5v-6h4v6"],
    refresh: ["M19.5 9A8 8 0 0 0 5.2 7.2L4 8.5", "M4 4.5v4h4", "M4.5 15a8 8 0 0 0 14.3 1.8l1.2-1.3", "M20 19.5v-4h-4"],
    banknote: [R(2.5, 6, 19, 12, 2.5), C(12, 12, 2.6), "M6 12h.01M18 12h.01"],
    wallet: [R(3, 6.5, 18, 13.5, 3), "M3 10.5h18", "M16.5 15h.01", "M6.5 6.5l8.6-2.8a1.5 1.5 0 0 1 1.9 1l.5 1.8"],
    card: [R(2.5, 5, 19, 14, 2.5), "M2.5 10h19", "M6 15h4"],
    wrench: ["M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"],
    gear: [C(12, 12, 3), "M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1"],
    alert: ["M10.3 4.2L2.6 17.5A2 2 0 0 0 4.3 20.5h15.4a2 2 0 0 0 1.7-3L13.7 4.2a2 2 0 0 0-3.4 0z", "M12 9.5v4", "M12 17h.01"],
    info: [RING, "M12 11v5.5", "M12 7.8h.01"],
    help: [RING, "M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.7.3-1 .9-1 1.7v.5", "M12 17h.01"],
    clock: [RING, "M12 7v5l3.2 2"],
    timer: [C(12, 13.5, 7.5), "M12 13.5V10", "M9.5 2.5h5", "M18.5 7l1.5-1.5"],
    hourglass: ["M6.5 3.5h11M6.5 20.5h11", "M7.5 3.5v2.3a4.5 4.5 0 0 0 1.6 3.4L12 12l2.9-2.8a4.5 4.5 0 0 0 1.6-3.4V3.5",
                "M7.5 20.5v-2.3a4.5 4.5 0 0 1 1.6-3.4L12 12l2.9 2.8a4.5 4.5 0 0 1 1.6 3.4v2.3"],
    alarm: [C(12, 13, 7.5), "M12 9.5V13l2.3 1.6", "M4.5 4.5l2.5-2M19.5 4.5l-2.5-2"],
    bell: ["M6 16.5V11a6 6 0 0 1 12 0v5.5l1.5 2h-15z", "M10 20.5a2 2 0 0 0 4 0"],
    users: [C(9, 8, 3.5), "M2.5 20a6.5 6.5 0 0 1 13 0", "M16 4.6a3.5 3.5 0 0 1 0 6.8", "M18 14.2a6.5 6.5 0 0 1 3.5 5.8"],
    user: [C(12, 8, 4), "M4.5 20.5a7.5 7.5 0 0 1 15 0"],
    userCheck: [C(10, 8, 4), "M3 20.5a7 7 0 0 1 11-5.7", "M15.5 18l2 2 4-4"],
    crown: ["M3.5 8l4.2 4L12 5l4.3 7 4.2-4-1.7 10.5H5.2z", "M5.5 21h13"],
    mail: [R(3, 5.5, 18, 13, 2.5), "M3.5 7l8.5 6 8.5-6"],
    send: ["M21 3L10.5 13.5", "M21 3l-6.5 18-4-7.5-7.5-4z"],
    inbox: ["M3 13.5l2.6-7.4A2 2 0 0 1 7.5 4.8h9a2 2 0 0 1 1.9 1.3l2.6 7.4",
            "M3 13.5V18a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-4.5h-5l-1.5 2.5h-5L8 13.5z"],
    star: [{ f: STAR }, STAR],
    starO: [STAR],
    trophy: ["M7.5 4h9v5.5a4.5 4.5 0 0 1-9 0z", "M7.5 6H4.5v1.5a3 3 0 0 0 3.1 3", "M16.5 6h3v1.5a3 3 0 0 1-3.1 3",
             "M12 14v3.5", "M8.5 20.5h7M10 17.5h4"],
    calendar: [R(3.5, 5, 17, 15.5, 2.5), "M3.5 10h17", "M8 3v4M16 3v4", "M8 14h.01M12 14h.01M16 14h.01M8 17.5h.01M12 17.5h.01"],
    megaphone: ["M3.5 10v4a1 1 0 0 0 1 1H7l9 4.5V4.5L7 9H4.5a1 1 0 0 0-1 1z", "M7 15l1.2 4.5", "M19 9.5a3.5 3.5 0 0 1 0 5"],
    arrowRight: ["M4.5 12h15", "M13.5 6l6 6-6 6"],
    arrowLeft: ["M19.5 12h-15", "M10.5 6l-6 6 6 6"],
    swap: ["M4 8h15", "M15.5 4.5L19 8l-3.5 3.5", "M20 16H5", "M8.5 12.5L5 16l3.5 3.5"],
    download: ["M12 4v11", "M7 10.5l5 5 5-5", "M4.5 19.5h15"],
    play: [{ f: "M8 5.5v13l10-6.5z" }, "M8 5.5v13l10-6.5z"],
    pause: ["M9 5.5v13M15 5.5v13"],
    pencil: ["M4 20l1-4.2L15.6 5.2a2 2 0 0 1 2.8 0l.4.4a2 2 0 0 1 0 2.8L8.2 19z", "M13.5 7.3l3.2 3.2"],
    filePen: ["M13 20.5H7A2.5 2.5 0 0 1 4.5 18V6A2.5 2.5 0 0 1 7 3.5h7l5.5 5.5v3", "M14 3.5V9h5.5", "M8.5 13h5",
              "M15.5 20.5l.6-2.6 3.8-3.8a1.3 1.3 0 0 1 1.9 1.9l-3.8 3.8z"],
    fileText: ["M14 3.5H7A2.5 2.5 0 0 0 4.5 6v12A2.5 2.5 0 0 0 7 20.5h10a2.5 2.5 0 0 0 2.5-2.5V9z", "M14 3.5V9h5.5",
               "M8.5 13h7M8.5 16.5h5"],
    clipboard: [R(5, 4.5, 14, 16.5, 2.5), R(9, 3, 6, 3.5, 1.2), "M8.5 11.5h7M8.5 15h5"],
    receipt: ["M5.5 3.5h13v17l-2.2-1.4-2.1 1.4-2.2-1.4-2.2 1.4-2.1-1.4-2.2 1.4z", "M9 8h6M9 11.5h6M9 15h3.5"],
    chat: ["M20.5 11.5a8 7.5 0 0 1-11.6 6.7L4 19.5l1.4-3.9A7.3 7.3 0 0 1 3.5 11.5a8.5 7.5 0 0 1 17 0z"],
    sparkles: ["M12 3.5l1.8 4.7 4.7 1.8-4.7 1.8L12 16.5l-1.8-4.7L5.5 10l4.7-1.8z", "M18.5 15.5l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8z"],
    cake: ["M3.5 20.5h17", "M5 20.5v-6.5A1.5 1.5 0 0 1 6.5 12.5h11a1.5 1.5 0 0 1 1.5 1.5v6.5",
           "M5 16.3c1.2.9 2.3.9 3.5 0s2.3-.9 3.5 0 2.3.9 3.5 0 2.3-.9 3.5 0", "M8.5 12.5v-3M12 12.5v-3M15.5 12.5v-3",
           "M8.5 7.4c.5 0 .9-.4.9-.9 0-.6-.9-1.6-.9-1.6s-.9 1-.9 1.6c0 .5.4.9.9.9z",
           "M12 7.4c.5 0 .9-.4.9-.9 0-.6-.9-1.6-.9-1.6s-.9 1-.9 1.6c0 .5.4.9.9.9z",
           "M15.5 7.4c.5 0 .9-.4.9-.9 0-.6-.9-1.6-.9-1.6s-.9 1-.9 1.6c0 .5.4.9.9.9z"],
    gift: [R(3.5, 8, 17, 4.5, 1.2), "M5 12.5v7a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-7", "M12 8v12.5",
           "M12 8C10.4 5.2 7 4.6 7 6.6 7 7.6 8.6 8 12 8zM12 8c1.6-2.8 5-3.4 5-1.4 0 1-1.6 1.4-5 1.4z"],
    flask: ["M9.5 3.5h5", "M10 3.5v5.2L4.8 18a1.8 1.8 0 0 0 1.6 2.5h11.2a1.8 1.8 0 0 0 1.6-2.5L14 8.7V3.5", "M7.5 14.5h9"],
    graduation: ["M2.5 9L12 4.5 21.5 9 12 13.5z", "M6.5 11v4.5c0 1.5 2.5 3 5.5 3s5.5-1.5 5.5-3V11", "M21.5 9v5"],
    briefcase: [R(3, 7, 18, 13, 2.5), "M8.5 7V5.5A1.5 1.5 0 0 1 10 4h4a1.5 1.5 0 0 1 1.5 1.5V7", "M3 12.5h18"],
    phone: [R(6.5, 2.5, 11, 19, 2.5), "M11 18.5h2"],
    phoneCall: ["M5 4h3.5l1.8 4.5-2.3 1.4a11 11 0 0 0 6.1 6.1l1.4-2.3L20 15.5V19a1.5 1.5 0 0 1-1.6 1.5A16 16 0 0 1 3.5 5.6 1.5 1.5 0 0 1 5 4z"],
    idCard: [R(2.5, 5, 19, 14, 2.5), C(8.5, 11, 2), "M5.5 16a3.2 3.2 0 0 1 6 0", "M14 10h4.5M14 13.5h3"],
    camera: ["M4.5 7.5h3l1.6-2.3a1.5 1.5 0 0 1 1.2-.7h3.4a1.5 1.5 0 0 1 1.2.7l1.6 2.3h3a2 2 0 0 1 2 2v8.5a2 2 0 0 1-2 2h-15a2 2 0 0 1-2-2V9.5a2 2 0 0 1 2-2z",
             C(12, 13.2, 3.5)],
    bed: ["M3 5.5v14", "M3 15.5h18v4", "M21 15.5V12a2.5 2.5 0 0 0-2.5-2.5H11v6", C(7, 11.5, 2)],
    moon: ["M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z"],
    sun: [C(12, 12, 4), "M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4"],
    chart: ["M4 20.5h16", R(5.5, 11, 3, 7, 1), R(10.5, 6.5, 3, 11.5, 1), R(15.5, 13.5, 3, 4.5, 1)],
    trend: ["M3.5 17.5l5.5-5.5 4 4 7.5-7.5", "M15 8.5h5.5V14"],
    calculator: [R(5, 2.5, 14, 19, 2.5), R(8, 5.5, 8, 4, 1), "M8.5 13.5h.01M12 13.5h.01M15.5 13.5h.01M8.5 17h.01M12 17h.01M15.5 17h.01"],
    paperclip: ["M20 11.5l-8.2 8.2a5 5 0 0 1-7.1-7.1l8.6-8.6a3.4 3.4 0 0 1 4.8 4.8L9.5 17.4a1.7 1.7 0 0 1-2.4-2.4l7.8-7.8"],
    plus: ["M12 5v14M5 12h14"],
    minus: ["M5 12h14"],
    monitor: [R(2.5, 4, 19, 12.5, 2), "M8.5 20.5h7M12 16.5v4"],
    lock: [R(4.5, 10.5, 15, 10, 2.5), "M8 10.5V7.5a4 4 0 0 1 8 0v3", "M12 14.5v2"],
    key: [C(8, 15, 4.5), "M11.2 11.8L20 3", "M16.5 6.5l2.5 2.5", "M14.5 8.5l2 2"],
    pill: ["M10.6 20.1a5 5 0 0 1-7.1-7.1l6.4-6.4a5 5 0 0 1 7.1 7.1z", "M6.7 9.8l7.1 7.1"],
    pin: ["M12 21s6.5-5.6 6.5-11a6.5 6.5 0 0 0-13 0c0 5.4 6.5 11 6.5 11z", C(12, 10, 2.3)],
    scale: ["M12 3.5v17M7.5 20.5h9", "M5 7.5h14", "M5 7.5l-2.5 6a2.5 2.5 0 0 0 5 0z", "M19 7.5l-2.5 6a2.5 2.5 0 0 0 5 0z"],
    box: ["M3.5 7.5L12 3.5l8.5 4v9L12 20.5l-8.5-4z", "M3.5 7.5L12 11.5l8.5-4", "M12 11.5v9"],
    folder: ["M3.5 7A2 2 0 0 1 5.5 5h4l2 2.5h7a2 2 0 0 1 2 2V17a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"],
    archive: [R(3, 4, 18, 5, 1.5), "M4.5 9v9.5a2 2 0 0 0 2 2h11a2 2 0 0 0 2-2V9", "M10 13h4"],
    grid: [R(4, 4, 6.5, 6.5, 1.5), R(13.5, 4, 6.5, 6.5, 1.5), R(4, 13.5, 6.5, 6.5, 1.5), R(13.5, 13.5, 6.5, 6.5, 1.5)],
    compass: [RING, "M15.5 8.5l-2 5-5 2 2-5z"],
    tag: ["M3.5 4.5v6.3a2 2 0 0 0 .6 1.4l8.2 8.2a2 2 0 0 0 2.8 0l5.4-5.4a2 2 0 0 0 0-2.8l-8.2-8.2a2 2 0 0 0-1.4-.6H4.5a1 1 0 0 0-1 1z", "M8 8h.01"],
    bulb: ["M9 18h6M10 21h4", "M12 3a6 6 0 0 0-3.6 10.8c.7.6 1.1 1.3 1.1 2.2h5c0-.9.4-1.6 1.1-2.2A6 6 0 0 0 12 3z"],
    cup: ["M4.5 9h12v5.5a4.5 4.5 0 0 1-4.5 4.5H9a4.5 4.5 0 0 1-4.5-4.5z", "M16.5 10.5h1.5a2.5 2.5 0 0 1 0 5h-1.6",
          "M8 3.5v2M12 3.5v2", "M3.5 21h14"],
    search: [C(10.5, 10.5, 6.5), "M15.5 15.5l5 5"],
    shirt: ["M8.5 3.5L4 5.5 2.5 10l3 1.2v9.3h13v-9.3l3-1.2L20 5.5l-4.5-2a3.5 3.5 0 0 1-7 0z"],
    globe: [RING, "M2.75 12h18.5", "M12 2.75c2.5 2.6 3.8 5.7 3.8 9.25s-1.3 6.65-3.8 9.25c-2.5-2.6-3.8-5.7-3.8-9.25S9.5 5.35 12 2.75z"],
    trash: ["M4 6.5h16", "M9.5 6.5v-2h5v2", "M6 6.5l1 13a1.5 1.5 0 0 0 1.5 1.5h7a1.5 1.5 0 0 0 1.5-1.5l1-13"],
    flag: ["M5 21V4", "M5 4.5h12l-2.5 4 2.5 4H5"],
    target: [RING, C(12, 12, 5), { fc: [12, 12, 1.6] }],
    eye: ["M2.5 12s3.5-6.5 9.5-6.5 9.5 6.5 9.5 6.5-3.5 6.5-9.5 6.5S2.5 12 2.5 12z", C(12, 12, 3)],
    chevronRight: ["M9.5 5.5L16 12l-6.5 6.5"],
    chevronLeft: ["M14.5 5.5L8 12l6.5 6.5"],
    chevronDown: ["M5.5 9.5L12 16l6.5-6.5"],
    bolt: ["M13 2.5L4.5 13.5H11l-1 8 8.5-11H12z"],
    ai: ["M12 3l1.6 4.9L18.5 9.5l-4.9 1.6L12 16l-1.6-4.9L5.5 9.5l4.9-1.6z", "M18.5 15.5l.7 1.8 1.8.7-1.8.7-.7 1.8-.7-1.8-1.8-.7 1.8-.7z", "M5.5 15.5l.6 1.4 1.4.6-1.4.6-.6 1.4-.6-1.4-1.4-.6 1.4-.6z"],
    magnet: ["M6 3.5v8a6 6 0 0 0 12 0v-8", "M6 3.5h3.5v8a2.5 2.5 0 0 0 5 0v-8H18", "M6 7.5h3.5M14.5 7.5H18"],
    flame: ["M12 21.5c3.6 0 6-2.5 6-6 0-4.5-4-6.5-4.5-11-2.5 2-3.5 4.5-3 7-1.3-.6-2-1.8-2.2-3C6.8 10.2 6 12.4 6 15.5c0 3.5 2.4 6 6 6z"],
    mic: ["M12 3.5a3 3 0 0 1 3 3v5a3 3 0 0 1-6 0v-5a3 3 0 0 1 3-3z", "M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3"],
    shield: ["M12 3l7.5 3v5.5c0 4.5-3.2 8.3-7.5 9.5-4.3-1.2-7.5-5-7.5-9.5V6z", "M9 12l2 2 4-4"],
    drop: ["M12 3s6 6.4 6 11a6 6 0 0 1-12 0c0-4.6 6-11 6-11z"],
    snow: ["M12 2.5v19M3.8 7.2l16.4 9.6M3.8 16.8l16.4-9.6", "M9.5 4.5L12 7l2.5-2.5M9.5 19.5L12 17l2.5 2.5"],
    truck: [R(2.5, 6, 11, 10, 1.5), "M13.5 9.5h4l3 3.5V16h-7", C(7, 17.5, 1.8), C(17, 17.5, 1.8)],
    image: [R(3, 4.5, 18, 15, 2.5), C(8.5, 9.5, 1.8), "M21 15.5l-5-5-9 9"],
    upload: ["M12 20V9", "M7 13.5l5-5 5 5", "M4.5 4.5h15"],
    dot: [{ fc: [12, 12, 5.5] }],
  };
  // Rangli nuqtalar (holat belgilari) — bitta shakl, turli rang
  for (const c of ["Green", "Red", "Yellow", "Orange", "Blue", "Gray", "Purple"]) ICONS["dot" + c] = ICONS.dot;

  // ---- iOS tizim ranglari: plitka/sarlavha ikonining fon rangi ----
  const TINT = {
    green: "#34c759", blue: "#007aff", indigo: "#5856d6", orange: "#ff9500", red: "#ff3b30",
    teal: "#30b0c7", purple: "#af52de", pink: "#ff2d55", yellow: "#ffb800", gray: "#8e8e93",
    brown: "#a2845e", mint: "#00c7be", cyan: "#32ade6",
  };
  const TINT_OF = {
    building: "blue", home: "blue", refresh: "teal", banknote: "green", wallet: "green", card: "green",
    wrench: "gray", gear: "gray", alert: "orange", info: "blue", help: "blue", clock: "indigo", timer: "orange",
    hourglass: "orange", alarm: "red", bell: "red", users: "indigo", user: "blue", userCheck: "indigo",
    crown: "yellow", mail: "blue", send: "cyan", inbox: "blue", star: "yellow", starO: "yellow", trophy: "yellow",
    calendar: "red", megaphone: "orange", pencil: "orange", filePen: "orange", fileText: "blue",
    clipboard: "teal", receipt: "mint", chat: "green", sparkles: "purple", flask: "purple",
    graduation: "indigo", briefcase: "brown", phone: "green", phoneCall: "green", idCard: "teal",
    camera: "gray", bed: "indigo", moon: "indigo", sun: "orange", chart: "pink", trend: "green",
    calculator: "orange", paperclip: "gray", monitor: "blue", lock: "gray", key: "yellow", pill: "red",
    pin: "red", scale: "brown", box: "brown", folder: "cyan", archive: "brown", grid: "purple",
    compass: "red", tag: "orange", bulb: "yellow", cup: "brown", search: "gray", shirt: "blue",
    globe: "blue", trash: "red", flag: "green", target: "red", eye: "blue", check: "green",
    checkCircle: "green", x: "red", xCircle: "red", ban: "red", swap: "cyan",
    arrowRight: "blue", arrowLeft: "blue", download: "blue", play: "green", pause: "gray",
    bolt: "yellow", drop: "blue", snow: "cyan", truck: "brown", image: "purple", upload: "blue",
    ai: "purple", magnet: "red", flame: "orange", mic: "red", shield: "indigo", cake: "pink", gift: "pink",
  };
  // Matn ichida ma'noli rang (tugma ichida emas): ✅ yashil, ❌ qizil, ⚠️ to'q sariq, ⭐ sariq
  const SEMANTIC = {
    check: "ok", checkCircle: "ok", x: "off", xCircle: "off", ban: "off", alert: "warn",
    star: "star", starO: "star", dotGreen: "ok", dotRed: "off", dotYellow: "star", dotOrange: "warn",
    dotBlue: "info", dotGray: "muted", dotPurple: "purple",
  };

  // ---- emoji → ikon ----
  const MAP = {
    "✅": "checkCircle", "✓": "check", "✔": "check", "☑": "checkCircle", "❌": "xCircle", "✕": "x", "✖": "x",
    "❎": "xCircle", "🚫": "ban", "⛔": "ban",
    "🏢": "building", "🏬": "building", "🏪": "building", "🏥": "building", "🌆": "building", "🏛": "building",
    "🏠": "home", "🏡": "home",
    "🔄": "refresh", "🔁": "refresh", "♻": "refresh", "🔃": "refresh",
    "💰": "banknote", "💵": "banknote", "💴": "banknote", "💶": "banknote", "💲": "banknote", "🤑": "banknote",
    "💸": "wallet", "👛": "wallet", "💳": "card",
    "🔧": "wrench", "🛠": "wrench", "🧰": "wrench", "🔨": "wrench", "⚙": "gear",
    "⚠": "alert", "🚨": "alert", "❗": "alert", "❕": "alert", "‼": "alert",
    "ℹ": "info", "❓": "help", "❔": "help",
    "⏳": "hourglass", "⌛": "hourglass", "⏰": "alarm", "⏱": "timer", "⏲": "timer",
    "👥": "users", "👪": "users", "👤": "user", "🧑": "user", "👨": "user", "👩": "user", "🙋": "user",
    "👷": "user", "🧑‍💼": "userCheck", "👨‍💼": "userCheck", "👩‍💼": "userCheck", "👔": "briefcase",
    "👑": "crown", "🧑‍🎓": "graduation", "👨‍🎓": "graduation", "👩‍🎓": "graduation",
    "📨": "mail", "📩": "mail", "✉": "mail", "📧": "mail", "💌": "mail", "📤": "send", "🚀": "send",
    "📥": "inbox", "📭": "inbox", "📬": "inbox", "📪": "inbox",
    "⭐": "star", "★": "star", "🌟": "star", "☆": "starO",
    "🏆": "trophy", "🥇": "trophy", "🥈": "trophy", "🥉": "trophy", "🏅": "trophy", "🎖": "trophy",
    "📅": "calendar", "🗓": "calendar", "📆": "calendar", "📢": "megaphone", "📣": "megaphone",
    "→": "arrowRight", "➡": "arrowRight", "⟶": "arrowRight", "←": "arrowLeft", "⬅": "arrowLeft", "🔙": "arrowLeft",
    "⇄": "swap", "🔀": "swap", "↔": "swap", "⬇": "download", "⤵": "download", "▶": "play", "⏸": "pause",
    "✏": "pencil", "✍": "pencil", "🖊": "pencil", "🖋": "pencil", "📝": "filePen",
    "🧪": "flask", "🎓": "graduation", "💼": "briefcase", "📱": "phone", "📲": "phone", "📞": "phoneCall",
    "☎": "phoneCall", "📄": "fileText", "📑": "fileText", "📃": "fileText", "📜": "fileText",
    "📋": "clipboard", "🗒": "clipboard", "🧾": "receipt", "💬": "chat", "🗨": "chat", "💭": "chat",
    "🆕": "sparkles", "✨": "sparkles", "🎉": "sparkles", "🎊": "sparkles",
    "🪪": "idCard", "📷": "camera", "📸": "camera", "🎥": "camera", "📹": "camera",
    "🟢": "dotGreen", "🔴": "dotRed", "🟡": "dotYellow", "🟠": "dotOrange", "🔵": "dotBlue", "⚪": "dotGray",
    "⚫": "dotGray", "🟣": "dotPurple",
    "🛌": "bed", "🛏": "bed", "🌙": "moon", "🌛": "moon", "🌜": "moon", "☀": "sun", "🌞": "sun", "🌤": "sun",
    "📊": "chart", "📈": "trend", "📉": "trend", "🧮": "calculator", "📎": "paperclip", "🖇": "paperclip",
    "➕": "plus", "➖": "minus", "🖥": "monitor", "💻": "monitor", "⌨": "monitor",
    "🔐": "lock", "🔒": "lock", "🔓": "lock", "🔑": "key", "🗝": "key", "💊": "pill", "💉": "pill", "🩺": "pill",
    "📍": "pin", "📌": "pin", "🗺": "pin", "⚖": "scale", "📦": "box", "🗂": "folder", "📂": "folder",
    "📁": "folder", "🗄": "archive", "🤝": "checkCircle", "🧩": "grid", "🧭": "compass", "🏷": "tag",
    "💡": "bulb", "☕": "cup", "🔍": "search", "🔎": "search", "👕": "shirt", "👚": "shirt",
    "🌐": "globe", "🌍": "globe", "🌎": "globe", "🌏": "globe", "🔔": "bell", "🔕": "bell", "🗑": "trash",
    "🏁": "flag", "🚩": "flag", "🎯": "target", "👁": "eye", "👀": "eye",
    "⚡": "bolt", "🔌": "bolt", "🚰": "drop", "💧": "drop", "🚿": "drop", "❄": "snow", "🚚": "truck",
    "🖼": "image", "⬆": "upload", "↩": "arrowLeft", "◀": "chevronLeft", "⏪": "chevronLeft",
    "⏩": "chevronRight", "⏭": "chevronRight", "🔹": "dotBlue", "🔘": "dotGray", "📘": "fileText",
    "📗": "fileText", "📇": "idCard", "🧹": "sparkles", "🪑": "box",
    "🎂": "cake", "🍰": "cake", "🧁": "cake", "🎁": "gift", "🥳": "sparkles",
    "🤖": "ai", "🧠": "ai", "🧲": "magnet", "🔥": "flame", "🎙": "mic", "🎤": "mic", "🛡": "shield", "🤔": "help",
  };
  const EMOJI_RE = /(?:\p{Extended_Pictographic}|[←-⇿★☆✓✕⟶])(?:️|⃣|[\u{1F3FB}-\u{1F3FF}])*(?:‍\p{Extended_Pictographic}(?:️|[\u{1F3FB}-\u{1F3FF}])*)*/gu;
  const HAS_EMOJI = /(?:\p{Extended_Pictographic}|[←-⇿★☆✓✕⟶])/u;
  const KEEP_TEXT = new Set(["©", "®", "™"]);

  function norm(s) { return s.replace(/[️⃣]|[\u{1F3FB}-\u{1F3FF}]/gu, ""); }
  /** Emoji → ikon nomi; topilmasa null. Soat yuzlari (🕐…🕧) — clock. */
  function nameOf(emoji) {
    const n = norm(emoji);
    if (MAP[n]) return MAP[n];
    const first = Array.from(n)[0] || "";
    if (MAP[first]) return MAP[first];
    const cp = first.codePointAt(0) || 0;
    if (cp >= 0x1F550 && cp <= 0x1F567) return "clock";
    return null;
  }
  /** Haqiqiy emoji (rangli belgi) — noma'lum bo'lsa olib tashlanadi; oddiy belgilar (↑, ©) qoladi. */
  function isRealEmoji(s) {
    if (/️/.test(s)) return true;
    const cp = s.codePointAt(0) || 0;
    return cp >= 0x1F000;
  }

  /** <svg class="i i-NAME"> — currentColor bilan chiziladi. */
  function icon(name, cls) {
    const shapes = ICONS[name] || ICONS.dot;
    const svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("focusable", "false");
    svg.setAttribute("class", "i i-" + name + (cls ? " " + cls : ""));
    for (const s of shapes) {
      let el = null;
      if (typeof s === "string") {
        el = document.createElementNS(NS, "path"); el.setAttribute("d", s);
      } else if (s.c || s.fc) {
        const [cx, cy, r] = s.c || s.fc;
        el = document.createElementNS(NS, "circle");
        el.setAttribute("cx", cx); el.setAttribute("cy", cy); el.setAttribute("r", r);
        if (s.fc) el.setAttribute("class", "fill");
      } else if (s.r) {
        const [x, y, w, hh, rx] = s.r;
        el = document.createElementNS(NS, "rect");
        el.setAttribute("x", x); el.setAttribute("y", y); el.setAttribute("width", w);
        el.setAttribute("height", hh); el.setAttribute("rx", rx);
      } else if (s.f) {
        el = document.createElementNS(NS, "path"); el.setAttribute("d", s.f); el.setAttribute("class", "fill");
      }
      if (el) svg.appendChild(el);
    }
    const sem = SEMANTIC[name];
    if (sem) svg.classList.add("s-" + sem);
    return svg;
  }
  const nameFrom = (nameOrEmoji) => {
    const s = String(nameOrEmoji || "");
    return ICONS[s] ? s : nameOf(s);
  };
  const tintOf = (nameOrEmoji) => TINT[TINT_OF[nameFrom(nameOrEmoji)] || ""] || null;
  /** Ikon slotiga: emoji yoki nom → svg (topilmasa neytral nuqta). */
  const slot = (nameOrEmoji) => icon(nameFrom(nameOrEmoji) || "dot");
  /** Telegram tabiiy matnlari uchun: emojilarni olib tashlab, bo'shliqlarni tozalaydi. */
  function strip(text) {
    return String(text || "").replace(EMOJI_RE, (m) => (KEEP_TEXT.has(m) ? m : ""))
      .replace(/[ \t]{2,}/g, " ").replace(/^\s+|\s+$/g, "");
  }

  // ---- DOM dagi emojini avtomatik almashtirish ----
  const SKIP_TAGS = new Set(["SCRIPT", "STYLE", "TEXTAREA", "INPUT", "TITLE", "svg", "SVG", "CODE", "PRE"]);
  // Ikon kvadrati (iOS Sozlamalar uslubi): emoji faqat o'zi turgan bo'lsa — rangli fon
  const TINTED_SLOTS = ["ic", "phead-ic", "sec-ic", "ico", "rc-ic", "big"];
  function skipNode(parent) {
    if (!parent || SKIP_TAGS.has(parent.nodeName)) return true;
    if (parent.closest && parent.closest(".note-text, [data-raw], [contenteditable]")) return true;
    return false;
  }
  function convertText(node) {
    const parent = node.parentNode;
    const s = node.data;
    if (parent.nodeName === "OPTION" || parent.nodeName === "OPTGROUP") {
      const clean = strip(s);
      if (clean !== s) node.data = clean;
      return;
    }
    const frag = document.createDocumentFragment();
    let last = 0;
    let changed = false;
    let firstName = null;
    let iconCount = 0;
    for (const m of s.matchAll(EMOJI_RE)) {
      const raw = m[0];
      if (KEEP_TEXT.has(raw)) continue;
      const name = nameOf(raw);
      if (!name && !isRealEmoji(raw)) continue;          // ↑ va h.k. oddiy belgilar qoladi
      const before = s.slice(last, m.index);
      if (before) frag.append(document.createTextNode(before));
      last = m.index + raw.length;
      if (name) {
        frag.append(icon(name));
        iconCount += 1;
        if (!firstName) firstName = name;
      } else if (s[last] === " ") {
        last += 1;                                          // noma'lum emoji — bo'shlig'i bilan olib tashlanadi
      }
      changed = true;
    }
    if (!changed) return;
    const rest = s.slice(last);
    if (rest) frag.append(document.createTextNode(rest));
    const onlyIcon = iconCount === 1 && !s.replace(EMOJI_RE, "").trim();
    if (onlyIcon && parent.classList && TINTED_SLOTS.some((c) => parent.classList.contains(c))) {
      const tint = TINT[TINT_OF[firstName] || ""];
      if (tint) { parent.style.setProperty("--tint", tint); parent.classList.add("tinted"); }
    }
    parent.replaceChild(frag, node);
  }
  function scan(rootNode) {
    if (!rootNode) return;
    if (rootNode.nodeType === 3) {
      if (rootNode.parentNode && HAS_EMOJI.test(rootNode.data) && !skipNode(rootNode.parentNode)) convertText(rootNode);
      return;
    }
    if (rootNode.nodeType !== 1 || SKIP_TAGS.has(rootNode.nodeName)) return;
    const walker = document.createTreeWalker(rootNode, NodeFilter.SHOW_TEXT, {
      acceptNode: (n) => (HAS_EMOJI.test(n.data) && !skipNode(n.parentNode)
        ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT),
    });
    const found = [];
    while (walker.nextNode()) found.push(walker.currentNode);
    found.forEach((n) => { if (n.parentNode) convertText(n); });
  }
  let observer = null;
  function watch(target) {
    if (observer || !target || !window.MutationObserver) return;
    scan(target);
    observer = new MutationObserver((records) => {
      for (const r of records) {
        if (r.type === "characterData") scan(r.target);
        else r.addedNodes.forEach(scan);
      }
    });
    observer.observe(target, { childList: true, subtree: true, characterData: true });
  }

  window.GFIcons = { icon, slot, strip, nameOf, tintOf, scan, watch, names: () => Object.keys(ICONS) };
  watch(document.body);
})();
