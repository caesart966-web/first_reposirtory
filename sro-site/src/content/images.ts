// Тематические изображения страницы (ЧАСТЬ 4 ТЗ). Держим их в одном месте:
// alt, размеры и пути нужны и в разметке, и в учёте лицензий
// (public/img/CREDITS.md), и расходиться они не должны.
//
// Источник и лицензия каждого кадра записаны в CREDITS.md. Три кадра видов
// СРО с 25.09.2026 — снимки, присланные заказчиком, источник неизвестен;
// это там же, отдельными строками. С 26.09.2026 все фотографии сайта —
// в тёплом монохроме (scripts/monotone.py).
//
// Слот legal (весы) снят 04.09.2026 вместе с блоком «Смежные юридические
// задачи»: заказчик убрал блок, а кадр жил только в нём. Файлы лежат
// в assets-src/legal-spare.*, лицензия записана в CREDITS.md — вернуть
// можно одной строкой.
//
export type PageImage = {
  src: string
  // Необязателен: у векторной графики второго формата нет и не нужно.
  srcAvif?: string
  alt: string
  width: number
  height: number
  // Квадратная миниатюра 160×160 — у трёх кадров видов СРО: она стоит в списке
  // видов на первом экране главной. Готовит scripts/prepare-slide-photos.py.
  thumb?: string
  thumbAvif?: string
  // Какую часть кадра показывать, когда рамка его обрезает (object-position).
  // Кран и план вертикальные, а шапка страницы вида на компьютере широкая —
  // из них видна горизонтальная полоса; у панорамы изыскателей, наоборот,
  // на телефоне видна узкая вертикальная часть. Какую именно — задаёт это
  // поле. На первом экране главной рамка своя, и положение кадра задано
  // там же, в Hero.tsx.
  position?: string
}

export const IMAGES = {
  // Три вида СРО — шапки страниц своих видов. Кран (construction) с 26.09.2026
  // стоит ещё и на первом экране главной; до этого там был слайдер из всех трёх.
  //
  // С 24.09.2026 кадры в натуральном цвете, без фирменного синего дуотона:
  // сайт перешёл на тёплую палитру, и синий кадр в ней выглядел чужим.
  // С 25.09.2026 — серия в тёплом вечернем свете, выбранная из десяти кадров
  // заказчика (scripts/prepare-slide-photos.py). Имена файлов прежние.
  // 28.09.2026 проектировщики и изыскатели заменены: план с рулеткой
  // и геодезист с тахеометром (присланы заказчиком, см. CREDITS.md).
  construction: {
    src: './img/hero-day.webp',
    srcAvif: './img/hero-day.avif',
    alt: 'Силуэт башенного крана над вечерним городом с огнями',
    width: 1800,
    height: 2400,
    position: '50% 20%',
    thumb: './img/sro-thumb-construction.webp',
    thumbAvif: './img/sro-thumb-construction.avif',
  },
  design: {
    src: './img/slide-design.webp',
    srcAvif: './img/slide-design.avif',
    alt: 'Лист с планом этажа на столе, рядом рулетка и трафареты мебели',
    width: 1200,
    height: 1600,
    position: '50% 45%',
    thumb: './img/sro-thumb-design.webp',
    thumbAvif: './img/sro-thumb-design.avif',
  },
  // Папки: фон раздела «Документы» на главной и шапка страницы услуги
  // «Подготовка документов» — там у услуги есть предмет, который можно снять.
  documents: {
    src: './img/documents-photo.webp',
    srcAvif: './img/documents-photo.avif',
    alt: 'Стопка папок-регистраторов с документами',
    width: 1668,
    height: 2504,
    position: '30% 45%',
  },
  // Шапки страниц услуг (с 29.09.2026) — кадры заказчика из assets-src,
  // по одному под смысл страницы; готовит scripts/prepare-service-photos.py,
  // учёт — CREDITS.md, «Шапки услуг 29.09.2026». Предмет стоит справа:
  // слева на компьютере плёнка почти сплошная, там текст.
  svcVstuplenie: {
    src: './img/svc-vstuplenie.webp',
    srcAvif: './img/svc-vstuplenie.avif',
    alt: 'План этажа, строительная каска и ключи на бетоне',
    width: 1600,
    height: 1068,
    position: '75% 15%',
  },
  svcPodbor: {
    src: './img/svc-podbor.webp',
    srcAvif: './img/svc-podbor.avif',
    alt: 'Корешки кодексов и чертёж на столе у окна со стройкой',
    width: 1600,
    height: 850,
    position: '62% 50%',
  },
  svcNrs: {
    src: './img/svc-nrs.webp',
    srcAvif: './img/svc-nrs.avif',
    alt: 'Рабочее совещание за стеклянной перегородкой',
    width: 1600,
    height: 1067,
    position: '75% 50%',
  },
  svcNok: {
    src: './img/svc-nok.webp',
    srcAvif: './img/svc-nok.avif',
    alt: 'Архитектурный разрез здания на чертеже',
    width: 1600,
    height: 1200,
    position: '60% 40%',
  },
  svcUroven: {
    src: './img/svc-uroven.webp',
    srcAvif: './img/svc-uroven.avif',
    alt: 'Каркас строящегося корпуса и башенные краны',
    width: 1600,
    height: 900,
    position: '80% 55%',
  },
  svcProverki: {
    src: './img/svc-proverki.webp',
    srcAvif: './img/svc-proverki.avif',
    alt: 'Совещание за столом с документами',
    width: 1600,
    height: 1067,
    position: '65% 50%',
  },
  // Шапки статей (16.10.2026) — снимки заказчика, scripts/prepare-article-photos.py,
  // учёт — CREDITS.md, «Шапки статей 16.10.2026».
  articleDogovor: {
    src: './img/article-dogovor.webp',
    srcAvif: './img/article-dogovor.avif',
    alt: 'Подпись договора за тёмным столом',
    width: 1020,
    height: 933,
    position: '60% 35%',
  },
  articleProverka: {
    src: './img/article-proverka.webp',
    srcAvif: './img/article-proverka.avif',
    alt: 'Человек читает договор с ручкой в руке',
    width: 1600,
    height: 1066,
    position: '60% 55%',
  },
  // 22.10.2026 — «Сколько стоит вступление в СРО»: два башенных крана,
  // Kouji Tsuru, Unsplash License (CREDITS.md). Исходник невысокий (462 px),
  // кадр под плотной плёнкой шапки.
  articleStoimost: {
    src: './img/article-stoimost.webp',
    srcAvif: './img/article-stoimost.avif',
    alt: 'Два башенных крана на фоне неба',
    width: 1320,
    height: 462,
    position: '50% 50%',
  },
  // 02.11.2026 — куски кадров заказчика, которые целиком стоят в шапках
  // услуг (CREDITS.md, «Шапки статей 02.11.2026»): свободных снимков нет.
  articleVyhod: {
    src: './img/article-vyhod.webp',
    srcAvif: './img/article-vyhod.avif',
    alt: 'Ключи на листе с планом помещения',
    width: 1600,
    height: 904,
    position: '30% 40%',
  },
  articleUvedomleniya: {
    src: './img/article-uvedomleniya.webp',
    srcAvif: './img/article-uvedomleniya.avif',
    alt: 'Руки, бумаги и ноутбук на столе переговоров',
    width: 1600,
    height: 400,
    position: '55% 50%',
  },
  // 11.11.2026 — исходники, которые на сайте больше нигде не стоят
  // (CREDITS.md, «Шапки статей 11.11.2026»).
  articleSubpodryad: {
    src: './img/article-subpodryad.webp',
    srcAvif: './img/article-subpodryad.avif',
    alt: 'Геодезический приёмник на штативе, за ним башенный кран над стройкой',
    width: 1200,
    height: 675,
    position: '30% 40%',
  },
  articleTehzakazchik: {
    src: './img/article-tehzakazchik.webp',
    srcAvif: './img/article-tehzakazchik.avif',
    alt: 'План этажа на листе, ручка и свёрнутые чертежи на столе',
    width: 960,
    height: 1080,
    position: '60% 45%',
  },
  // 18.11.2026 — тоже исходники, которых на сайте больше нет
  // (CREDITS.md, «Шапки статей 18.11.2026»).
  articleDveSro: {
    src: './img/article-dve-sro.webp',
    srcAvif: './img/article-dve-sro.avif',
    alt: 'Силуэты двух изыскателей на закате: прибор на штативе, чертёж и ноутбук',
    width: 1320,
    height: 538,
    position: '62% 50%',
  },
  articleIsklyuchili: {
    src: './img/article-isklyuchili.webp',
    srcAvif: './img/article-isklyuchili.avif',
    alt: 'Стопка папок с подшитыми документами',
    width: 1240,
    height: 1086,
    position: '70% 50%',
  },
  // 24.11.2026 — куски кадров, которые целиком стоят на других страницах
  // (CREDITS.md, «Шапки статей 24.11.2026»): каска с уровнем — из кадра
  // «Вступления в СРО», план с размерами — из кадра проектировщиков.
  articlePozharka: {
    src: './img/article-pozharka.webp',
    srcAvif: './img/article-pozharka.avif',
    alt: 'Строительная каска и уровень на бетонном полу',
    width: 1600,
    height: 750,
    position: '60% 50%',
  },
  articleRabochaya: {
    src: './img/article-rabochaya.webp',
    srcAvif: './img/article-rabochaya.avif',
    alt: 'План этажа с размерными линиями крупным планом',
    width: 1200,
    height: 860,
    position: '55% 45%',
  },
  // 03.12.2026 — тоже куски кадров из шапок услуг (CREDITS.md, «Шапки
  // статей 03.12.2026»): кодексы — из «Подбора и проверки СРО», стол
  // переговоров — из «Специалистов НРС», без лиц.
  articleUroven: {
    src: './img/article-uroven.webp',
    srcAvif: './img/article-uroven.avif',
    alt: 'Тома «Градостроительный кодекс РФ» и «Законодательство о СРО» на столе у окна',
    width: 1200,
    height: 892,
    // На телефоне рамка узкая: слева окно и ноутбук, крупные буквы
    // корешков не ложатся под текст. На компьютере кадр по ширине целиком.
    position: '12% 50%',
  },
  articleNrs: {
    src: './img/article-nrs.webp',
    srcAvif: './img/article-nrs.avif',
    alt: 'Стол переговоров: бумаги, кружки, ноутбук и руки с ручкой',
    width: 1600,
    height: 800,
    position: '40% 25%',
  },
  articleRegion: {
    src: './img/article-region.webp',
    srcAvif: './img/article-region.avif',
    alt: 'Старинный глобус: Россия от Урала до Сибири',
    width: 1010,
    height: 1320,
    position: '30% 40%',
  },
  survey: {
    src: './img/slide-survey.webp',
    srcAvif: './img/slide-survey.avif',
    alt: 'Геодезист у тахеометра на штативе на размеченном участке',
    width: 1695,
    height: 2548,
    position: '50% 30%',
    thumb: './img/sro-thumb-survey.webp',
    thumbAvif: './img/sro-thumb-survey.avif',
  },
} satisfies Record<string, PageImage>
