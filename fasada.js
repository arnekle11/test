#!/usr/bin/env node
/*
 * Barva fasade – samodejno po navodilih vmesnika "Barva fasade".
 *
 *   1. Naslov vpiše v vmesnik (polje "Naslov") in vzame povezavo "Odpri na Google Maps".
 *   2. Odpre Google Maps, poišče hišo, odpre Street View in kamero obrne proti hiši.
 *   3. Posname del fasade (sredina pogleda) in posnetek naloži v vmesnik.
 *   4. Prebere hex barvo, ki jo izračuna vmesnik, in klikne "Shrani".
 *
 * Uporaba:
 *   node fasada.js "Prešernov trg 1, Ljubljana"           # en naslov
 *   node fasada.js -f naslovi.txt                          # en naslov na vrstico
 *   node fasada.js --skrito "Prešernov trg 1, Ljubljana"  # brez okna (Google Street View tako pogosto ostane črn)
 *
 * Brskalnik se privzeto odpre z oknom, ker Google brskalniku brez okna (headless) ne da panorame.
 * Na strežniku brez zaslona zaženi z:  xvfb-run -a node fasada.js "naslov"
 *   node fasada.js --slika posnetek.png "naslov"           # preskoči Google Maps, uporabi svojo sliko
 *
 * Rezultati gredo v mapo rezultati/: posnetek Street View, posnetek vmesnika z barvo
 * in rezultati.csv (naslov, hex, povezava na Street View za ročno preverjanje).
 */
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const args = process.argv.slice(2);
const opt = { tiho: false, skrito: false, slika: null, datoteka: null, vmesnik: path.join(__dirname, 'vmesnik', 'index.html') };
const naslovi = [];
for (let i = 0; i < args.length; i++) {
  const a = args[i];
  if (a === '--skrito') opt.skrito = true;
  else if (a === '--tiho') opt.tiho = true;
  else if (a === '--vidno') {} // privzeto
  else if (a === '--slika') opt.slika = args[++i];
  else if (a === '-f') opt.datoteka = args[++i];
  else if (a === '--vmesnik') opt.vmesnik = args[++i];
  else naslovi.push(a);
}
if (opt.datoteka) naslovi.push(...fs.readFileSync(opt.datoteka, 'utf8').split(/\r?\n/).map(s => s.trim()).filter(Boolean));
// vrstica je lahko "naslov|lat|lon" (npr. iz GURS) – potem kamero usmerimo na točne koordinate hiše
const vnosi = naslovi.map(v => { const [n, la, lo] = v.split('|').map(x => x.trim()); return la && lo ? { naslov: n, lat: +la, lng: +lo } : { naslov: n }; });
if (!naslovi.length) { console.error('Podaj naslov, npr.: node fasada.js "Prešernov trg 1, Ljubljana"'); process.exit(1); }

const OUT = path.join(__dirname, 'rezultati');
const log = (...a) => { if (!opt.tiho) console.log(...a); };
fs.mkdirSync(OUT, { recursive: true });
const slug = s => s.normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-zA-Z0-9]+/g, '_').replace(/^_|_$/g, '').slice(0, 60);

/* ---------- geometrija ---------- */
const rad = d => d * Math.PI / 180;
function smer(lat1, lng1, lat2, lng2) { // azimut od panorame do hiše, v stopinjah
  const y = Math.sin(rad(lng2 - lng1)) * Math.cos(rad(lat2));
  const x = Math.cos(rad(lat1)) * Math.sin(rad(lat2)) - Math.sin(rad(lat1)) * Math.cos(rad(lat2)) * Math.cos(rad(lng2 - lng1));
  return (Math.atan2(y, x) * 180 / Math.PI + 360) % 360;
}
function razdalja(lat1, lng1, lat2, lng2) {
  const R = 6371000, a = Math.sin(rad(lat2 - lat1) / 2) ** 2 + Math.cos(rad(lat1)) * Math.cos(rad(lat2)) * Math.sin(rad(lng2 - lng1) / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(a));
}

/* ---------- Google Maps ---------- */
async function soglasje(page) {
  // EU stran s piškotki (consent.google.com) – sprejmi
  for (const t of ['Accept all', 'Sprejmi vse', 'Alle akzeptieren', 'Prihvati sve', 'Reject all', 'Zavrni vse']) {
    const b = page.getByRole('button', { name: t }).first();
    if (await b.isVisible().catch(() => false)) { await b.click(); await page.waitForLoadState('domcontentloaded'); return; }
  }
}
const izUrl = (url, re) => { const m = decodeURIComponent(url).match(re); return m ? m.slice(1).map(Number) : null; };

async function hisaKoordinate(page, mapsUrl) {
  await page.goto(mapsUrl, { waitUntil: 'domcontentloaded' });
  await soglasje(page);
  // počakaj, da Maps preusmeri na /place/... z @lat,lng; točna lega pina je v !3d<lat>!4d<lng>
  let tocka = null;
  for (let i = 0; i < 40 && !tocka; i++) {
    await page.waitForTimeout(500);
    tocka = izUrl(page.url(), /!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)/);
    if (!tocka && i > 20) tocka = izUrl(page.url(), /@(-?\d+\.\d+),(-?\d+\.\d+)/);
    if (!tocka && i === 10) { // več zadetkov – klikni prvega
      const prvi = page.locator('a[href*="/maps/place/"]').first();
      if (await prvi.isVisible().catch(() => false)) await prvi.click();
    }
  }
  if (!tocka) throw new Error('Google Maps ni našel naslova.');
  return { lat: tocka[0], lng: tocka[1] };
}

// Street View URL: @lat,lng,<višina>a,<fov>y,<smer>h,<naklon>t ... !2e0 = Googlov posnetek, !2e10 = fotografija uporabnika
const panoIzUrl = url => (/!2e10\b/.test(url) ? null : izUrl(url, /@(-?\d+\.\d+),(-?\d+\.\d+),[\d.]+a,[\d.]+y,[\d.]+h,[\d.]+t/));
async function cakajPano(page, s = 20) {
  for (let i = 0; i < s * 2; i++) { const p = panoIzUrl(page.url()); if (p) return p; await page.waitForTimeout(500); }
  return null;
}

async function streetView(page, hisa, datoteka, natancno = false, mapsUrl = null) {
  // 1) kot uporabnik: na kartici naslova klikni "Street View" – Google sam izbere panoramo in jo obrne proti hiši
  //    (pri natančnih koordinatah preskočimo: Google pogosto ne pozna številk z dodatkom, npr. 1a -> odpre hišo 1)
  let pano = null;
  const gumb = page.locator('button[aria-label="Street View"], button[aria-label*="Street View" i]').first();
  if (natancno) {
    // a) poišči koordinate hiše (žebljiček) in klikni predogled Street View spodaj desno
    // b) rezerva: poišči naslov in klikni Street View na kartici kraja
    const poti = [
      [`https://www.google.com/maps/search/?api=1&query=${hisa.lat},${hisa.lng}`, 'last'],
      [mapsUrl, 'first'],
    ];
    for (const [url, kateri] of poti) {
      if (!url) continue;
      await page.goto(url, { waitUntil: 'domcontentloaded' });
      await soglasje(page);
      const b = page.locator('button[aria-label="Street View"]')[kateri]();
      await b.waitFor({ state: 'visible', timeout: 12000 }).catch(() => {});
      if (!(await b.isVisible().catch(() => false))) continue;
      await b.click();
      pano = await cakajPano(page, 15);
      if (pano && razdalja(pano[0], pano[1], hisa.lat, hisa.lng) <= 120) break;
      pano = null;
    }
    if (!pano) throw new Error('Blizu hiše ni Googlovega Street View posnetka.');
    const id = (decodeURIComponent(page.url()).match(/!1s([^!]+)!2e0/) || [])[1];
    const dd = razdalja(pano[0], pano[1], hisa.lat, hisa.lng);
    const h = smer(pano[0], pano[1], hisa.lat, hisa.lng);
    // približaj: hiša (~14 m) naj zapolni pogled
    const fov = Math.max(20, Math.min(75, 2 * Math.atan(7 / Math.max(dd, 1)) * 180 / Math.PI));
    if (id) {
      await page.goto(`https://www.google.com/maps/@?api=1&map_action=pano&pano=${encodeURIComponent(id)}&heading=${h.toFixed(1)}&pitch=3&fov=${fov.toFixed(0)}`, { waitUntil: 'domcontentloaded' });
      await cakajPano(page);
    }
  } else if (await gumb.isVisible().catch(() => false)) { await gumb.click(); pano = await cakajPano(page); }
  // 2) rezerva: "rumeni možiček" na koordinatah hiše, kamero obrnemo sami
  if (!pano) {
    await page.goto(`https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=${hisa.lat},${hisa.lng}`, { waitUntil: 'domcontentloaded' });
    await soglasje(page);
    pano = await cakajPano(page);
    if (!pano) throw new Error('Na tem naslovu ni Googlovega Street View posnetka.');
    const h = smer(pano[0], pano[1], hisa.lat, hisa.lng);
    await page.goto(`https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=${pano[0]},${pano[1]}&heading=${h.toFixed(1)}&pitch=8&fov=60`, { waitUntil: 'domcontentloaded' });
    await cakajPano(page);
  }
  const svUrl = page.url();
  const heading = Number((decodeURIComponent(svUrl).match(/,(\d+(?:\.\d+)?)h,/) || [])[1] ?? NaN);
  const d = razdalja(pano[0], pano[1], hisa.lat, hisa.lng);
  await page.mouse.move(5, 400);      // miška stran od slike, da ne riše puščic
  await page.waitForTimeout(6000);    // naj se slike naložijo do konca
  // 3) posnemi sredino pogleda (tam je fasada; gumbi so ob robovih)
  const vp = page.viewportSize();
  const clip = natancno  // kamera je usmerjena v hišo -> sredina pogleda; sicer zgornja sredina (nad pritličjem)
    ? { x: Math.round(vp.width * 0.3), y: Math.round(vp.height * 0.38), width: Math.round(vp.width * 0.4), height: Math.round(vp.height * 0.36) }
    : { x: Math.round(vp.width * 0.2), y: Math.round(vp.height * 0.1), width: Math.round(vp.width * 0.6), height: Math.round(vp.height * 0.4) };
  await page.screenshot({ path: datoteka, clip });
  await page.screenshot({ path: datoteka.replace(/\.png$/, '_cel.png') });
  return { svUrl, heading, razdalja: d };
}

/* ---------- vmesnik "Barva fasade" ---------- */
async function vmesnik(ui, naslov, slika) {
  await ui.fill('#addr', '');
  await ui.type('#addr', naslov);              // vpiše naslov tako kot uporabnik
  const mapsUrl = await ui.getAttribute('#go', 'href');
  return {
    mapsUrl,
    async barva() {
      await ui.setInputFiles('#file', slika);  // = "klikni za izbiro datoteke"
      await ui.waitForFunction(() => document.getElementById('sample').hidden && !document.getElementById('save').disabled);
      await ui.waitForTimeout(300);
      const hex = (await ui.textContent('#hex')).trim();
      const kako = (await ui.textContent('#how')).trim();
      const paleta = await ui.$$eval('#pal button', bs => bs.map(b => b.title));
      return { hex, kako, paleta };
    },
  };
}

(async () => {
  const browser = await chromium.launch({ headless: opt.skrito, args: ['--lang=en-US'] });
  const ctx = await browser.newContext({ locale: 'en-US', viewport: { width: 1280, height: 800 } });
  const ui = await ctx.newPage();
  await ui.goto('file://' + path.resolve(opt.vmesnik));
  const maps = opt.slika ? null : await ctx.newPage();

  const csv = path.join(OUT, 'rezultati.csv');
  if (!fs.existsSync(csv)) fs.writeFileSync(csv, 'naslov,hex,opis,street_view\n');
  const esc = s => '"' + String(s ?? '').replace(/"/g, '""') + '"';
  let napake = 0;

  for (const vnos of vnosi) {
    const naslov = vnos.naslov;
    const ime = slug(naslov) || 'naslov';
    log(`\n▶ ${naslov}`);
    try {
      const v = await vmesnik(ui, naslov, null);
      log('  1. vpisano v vmesnik, povezava:', v.mapsUrl);
      let slika = opt.slika, sv = null;
      if (!slika) {
        const natancno = vnos.lat != null;
        const hisa = natancno ? { lat: vnos.lat, lng: vnos.lng } : await hisaKoordinate(maps, v.mapsUrl);
        log(`  2. hiša na ${hisa.lat}, ${hisa.lng}`);
        slika = path.join(OUT, `${ime}_streetview.png`);
        sv = await streetView(maps, hisa, slika, natancno, v.mapsUrl);
        log(`  3. Street View: ${Math.round(sv.razdalja)} m od hiše, smer ${isNaN(sv.heading) ? '?' : Math.round(sv.heading)}° → ${path.relative(process.cwd(), slika)}`);
      }
      const r = await (await vmesnik(ui, naslov, slika)).barva();
      const temno = r.hex.slice(1).match(/../g).every(x => parseInt(x, 16) < 24);
      if (temno && sv) throw new Error('Street View je ostal črn (Google ni naložil slike). Zaženi brez --skrito (na strežniku z xvfb-run) ali preveri povezavo: ' + sv.svUrl);
      await ui.screenshot({ path: path.join(OUT, `${ime}_vmesnik.png`), fullPage: true });
      await ui.click('#save');
      log(`  4. BARVA FASADE: ${r.hex}  (${r.kako})`);
      log(`     druge barve: ${r.paleta.join(', ')}`);
      if (sv) log(`     preveri sam: ${sv.svUrl}`);
      if (opt.tiho) console.log(`${naslov}: ${r.hex}`);
      fs.appendFileSync(csv, [esc(naslov), r.hex, esc(r.kako), esc(sv?.svUrl || opt.slika)].join(',') + '\n');
    } catch (e) {
      napake++;
      if (opt.tiho) console.log(`${naslov}: napaka`);
      log('  ✗ napaka:', e.message.split('\n')[0]);
      if (maps) await maps.screenshot({ path: path.join(OUT, `${ime}_napaka.png`) }).catch(() => {});
    }
  }
  await ui.screenshot({ path: path.join(OUT, 'seznam.png'), fullPage: true });
  log(`\nRezultati: ${path.relative(process.cwd(), csv)}`);
  await browser.close();
  process.exit(napake ? 1 : 0);
})();
