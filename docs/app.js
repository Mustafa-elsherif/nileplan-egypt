"use strict";
(function () {
  const data = window.NILE, week = window.BULLETIN;
  const $ = (id) => document.getElementById(id);
  const root = document.documentElement;
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  const ar = () => root.lang === "ar";
  const both = (a, e) => (ar() ? a : e);
  const tongue = () => (ar() ? "ar-EG" : "en-GB");
  const number = (v, digits = 0) =>
    new Intl.NumberFormat(tongue(), { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(v);
  const percent = (v) => new Intl.NumberFormat(tongue(), { style: "percent", maximumFractionDigits: 0 }).format(v);
  const day = (iso, about = { day: "numeric", month: "long" }) =>
    new Intl.DateTimeFormat(tongue(), { timeZone: "UTC", ...about }).format(new Date(iso + "T00:00:00Z"));
  const round = (v, to) => Math.round(v / to) * to;
  /* Arabic counts thousands in three ways */
  const thousands = (v) => {
    const k = Math.round(v / 1000), rest = k % 100;
    return `${number(k)} ${rest >= 3 && rest <= 10 ? "آلاف" : rest > 10 ? "ألفًا" : "ألف"}`;
  };
  const name = (p) => both(p.ar || p.name_ar, p.name);

  function make(tag, about = {}, ...inside) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(about)) {
      if (k === "class") e.className = v;
      else e.setAttribute(k, v);
    }
    e.append(...inside);
    return e;
  }
  /* Words with <b> in them, made without reading HTML */
  function fill(place, words) {
    place.replaceChildren(...words.split(/(\*[^*]+\*)/).map((w) => (w.startsWith("*") ? make("b", {}, w.slice(1, -1)) : w)));
  }

  const [grown, low, high] = data.delta;
  const million = (v) => number(v / 1e6, 2);

  function three() {
    const rows = [
      [both(`${million(grown)} مليون فدان`, `${million(grown)} million`),
        both(`أرز زُرعت في الدلتا صيف ٢٠٢٦، بين ${million(low)} و${million(high)}`, `feddans of rice grown in the Delta in the summer of 2026, between ${million(low)} and ${million(high)}`)],
      [both(`${number(Math.round(data.licence / 1000))} ألف فدان`, number(data.licence)),
        both("هي المصرّح بها في تسع محافظات", "feddans licensed, in nine governorates")],
      [both(`${number(data.spared[0], 1)} مليار م³`, `${number(data.spared[0], 1)} bn m³`),
        both("كان النيل سيوفّرها فعلًا لو التزم الجميع بالمصرّح به", "is what the Nile would really have kept had everyone stayed within the licence")],
    ];
    $("three").replaceChildren(...rows.map(([big, words]) => make("div", {}, make("dt", {}, words), make("dd", {}, big))));
  }

  /* The season */
  const last = data.drunk.length - 1, whole = data.drunk[last];
  const frames = [];
  let playing = 0, wanted = 6;
  function frame(k) {
    if (!frames[k]) {
      frames[k] = new Image();
      frames[k].src = `season/${String(k).padStart(2, "0")}.webp`;
    }
    return frames[k];
  }
  function show(k) {
    wanted = k;
    $("when").value = k;
    const picture = frame(k);
    const put = () => { if (wanted === k) $("frame").src = picture.src; };
    if (picture.complete) put(); else picture.addEventListener("load", put, { once: true });
    if (k < last) frame(k + 1);
    $("date").textContent = day(data.first_days[k], { day: "numeric", month: "long", year: "numeric" });
    $("when").setAttribute("aria-valuetext", $("date").textContent);
    fill($("drunk"), both(
      `شرب أرز الدلتا حتى هذا اليوم *${number(data.drunk[k], 1)} مليار متر مكعب* من ${number(whole, 1)} في الموسم كله.`,
      `By this day the Delta’s rice had drunk *${number(data.drunk[k], 1)} billion m³* of the season’s ${number(whole, 1)}.`));
    root.style.setProperty("--level", (data.drunk[k] / 6).toFixed(4));
  }
  function stop() {
    clearInterval(playing);
    playing = 0;
    $("play").setAttribute("aria-pressed", "false");
    $("play").setAttribute("aria-label", both("شغّل الموسم", "Play the season"));
  }
  function play() {
    if (wanted === last) show(0);
    $("play").setAttribute("aria-pressed", "true");
    $("play").setAttribute("aria-label", both("أوقف", "Pause"));
    playing = setInterval(() => {
      if (!frame(wanted + 1 > last ? last : wanted + 1).complete) return;
      if (wanted >= last) stop(); else show(wanted + 1);
    }, 320);
  }
  function marks() {
    const list = [];
    for (let v = 0; v <= 5.5; v += 0.5) {
      const full = Number.isInteger(v);
      const li = make("li", full ? {} : { class: "half" }, full && v ? number(v) : "");
      li.style.bottom = `${(v / 6) * 100}%`;
      list.push(li);
    }
    list[list.length - 1].append(both("مليار م³", "bn m³"));
    $("marks").replaceChildren(...list);
  }

  /* Grown against licensed */
  function bars() {
    const parts = data.parts.filter((p) => p.licence).sort((a, b) => b.rice[0] - a.rice[0]);
    const none = data.parts.filter((p) => !p.licence);
    const most = Math.max(...parts.map((p) => p.rice[2]));
    const at = (v) => `${(v / most) * 100}%`;
    const legend = make("ul", { class: "legend" },
      make("li", {}, make("i"), both("المزروع كما قاسه القمر الصناعي", "grown, as the satellite measured it")),
      make("li", {}, make("i", { class: "d" }), both("المصرّح به", "licensed")));
    const rows = parts.map((p) => {
      const fillBar = make("span", { class: "fill" }), range = make("span", { class: "range" }), licence = make("span", { class: "licence" });
      fillBar.style.width = at(p.rice[0]);
      range.style.insetInlineStart = at(p.rice[1]);
      range.style.width = at(p.rice[2] - p.rice[1]);
      licence.style.insetInlineStart = at(p.licence);
      const say = both(`${name(p)}: ${number(p.rice[0])} فدان مزروعة، ${number(p.licence)} مصرّح بها`, `${name(p)}: ${number(p.rice[0])} feddans grown, ${number(p.licence)} licensed`);
      return make("div", { class: "bar", role: "img", "aria-label": say, title: say },
        make("span", {}, name(p)), make("span", { class: "track" }, fillBar, range, licence),
        make("span", { class: "times" }, both(thousands(p.rice[0]), `${number(p.rice[0] / 1000)}k`)));
    });
    $("bars").replaceChildren(legend, ...rows);
    const ratio = grown / data.licence, twice = Math.abs(ratio - 2) < 0.1;
    fill($("count-say"), both(
      `زرعت الدلتا أرزًا على *${twice ? "نحو ضعف" : `${number(ratio, 1)} من`} المساحة* المصرّح بها. حتى لو عددنا كل المساحات الإضافية التي سمح بها القرار للتجارب والمياه المالحة، يبقى المزروع أكثر منها بنحو ${number(round(grown - data.licence - data.extra_licence, 10000) / 1000)} ألف فدان. وفي ${none.map(name).join(" و")}، حيث زراعته ممنوعة، لا يكاد يوجد أرز.`,
      `The Delta grew rice on *${twice ? "about twice" : `${number(ratio, 1)} times`} the area* it was licensed for. Even counting all the extra land the decree allowed for trials and for saltier water, it grew about ${number(round(grown - data.licence - data.extra_licence, 10000))} feddans more. In ${none.map(name).join(" and ")}, where rice is not allowed, there is next to none.`));
  }

  /* One feddan */
  const SEEP = 1340;
  function feddan() {
    const [rice, other] = data.water, more = rice - other;
    fill($("water-say"), both(
      `يُضخ إلى فدان الأرز من ٥ إلى ٩ آلاف متر مكعب، حسب الصنف. لكن أغلبها لا يضيع بسبب الأرز. لو زُرع الفدان ذرة أو قطنًا لتبخّر منه ${number(other)} م³ على أي حال. ما يزيده الأرز هو ما يتبخّر فوق ذلك، وما يتسرّب تحته: قرب البحر يضيع المتسرّب، وفي وسط الدلتا وجنوبها يُرفع من المصارف ويُستخدم مرة أخرى.`,
      `Between 5,000 and 9,000 m³ are pumped to a feddan of rice, depending on the variety. Most of that is not lost because of the rice. Under maize or cotton the same feddan would have evaporated ${number(other)} m³ anyway. What rice adds is what evaporates beyond that, and what seeps below it: near the sea the seepage is lost, while in the middle and south of the Delta it is lifted from the drains and used again.`));
    const rows = [
      ["same", other, both("كان سيتبخّر من أي محصول صيفي آخر", "would have evaporated from any other summer crop")],
      ["more", more, both("يتبخّر زيادة بسبب الأرز", "evaporates on top, because it is rice")],
      ["seep", SEEP, both("يتسرّب زيادة إلى المصارف: يضيع قرب البحر، ويعود للاستخدام بعيدًا عنه", "seeps on top, into the drains: lost near the sea, used again away from it")],
    ];
    const pour = make("div", { class: "pour" }, ...rows.map(([c, v, words]) => make("div", { class: c }, make("b", {}, number(v)), make("span", {}, words))));
    pour.style.gridTemplateRows = rows.map(([, v]) => `${v}fr`).join(" ");
    $("feddan").replaceChildren(pour);
    $("feddan").setAttribute("aria-label", rows.map(([, v, w]) => `${number(v)} ${both("م³", "m³")} ${w}`).join("; "));
    const [mid, least, most] = data.spared, beyond = grown - data.licence;
    const quoted = [5000, 9000].map((v) => number((beyond * v) / 1e9, 1));
    fill($("spared-say"), both(
      `لذلك لو التزمت كل محافظة بمساحتها لوفّر النيل *${number(mid, 1)} مليار متر مكعب* في الموسم، بين ${number(least, 1)} و${number(most, 1)}، وليس ما بين ${quoted[0]} و${quoted[1]} مليار التي يعطيها ضرب الفدادين الزائدة في كمية الضخ.`,
      `So had every governorate stayed within its area, the Nile would have kept *${number(mid, 1)} billion m³* in the season, between ${number(least, 1)} and ${number(most, 1)}, and not the ${quoted[0]} to ${quoted[1]} billion that come from multiplying the extra feddans by what is pumped.`));
  }

  /* The lattice: one diamond for each square kilometre */
  const bytes = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
  const maps = data.maps, layer = { grown: bytes(maps.grown), next: bytes(maps.next) };
  const zone = bytes(maps.zone), belt = bytes(maps.belt);
  let view = "grown", mix = 0, over = 0, moving = 0, coarse = 1;
  function lattice() {
    const c = $("lattice"), box = c.getBoundingClientRect(), dense = Math.min(devicePixelRatio || 1, 3);
    if (!box.width) return;
    const by = box.width < 620 ? 2 : 1; // kilometres to a diamond
    coarse = by;
    c.width = Math.round(box.width * dense);
    c.height = Math.round((box.width * dense * maps.rows) / maps.cols);
    const g = c.getContext("2d"), step = (c.width / maps.cols) * by;
    const wide = Math.floor(maps.cols / by), tall = Math.floor(maps.rows / by);
    const paint = (colour, half) => {
      g.fillStyle = colour;
      g.beginPath();
      for (let r = 0; r < tall; r++) for (let q = 0; q < wide; q++) {
        const s = half(r * by * maps.cols + q * by) * step;
        if (s <= 0) continue;
        const x = (q + 0.5) * step, y = (r + 0.5) * step;
        g.moveTo(x, y - s); g.lineTo(x + s, y); g.lineTo(x, y + s); g.lineTo(x - s, y);
      }
      g.fill();
    };
    paint("#1d4a55", (i) => (zone[i] && !belt[i] ? 0.2 : 0));
    paint("#7fa3a6", (i) => (belt[i] ? 0.24 : 0));
    if (over) paint("#3f7a87", (i) => (zone[i] === over ? 0.34 : 0));
    const share = (i) => {
      let sum = 0;
      for (let a = 0; a < by; a++) for (let b = 0; b < by; b++) {
        const j = i + a * maps.cols + b;
        sum += layer.grown[j] * (1 - mix) + layer.next[j] * mix;
      }
      return sum / (200 * by * by);
    };
    /* The diamond covers as much of its square as rice covers of the land */
    paint(mix > 0.5 ? "#62cbd6" : "#d9a640", (i) => { const s = share(i); return s > 0.01 ? Math.sqrt(s / 2) : 0; });
  }
  function turn(to) {
    view = to;
    for (const b of document.querySelectorAll("[data-view]")) b.setAttribute("aria-pressed", String(b.dataset.view === to));
    const from = mix, end = to === "next" ? 1 : 0, began = performance.now();
    cancelAnimationFrame(moving);
    const tick = (now) => {
      const t = calm.matches ? 1 : Math.min((now - began) / 700, 1);
      mix = from + (end - from) * t * t * (3 - 2 * t);
      lattice();
      if (t < 1) moving = requestAnimationFrame(tick);
    };
    moving = requestAnimationFrame(tick);
    describe();
  }
  function describe() {
    const p = over ? data.parts[over - 1] : null;
    const words = view === "grown"
      ? both(
        `كل معيّن ${coarse > 1 ? "أربعة كيلومترات مربعة" : "كيلومتر مربع"}، ويغطي من مربعه ما يغطيه الأرز من الأرض. النقاط الفاتحة في الشمال هي حزام الملح.`,
        `Each diamond stands for ${coarse > 1 ? "four square kilometres" : "a square kilometre"} and covers as much of its square as rice covers of the land. The paler dots in the north are the salt belt.`)
      : both("نفس المساحة المصرّح بها، حيث تكلّف أقل ماء وتغسل حزام الملح.", "The licensed area, where it costs least water and washes the salt belt.");
    $("lattice-say").textContent = p
      ? both(`${name(p)}: ${number(p.rice[0])} فدان في ٢٠٢٦، والمصرّح به ${number(p.licence)}.`, `${name(p)}: ${number(p.rice[0])} feddans in 2026, ${number(p.licence)} licensed.`)
      : words;
  }
  function point(e) {
    const box = $("lattice").getBoundingClientRect();
    const col = Math.floor(((e.clientX - box.left) / box.width) * maps.cols), row = Math.floor(((e.clientY - box.top) / box.height) * maps.rows);
    const now = zone[row * maps.cols + col] || 0;
    if (now !== over) { over = now; lattice(); describe(); }
  }

  function ways() {
    const w = data.ways;
    const rows = [
      ["pattern", both("توزيع ٢٠٢٦ نفسه، مصغّرًا إلى المصرّح به", "The pattern of 2026, shrunk to the licence")],
      ["sea", both("كله قرب البحر", "All of it nearest the sea")],
      ["steady", both("المقترح", "Proposed")],
    ];
    const head = both(
      ["", "ماء يزيد عن أي محصول آخر، مليون م³", "أرض مالحة لم تُغسل، فدان", "أرز بعد أرز، فدان", "مربعات من ٢٥ كم² تُفتح لها الترع"],
      ["", "Water beyond another crop, million m³", "Salt land left unwashed, feddans", "Rice after rice, feddans", "25 km² blocks whose canals open"]);
    const span = (v) => `${number(Math.min(...v))} – ${number(Math.max(...v))}`;
    $("ways").replaceChildren(
      make("caption", {}, both(`كل الطرق تزرع ${number(data.licence)} فدان. مدى الماء على الاحتمالات التسعة.`, `Every way grows ${number(data.licence)} feddans. The water is its range over the nine worlds.`)),
      make("thead", {}, make("tr", {}, ...head.map((h) => make("th", { scope: "col" }, h)))),
      make("tbody", {}, ...rows.map(([k, words]) => make("tr", k === "steady" ? { class: "ours" } : {},
        make("th", { scope: "row" }, words),
        ...[span(w[k].water), number(w[k].unwashed), number(w[k].again), number(w[k].blocks)].map((v, i) => make("td", { "data-label": head[i + 1] }, make("span", {}, v)))))));
  }

  /* The bulletin */
  const [SOIL, FULL_CROP, FEDDAN] = [0.3, 1.2, 4200.83];
  function bulletin() {
    const about = { day: "numeric", month: "long" };
    fill($("week-say"), both(
      `كم يشرب فدانك في الأسبوع الآن؟ الحساب من طقس ${day(week.weather[0], about)} إلى ${day(week.weather[1], { ...about, year: "numeric" })}، وتُعاد كتابته آليًا كل يوم اثنين.`,
      `How much does your feddan drink in a week now? Worked out from the weather of ${day(week.weather[0], about)} to ${day(week.weather[1], { ...about, year: "numeric" })}, and written again by itself every Monday.`));
    const kept = $("where").value || "EG-KFS";
    $("where").replaceChildren(...Object.entries(week.parts).map(([code, p]) => make("option", { value: code }, name(p))));
    $("where").value = kept;
    thirst();
  }
  function thirst() {
    const p = week.parts[$("where").value], cover = $("cover").value / 100;
    const m3 = (7 * p.reference * (cover * FULL_CROP + (1 - cover) * SOIL) * FEDDAN) / 1000;
    $("cover-say").textContent = percent(cover);
    $("cover").setAttribute("aria-valuetext", percent(cover));
    const now = p.cover === undefined ? "" : both(` متوسط ما يغطيه الزرع في المحافظة اليوم ${percent(p.cover)}.`, ` Across the governorate plants cover ${percent(p.cover)} of the fields today.`);
    fill($("answer"), both(`يتبخّر من الفدان *${number(m3)} م³* في الأسبوع.${now}`, `One feddan loses *${number(m3)} m³* a week to the air.${now}`));
  }

  function trust() {
    const q = data.quality, m = data.methods.right;
    $("check-eye").replaceChildren(
      make("h3", {}, both("المساحة", "The area")),
      make("p", {}, both(
        `قرأنا بالعين ${number(data.readings)} مربعًا اختيرت عشوائيًا، كل منها ٢٠ مترًا. وافقتها الخريطة في ${percent(q.map.right)} من الأرض، وفي ${percent(q.map.hard)} من الحقول الصعبة، حيث تصيب قاعدة الماء الواقف وحدها ${percent(m.rule)}. ثم صُحّح الرقم الكلي بهذه القراءة. القراءة من الصور نفسها لا من الأرض، ولم يزر أحد الحقول.`,
        `${number(data.readings)} squares of 20 metres, chosen at random, were read by eye. The map agreed on ${percent(q.map.right)} of the land, and on ${percent(q.map.hard)} of the hard fields, where the standing-water rule alone gets ${percent(m.rule)}. The total was then corrected with these readings. They were read from the same pictures, not on the ground: nobody visited the fields.`)));
    $("check-water").replaceChildren(
      make("h3", {}, both("الماء", "The water")),
      make("p", {}, both(
        "في أغسطس حسب القمر الصناعي أن حقول الأرز حول سخا تشرب ٦٫٨ مم في اليوم، وهو ما سجّلته أحواض القياس هناك في موسمين سابقين. بعيدًا عن سخا لا يوجد قياس نقارن به، فالفروق بين المحافظات أقل يقينًا.",
        "For August the satellite puts the rice around Sakha at 6.8 mm a day, which is what the measuring tanks there recorded in two earlier seasons. Away from Sakha there is nothing to compare with, so the differences between governorates are less certain.")));
  }

  function write() {
    $("lang").textContent = ar() ? "English" : "العربية";
    document.title = both("نايل بلان: كم شرب الأرز؟", "NilePlan: what did the rice drink?");
    three(); marks(); show(wanted); bars(); feddan(); describe(); ways(); bulletin(); trust();
    if (!playing) stop();
  }
  $("lang").addEventListener("click", () => {
    root.lang = ar() ? "en" : "ar";
    root.dir = ar() ? "rtl" : "ltr";
    write();
    lattice();
  });
  $("play").addEventListener("click", () => { seen.disconnect(); if (playing) stop(); else play(); });
  $("when").addEventListener("input", (e) => { seen.disconnect(); stop(); show(Number(e.target.value)); });
  $("where").addEventListener("change", thirst);
  $("cover").addEventListener("input", thirst);
  $("ask").addEventListener("submit", (e) => e.preventDefault());
  for (const b of document.querySelectorAll("[data-view]")) b.addEventListener("click", () => turn(b.dataset.view));
  $("lattice").addEventListener("pointermove", point);
  $("lattice").addEventListener("pointerdown", point);
  $("lattice").addEventListener("pointerleave", () => { over = 0; lattice(); describe(); });
  addEventListener("resize", lattice);
  let asked = false;
  function sink() {
    asked = false;
    const far = root.scrollHeight - innerHeight;
    root.style.setProperty("--down", far > 0 ? Math.min(scrollY / far, 1).toFixed(4) : 0);
  }
  addEventListener("scroll", () => { if (!asked) { asked = true; requestAnimationFrame(sink); } }, { passive: true });
  /* The film plays once by itself when it first comes into view, unless someone has touched it */
  const seen = new IntersectionObserver((all) => {
    if (all.some((e) => e.isIntersecting)) { seen.disconnect(); if (!calm.matches && !playing) { show(0); play(); } }
  }, { threshold: 0.6 });

  lattice();
  write();
  sink();
  seen.observe(document.querySelector(".screen"));
})();
