#!/usr/bin/env node
/*
 * Minimalni vmesnik za agente: za vsak naslov izpiše samo eno vrstico
 *     <naslov>: <#HEX>        (ali  <naslov>: napaka)
 *
 *   node barva.js "Trubarjeva cesta 10, Ljubljana" ["Glavni trg 1, Maribor" ...]
 *   echo "Trubarjeva cesta 10, Ljubljana" | node barva.js
 *
 * Izhodna koda: 0 = vse uspelo, 1 = vsaj ena napaka.
 * Posnetki za preverjanje ostanejo v mapi rezultati/ (glej README).
 */
const { spawn, execFileSync } = require('child_process');
const path = require('path');

function zazeni(naslovi) {
  const fasada = path.join(__dirname, 'fasada.js');
  let cmd = process.execPath, args = [fasada, '--tiho', ...naslovi];
  // brez zaslona (Linux strežnik) -> virtualni zaslon, ker Google brskalniku brez okna ne da Street View
  if (process.platform === 'linux' && !process.env.DISPLAY) {
    try { execFileSync('which', ['xvfb-run'], { stdio: 'ignore' }); args = ['-a', '-s', '-screen 0 1920x1080x24', cmd, ...args]; cmd = 'xvfb-run'; } catch {}
  }
  const p = spawn(cmd, args, { stdio: ['ignore', 'inherit', 'ignore'] });
  p.on('exit', c => process.exit(c ?? 1));
}

const naslovi = process.argv.slice(2).filter(Boolean);
if (naslovi.length) zazeni(naslovi);
else if (!process.stdin.isTTY) {
  let t = ''; process.stdin.on('data', d => (t += d)).on('end', () => {
    const n = t.split(/\r?\n/).map(s => s.trim()).filter(Boolean);
    n.length ? zazeni(n) : process.exit(2);
  });
} else { process.stderr.write('uporaba: node barva.js "naslov" [...]\n'); process.exit(2); }
