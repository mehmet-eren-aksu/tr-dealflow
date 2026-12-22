// Text used by app.js, one block per page language (<html lang="...">). Static text lives in each page's HTML.
(function () {
  // Turkish suffixes after a number depend on how the number is read: 33'ten, 17'ye, %39'unda.
  const UNITS = ["", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"];
  const TENS = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"];
  const word = n => { n = Math.round(Math.abs(n));
    if (n === 0) return "sıfır"; if (n % 10) return UNITS[n % 10]; if (n % 100) return TENS[(n % 100) / 10];
    if (n % 1000) return "yüz"; return n % 1e6 ? "bin" : "milyon"; };
  const lastVowel = w => [...w].reverse().find(c => "aeıioöuü".includes(c));
  const isBack = w => "aıou".includes(lastVowel(w));
  const endsVowel = w => "aeıioöuü".includes(w.at(-1));
  const isHard = w => "fstkçşhp".includes(w.at(-1));
  const tr = {
    dat: n => { const w = word(n); return "'" + (endsVowel(w) ? "y" : "") + (isBack(w) ? "a" : "e"); },           // 17'ye
    abl: n => { const w = word(n); return "'" + (isHard(w) ? "t" : "d") + (isBack(w) ? "an" : "en"); },         // 33'ten
    poss: n => { const w = word(n), v = lastVowel(w);                                                         // 15'i, 6'sı
      return "'" + (endsVowel(w) ? "s" : "") + ({a:"ı",ı:"ı",e:"i",i:"i",o:"u",u:"u",ö:"ü",ü:"ü"})[v]; },
    at: n => { const w = word(n); return "'" + (isHard(w) ? "t" : "d") + (isBack(w) ? "a" : "e"); },          // 30'da
    loc: n => { const w = word(n), v = lastVowel(w);                                                          // %39'unda
      return "'" + (endsVowel(w) ? "s" : "") + ({a:"ı",ı:"ı",e:"i",i:"i",o:"u",u:"u",ö:"ü",ü:"ü"})[v] + "nd" + (isBack(w) ? "a" : "e"); },
  };

  window.I18N = {
    tr: {
      locale: "tr-TR",
      pct: v => "%" + v,
      units: [" mr", " mn", " bin"],
      sector: {ai_ml:"Yapay zeka", gaming:"Oyun", b2b_saas:"B2B yazılım", fintech:"Fintek", energy_climate:"Enerji ve iklim",
        health:"Sağlık", media_consumer:"Tüketici uygulamaları", deeptech_hardware:"Derin teknoloji ve donanım",
        mobility_logistics:"Mobilite ve lojistik", ecommerce_retail:"E-ticaret ve perakende", food_agri:"Gıda ve tarım",
        edtech:"Eğitim teknolojisi", other:"Diğer"},
      stage: {pre_seed:"Ön tohum", seed:"Tohum", series_a:"Seri A", series_b:"Seri B", series_c:"Seri C", series_d_plus:"Seri D+",
        bridge:"Köprü", growth:"Büyüme", acquisition:"Satın alma", grant:"Hibe", unknown:"Belirtilmemiş"},
      link: {hq_turkey:"Türkiye merkezli", turkish_founders:"Yurtdışında Türk kurucu", turkish_investor:"Türk yatırımcı veya alıcı"},

      findings: (I, K, inv, p) => [
        `<b>Türk kurucular şirketlerini giderek yurtdışında kuruyor.</b> Yurtdışındaki Türk kurucuların Türkiye bağlantılı turlardaki payı 2025'te %${p(I.founders_share["2025"])} iken 2026'da %${p(I.founders_share["2026"])}${tr.dat(p(I.founders_share["2026"]))} çıktı. <a href="#zaman">Çeyrek grafiği</a>`,
        `<b>Türkiye merkezli tur sayısı çeyrek başına ${Math.round(I.hq_per_quarter["2025"])}${tr.abl(Math.round(I.hq_per_quarter["2025"]))} ${Math.round(I.hq_per_quarter["2026"])}${tr.dat(Math.round(I.hq_per_quarter["2026"]))} indi</b> (2025 → 2026)` +
          (I.articles_per_quarter ? `. Aynı dönemde Egirişim'deki yatırım haberleri de ${Math.round(I.articles_per_quarter["2025"])}${tr.abl(Math.round(I.articles_per_quarter["2025"]))} ${Math.round(I.articles_per_quarter["2026"])}${tr.dat(Math.round(I.articles_per_quarter["2026"]))} düştü; düşüşün bir kısmı kaynağın yayın temposundan.` : "."),
        `<b>Haberlerin çoğu temel bilgileri vermiyor.</b> Turların %${p([K.unknown_stage, K.rounds])}${tr.loc(p([K.unknown_stage, K.rounds]))} aşama, %${p([K.rounds - K.amount_disclosed, K.rounds])}${tr.loc(p([K.rounds - K.amount_disclosed, K.rounds]))} tutar yazmıyor. Türkiye merkezli şirketler en az şeffaf olanlar. <a href="#seffaflik">Ayrıntı</a>`,
        `<b>Oyun, Türkiye merkezli turlarda en büyük sektör</b> (${I.top_hq_sector[2]} turun ${I.top_hq_sector[1]}${tr.poss(I.top_hq_sector[1])}), ama yatırımcılarının çoğu yalnızca oyuna bakmıyor. Oyuna yatırım yapmış ve en az iki turu olan ${I.specialists.gaming[1]} yatırımcının ${I.specialists.gaming[0]}${tr.poss(I.specialists.gaming[0])} başka hiçbir sektöre yatırım yapmıyor; fintekte bu sayı ${I.specialists.fintech[1]}${tr.at(I.specialists.fintech[1])} ${I.specialists.fintech[0]}. <a href="#sektorler">Sektör grafiği</a>`,
        `<b>${inv[0].name}</b> ${inv[0].deals} turla açık ara en aktif yatırımcı; ${inv[0].led} turda lider. Onu ${inv[1].name} (${inv[1].deals} tur, ${inv[1].led} liderlik) ve ${inv[2].name} (${inv[2].deals}) izliyor. <a href="#yatirimcilar">Yatırımcılar</a>`,
        ["Borusan Ventures", "Insha Ventures"].every(n => inv.some(i => i.name === n)) && `<b>Kurumsal fonlar iki farklı biçimde davranıyor.</b> Borusan Ventures ${inv.find(i => i.name === "Borusan Ventures").deals} turun hiçbirinde lider değil ve hepsi yurtdışındaki şirketlerde; Insha Ventures ise ${inv.find(i => i.name === "Insha Ventures").deals} turunun ${inv.find(i => i.name === "Insha Ventures").led}${tr.loc(inv.find(i => i.name === "Insha Ventures").led)} lider ve hepsi Türkiye merkezli şirketlerde. <a href="#ag">Ortak yatırım ağı</a>`,
      ],
      timeNote: (I, p) => `<b>Yurtdışındaki Türk kurucuların payı %${p(I.founders_share["2025"])}${tr.abl(p(I.founders_share["2025"]))} %${p(I.founders_share["2026"])}${tr.dat(p(I.founders_share["2026"]))} çıktı.</b> Türkiye merkezli turlar çeyrek başına ${Math.round(I.hq_per_quarter["2025"])}${tr.abl(Math.round(I.hq_per_quarter["2025"]))} ${Math.round(I.hq_per_quarter["2026"])}${tr.dat(Math.round(I.hq_per_quarter["2026"]))} düştü (%${Math.round(100 - 100 * I.hq_per_quarter["2026"] / I.hq_per_quarter["2025"])} azalma)` +
        (I.articles_per_quarter ? `, Egirişim'deki yatırım haberleri ise ${Math.round(I.articles_per_quarter["2025"])}${tr.abl(Math.round(I.articles_per_quarter["2025"]))} ${Math.round(I.articles_per_quarter["2026"])}${tr.dat(Math.round(I.articles_per_quarter["2026"]))} (%${Math.round(100 - 100 * I.articles_per_quarter["2026"] / I.articles_per_quarter["2025"])} azalma). Yani düşüşün bir kısmı kaynaktan, ama tamamı değil.` : "."),
      sectorNote: I => `<b>Tek sektöre bağlı yatırımcı az.</b> Oyuna yatırım yapmış ve en az iki turu olan ${I.specialists.gaming[1]} yatırımcının ${I.specialists.gaming[0]}${tr.poss(I.specialists.gaming[0])} başka hiçbir sektöre yatırım yapmıyor. Fintekte bu sayı ${I.specialists.fintech[1]} yatırımcıda ${I.specialists.fintech[0]}.`,
      transpNote: I => `${I.acq_price_missing[1]} satın almanın ${I.acq_price_missing[0]}${tr.loc(I.acq_price_missing[0])} fiyat açıklanmamış. Toplam yatırım hacmi rakamları bu yüzden yanıltıcı olur; bu sayfada tur sayıları öne alındı.`,
      coverageNote: I => `Kapsam da eksik: APY Ventures 2025'te 24 yatırım yaptığını açıklıyor; basında bunların ${I.apy_2025}${tr.poss(I.apy_2025)} yer aldı.`,

      time: {aria: "Çeyreklere göre tur sayıları", q: q => q.replace(" ", " · "), qShort: q => q.slice(2).replace(" ", " "),
        total: n => `${n} tur`, acq: n => `+${n} satın alma`, acqShort: n => `+${n}`, acqTip: n => `Satın alma: ${n}`, articlesTip: n => `Egirişim'deki yatırım haberi: ${n}`},
      inv: {aria: "En aktif 15 yatırımcı", tip: r => `${r.deals} tur · ${r.led} lider · ${r.tr} Türkiye merkezli / ${r.abroad} yurtdışı`, top: s => `En sık sektör: ${s}`},
      net: {aria: "Yatırımcıların birlikte yatırım yaptığı ağ", fail: "Ağ grafiği yüklenemedi.",
        tip: (n, k) => `${n.deals} tur · ${n.led} lider · ${k} ortak yatırımcı`, top: "En sık",
        caption: (shown, all) => `En az 3 turda görünen ${all} yatırımcıdan birbirine bağlı ${shown}${tr.poss(shown)} (diğerlerinin bu gruptan ortak yatırımcısı yok). Daire boyutu tur sayısını, çizgi kalınlığı birlikte girdikleri tur sayısını gösteriyor. Bir yatırımcının üstüne gelince ortaklarını görürsün.`},
      sec: {aria: "Sektörlere göre tur sayısı", tip: s => `${s.tr} Türkiye merkezli · ${s.ab} yurtdışı bağlantılı`},
      transp: {stage: "Aşama yok", amount: "Tutar yok", price: "Fiyat yok", rounds: n => `${n} tur`, deals: n => `${n} işlem`, acq: "Satın almalar"},
      table: {count: (a, b) => `${a} / ${b} işlem`, empty: "Bu filtrelerle eşleşen işlem yok. Bir filtreyi kaldırmayı dene.",
        source: "Haber", lead: "Lider", other: "Diğer", more: n => `${n} işlem daha göster`, search: "tr"},
      eval: {fields: {deal_detected: "Yatırım olmayan haberi ayırt etme", company: "Şirket adı", stage: "Tur aşaması", amount: "Tutar",
          lead_investors: "Lider yatırımcı", turkey_link: "Türkiye bağlantısı"},
        notes: {raw: "Etiketçinin cevapları olduğu gibi kullanıldı. Yatırım olmayan haberleri ayırt etme satırında payda, yatırım olmadığı işaretlenen haber sayısıdır.",
          adj: "Claude ile etiketin ayrıştığı 12 haber metinle yeniden okundu; 8 etiket düzeltildi, belirsiz 1 haber çıkarıldı. Bu inceleme yalnızca Claude'un ayrıştığı satırlara bakıldığı için Claude lehine hafif bir yanlılık taşıyabilir; ana sonuç ham etiketlerdir."}},
    },

    en: {
      locale: "en-US",
      pct: v => v + "%",
      units: ["B", "M", "K"],
      sector: {ai_ml:"AI / ML", gaming:"Gaming", b2b_saas:"B2B software", fintech:"Fintech", energy_climate:"Energy & climate",
        health:"Health", media_consumer:"Consumer apps", deeptech_hardware:"Deep tech & hardware",
        mobility_logistics:"Mobility & logistics", ecommerce_retail:"E-commerce & retail", food_agri:"Food & agriculture",
        edtech:"Edtech", other:"Other"},
      stage: {pre_seed:"Pre-seed", seed:"Seed", series_a:"Series A", series_b:"Series B", series_c:"Series C", series_d_plus:"Series D+",
        bridge:"Bridge", growth:"Growth", acquisition:"Acquisition", grant:"Grant", unknown:"Not stated"},
      link: {hq_turkey:"Türkiye-HQ", turkish_founders:"Turkish founders abroad", turkish_investor:"Turkish investor or buyer"},

      findings: (I, K, inv, p) => [
        `<b>Turkish founders increasingly start their companies abroad.</b> Their share of Türkiye-linked rounds rose from ${p(I.founders_share["2025"])}% in 2025 to ${p(I.founders_share["2026"])}% in 2026. <a href="#zaman">Quarterly chart</a>`,
        `<b>Rounds at Türkiye-HQ companies fell from ${Math.round(I.hq_per_quarter["2025"])} to ${Math.round(I.hq_per_quarter["2026"])} per quarter</b> (2025 → 2026)` +
          (I.articles_per_quarter ? `. Funding news on Egirişim also fell, from ${Math.round(I.articles_per_quarter["2025"])} to ${Math.round(I.articles_per_quarter["2026"])} articles per quarter, so part of the drop is the source publishing less.` : "."),
        `<b>Most announcements leave out the basics.</b> ${p([K.unknown_stage, K.rounds])}% of rounds give no stage and ${p([K.rounds - K.amount_disclosed, K.rounds])}% give no amount. Türkiye-HQ companies disclose the least. <a href="#seffaflik">Details</a>`,
        `<b>Gaming is the largest sector among Türkiye-HQ rounds</b> (${I.top_hq_sector[1]} of ${I.top_hq_sector[2]}) but most of its investors are generalists. Of the ${I.specialists.gaming[1]} investors with at least two rounds, one of them in gaming, ${I.specialists.gaming[0]} invest only in gaming; in fintech it is ${I.specialists.fintech[0]} of ${I.specialists.fintech[1]}. <a href="#sektorler">Sector chart</a>`,
        `<b>${inv[0].name}</b> is by far the most active investor, with ${inv[0].deals} rounds, leading ${inv[0].led}. Next come ${inv[1].name} (${inv[1].deals} rounds, ${inv[1].led} led) and ${inv[2].name} (${inv[2].deals}). <a href="#yatirimcilar">Investors</a>`,
        ["Borusan Ventures", "Insha Ventures"].every(n => inv.some(i => i.name === n)) && `<b>Corporate funds behave in two different ways.</b> Borusan Ventures leads none of its ${inv.find(i => i.name === "Borusan Ventures").deals} rounds, all of them in companies based abroad; Insha Ventures leads ${inv.find(i => i.name === "Insha Ventures").led} of its ${inv.find(i => i.name === "Insha Ventures").deals}, all of them in Türkiye-HQ companies. <a href="#ag">Co-investment network</a>`,
      ],
      timeNote: (I, p) => `<b>The share of Turkish founders abroad rose from ${p(I.founders_share["2025"])}% to ${p(I.founders_share["2026"])}%.</b> Rounds at Türkiye-HQ companies fell from ${Math.round(I.hq_per_quarter["2025"])} to ${Math.round(I.hq_per_quarter["2026"])} per quarter (down ${Math.round(100 - 100 * I.hq_per_quarter["2026"] / I.hq_per_quarter["2025"])}%)` +
        (I.articles_per_quarter ? `, while funding news on Egirişim fell from ${Math.round(I.articles_per_quarter["2025"])} to ${Math.round(I.articles_per_quarter["2026"])} (down ${Math.round(100 - 100 * I.articles_per_quarter["2026"] / I.articles_per_quarter["2025"])}%). So the source explains part of the drop, but not all of it.` : "."),
      sectorNote: I => `<b>Few investors stick to one sector.</b> Of the ${I.specialists.gaming[1]} investors with at least two rounds, one of them in gaming, ${I.specialists.gaming[0]} invest in no other sector. In fintech it is ${I.specialists.fintech[0]} of ${I.specialists.fintech[1]}.`,
      transpNote: I => `${I.acq_price_missing[0]} of ${I.acq_price_missing[1]} acquisitions have no disclosed price. Total funding volume would be misleading, so this page leads with round counts.`,
      coverageNote: I => `Coverage is incomplete too: APY Ventures reports 24 investments in 2025; ${I.apy_2025} of them made the news.`,

      time: {aria: "Rounds per quarter", q: q => q.replace(" ", " · "), qShort: q => q.slice(2).replace(" ", " "),
        total: n => `${n} rounds`, acq: n => `+${n} acquisitions`, acqShort: n => `+${n}`, acqTip: n => `Acquisitions: ${n}`, articlesTip: n => `Funding articles on Egirişim: ${n}`},
      inv: {aria: "The 15 most active investors", tip: r => `${r.deals} rounds · ${r.led} led · ${r.tr} Türkiye-HQ / ${r.abroad} abroad`, top: s => `Most frequent sector: ${s}`},
      net: {aria: "Network of investors who invest together", fail: "The network chart could not be loaded.",
        tip: (n, k) => `${n.deals} rounds · ${n.led} led · ${k} co-investors`, top: "Most often with",
        caption: (shown, all) => `The ${shown} investors, out of ${all} with at least 3 rounds, that share a round with another one in the group. Circle size shows rounds; line width shows rounds they joined together. Hover over an investor to see its partners.`},
      sec: {aria: "Rounds by sector", tip: s => `${s.tr} Türkiye-HQ · ${s.ab} linked abroad`},
      transp: {stage: "No stage", amount: "No amount", price: "No price", rounds: n => `${n} rounds`, deals: n => `${n} deals`, acq: "Acquisitions"},
      table: {count: (a, b) => `${a} / ${b} deals`, empty: "No deals match these filters. Try removing one.",
        source: "Article", lead: "Lead", other: "Other", more: n => `Show ${n} more`, search: "en"},
      eval: {fields: {deal_detected: "Spotting non-funding news", company: "Company name", stage: "Round stage", amount: "Amount",
          lead_investors: "Lead investor", turkey_link: "Türkiye link"},
        notes: {raw: "The labeller's answers are used as they are. In the row on spotting non-funding news, the denominator is the number of articles labelled as not funding news.",
          adj: "The 12 articles where Claude and the label disagreed were re-read against the text; 8 labels were corrected and 1 ambiguous article was dropped. Because only Claude's disagreements were reviewed, this may lean slightly in Claude's favour; the raw labels are the main result."}},
    },
  };
})();
