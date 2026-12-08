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
    acc: n => { const w = word(n), v = lastVowel(w);                                                          // 15'i
      return "'" + (endsVowel(w) ? "y" : "") + ({a:"ı",ı:"ı",e:"i",i:"i",o:"u",u:"u",ö:"ü",ü:"ü"})[v]; },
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
        `<b>Oyun kendi başına bir ekosistem.</b> Türkiye merkezli turlarda en büyük sektör (${I.top_hq_sector[2]} turun ${I.top_hq_sector[1]}${tr.acc(I.top_hq_sector[1])}). Oyuna yatırım yapmış ve en az iki turu olan ${I.specialists.gaming[1]} yatırımcının ${I.specialists.gaming[0]}${tr.acc(I.specialists.gaming[0])} yalnızca oyuna yatırım yapıyor; fintekte bu sayı ${I.specialists.fintech[1]}${tr.at(I.specialists.fintech[1])} ${I.specialists.fintech[0]}. <a href="#sektorler">Sektör grafiği</a>`,
        `<b>${inv[0].name}</b> ${inv[0].deals} turla açık ara en aktif yatırımcı; ${inv[0].led} turda lider. Onu ${inv[1].name} (${inv[1].deals} tur, ${inv[1].led} liderlik) ve ${inv[2].name} (${inv[2].deals}) izliyor. <a href="#yatirimcilar">Yatırımcılar</a>`,
        inv.find(i => i.name === "Borusan Ventures") && `<b>Kurumsal fonlar iki farklı biçimde davranıyor.</b> Borusan Ventures ${inv.find(i => i.name === "Borusan Ventures").deals} turun hiçbirinde lider değil ve hepsi yurtdışındaki şirketlerde; Insha Ventures ve Yapay Zeka Fabrikası ise girdikleri turların çoğuna liderlik ediyor. <a href="#ag">Ortak yatırım ağı</a>`,
      ],
      timeNote: (I, p) => `<b>Yurtdışındaki Türk kurucuların payı %${p(I.founders_share["2025"])}${tr.abl(p(I.founders_share["2025"]))} %${p(I.founders_share["2026"])}${tr.dat(p(I.founders_share["2026"]))} çıktı.</b> Türkiye merkezli turlar çeyrek başına ${Math.round(I.hq_per_quarter["2025"])}${tr.abl(Math.round(I.hq_per_quarter["2025"]))} ${Math.round(I.hq_per_quarter["2026"])}${tr.dat(Math.round(I.hq_per_quarter["2026"]))} düştü (%${Math.round(100 - 100 * I.hq_per_quarter["2026"] / I.hq_per_quarter["2025"])} azalma)` +
        (I.articles_per_quarter ? `, Egirişim'deki yatırım haberleri ise ${Math.round(I.articles_per_quarter["2025"])}${tr.abl(Math.round(I.articles_per_quarter["2025"]))} ${Math.round(I.articles_per_quarter["2026"])}${tr.dat(Math.round(I.articles_per_quarter["2026"]))} (%${Math.round(100 - 100 * I.articles_per_quarter["2026"] / I.articles_per_quarter["2025"])} azalma). Yani düşüşün bir kısmı kaynaktan, ama tamamı değil.` : "."),
      sectorNote: I => `<b>Oyun kendi başına bir ekosistem gibi çalışıyor.</b> Oyuna yatırım yapmış ve en az iki turu olan ${I.specialists.gaming[1]} yatırımcının ${I.specialists.gaming[0]}${tr.acc(I.specialists.gaming[0])} başka hiçbir sektöre yatırım yapmıyor. Fintekte bu sayı ${I.specialists.fintech[1]} yatırımcıda ${I.specialists.fintech[0]}.`,
      transpNote: I => `${I.acq_price_missing[1]} satın almanın ${I.acq_price_missing[0]}${tr.loc(I.acq_price_missing[0])} fiyat açıklanmamış. Toplam yatırım hacmi rakamları bu yüzden yanıltıcı olur; bu sayfada tur sayıları öne alındı.`,
      coverageNote: I => `Kapsam da eksik: APY Ventures 2025'te 24 yatırım yaptığını açıklıyor; basında bunların ${I.apy_2025}${tr.acc(I.apy_2025)} yer aldı.`,

      time: {aria: "Çeyreklere göre tur sayıları", q: q => q.replace(" ", " · "), qShort: q => q.slice(2).replace(" ", " "),
        acq: n => `+${n} satın alma`, acqShort: n => `+${n} SA`, acqTip: n => `Satın alma: ${n}`, articlesTip: n => `Egirişim'deki yatırım haberi: ${n}`},
      inv: {aria: "En aktif 15 yatırımcı", tip: r => `${r.deals} tur · ${r.led} lider · ${r.tr} Türkiye merkezli / ${r.abroad} yurtdışı`, top: s => `En sık sektör: ${s}`},
      net: {aria: "Yatırımcıların birlikte yatırım yaptığı ağ", fail: "Ağ grafiği yüklenemedi.",
        tip: (n, k) => `${n.deals} tur · ${n.led} lider · ${k} ortak yatırımcı`, top: "En sık",
        caption: (shown, all) => `En az 3 turda görünen ${all} yatırımcıdan birbirine bağlı ${shown}${tr.acc(shown)} (diğerlerinin bu gruptan ortak yatırımcısı yok). Daire boyutu tur sayısını, çizgi kalınlığı birlikte girdikleri tur sayısını gösteriyor. Bir yatırımcının üstüne gelince ortaklarını görürsün.`},
      sec: {aria: "Sektörlere göre tur sayısı", tip: s => `${s.tr} Türkiye merkezli · ${s.ab} yurtdışı bağlantılı`},
      transp: {stage: "Aşama yok", amount: "Tutar yok", price: "Fiyat yok", rounds: n => `${n} tur`, deals: n => `${n} işlem`, acq: "Satın almalar"},
      table: {count: (a, b) => `${a} / ${b} işlem`, empty: "Bu filtrelerle eşleşen işlem yok. Bir filtreyi kaldırmayı dene.",
        source: "Haber", lead: "Lider", other: "Diğer", more: n => `${n} işlem daha göster`, search: "tr"},
      eval: {fields: {deal_detected: "Yatırım olmayan haberi ayırt etme", company: "Şirket adı", stage: "Tur aşaması", amount: "Tutar",
          lead_investors: "Lider yatırımcı", turkey_link: "Türkiye bağlantısı"},
        notes: {raw: "Etiketçinin cevapları olduğu gibi kullanıldı. Yatırım olmayan haberleri ayırt etme satırında payda, yatırım olmadığı işaretlenen haber sayısıdır.",
          adj: "Claude ile etiketin ayrıştığı 12 haber metinle yeniden okundu; 8 etiket düzeltildi, belirsiz 1 haber çıkarıldı. Bu inceleme yalnızca Claude'un ayrıştığı satırlara bakıldığı için Claude lehine hafif bir yanlılık taşıyabilir; ana sonuç ham etiketlerdir."}},
    },
  };
})();
