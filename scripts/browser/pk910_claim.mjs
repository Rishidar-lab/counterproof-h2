// PoW-faucet claim automation (keyless, headless Chromium). Funds a Sepolia address with test ETH.
// Usage: node scripts/browser/pk910_claim.mjs <address> [maxMinutes]
import { chromium } from 'playwright';
const ADDRESS = process.argv[2];
const MAX_MIN = Number(process.argv[3] || 15);
if (!/^0x[0-9a-fA-F]{40}$/.test(ADDRESS || '')) { console.error('bad address'); process.exit(2); }
const t0 = Date.now();
const log = (...a) => console.log(`+${((Date.now()-t0)/1000).toFixed(1)}s`, ...a);

const browser = await chromium.launch({
  headless: true, executablePath: '/usr/bin/google-chrome',
  args: ['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu'],
});
const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 } });
const page = await ctx.newPage();
page.on('console', m => { const t = m.text(); if (!/font-size:0/.test(t)) log('CONSOLE', m.type(), t.slice(0, 160)); });
let captchaLoad = null;
page.on('response', r => { if (r.url().includes('captchaScript')) { captchaLoad = r.status(); log('CAPTCHA_SCRIPT', r.status(), r.url().slice(0, 90)); } });

await page.goto('https://sepolia-faucet.pk910.de/', { waitUntil: 'load', timeout: 60000 });
log('title', await page.title());

// Wait for a captcha iframe (turnstile / custom) to appear.
let iframe = null;
for (let i = 0; i < 24 && !iframe; i++) {
  iframe = await page.$('iframe[src*="challenges.cloudflare"], iframe[src*="turnstile"], iframe[src*="recaptcha"], iframe[src*="hcaptcha"]');
  if (!iframe) await page.waitForTimeout(2500);
}
log('captcha iframe found:', !!iframe, 'captchaScript status:', captchaLoad);
if (iframe) log('iframe src', (await iframe.getAttribute('src') || '').slice(0, 90));

const state = async () => page.evaluate(() => {
  const txt = document.body.innerText.replace(/\n+/g, ' | ');
  const btns = [...document.querySelectorAll('button')].map(b => ({ t: (b.textContent || '').trim(), cls: b.className, dis: b.disabled }));
  return { btns, txt: txt.slice(0, 400) };
});

await page.fill('input.form-control', ADDRESS);
for (let attempt = 1; attempt <= 6; attempt++) {
  const s = await state();
  if (/stop mining/i.test(s.txt)) { log('mining already running'); break; }
  log(`start attempt ${attempt}; buttons=${JSON.stringify(s.btns.filter(b => /mine|claim|stop/i.test(b.t)))}`);
  await page.click('button.start-action').catch(e => log('click err', String(e).slice(0, 120)));
  await page.waitForTimeout(7000);
  const s2 = await state();
  if (/stop mining|mining|hash|reward/i.test(s2.txt)) { log('mining started?', s2.txt.slice(0, 220)); break; }
}

const deadline = Date.now() + MAX_MIN * 60_000;
let claimed = false;
while (Date.now() < deadline && !claimed) {
  await page.waitForTimeout(5000);
  const s = await state();
  const prog = s.txt.match(/[0-9.]+\s*(SepETH|ETH)[^|]*/gi) || [];
  log('state', JSON.stringify(prog.slice(0, 4)), 'btns', JSON.stringify(s.btns.filter(b => /claim|stop/i.test(b.t))));
  if (/stop mining/i.test(s.txt) === false && /start mining/i.test(s.txt)) log('WARN: session seems stopped');
  const claimBtn = s.btns.find(b => /claim/i.test(b.t) && !b.dis);
  if (claimBtn) {
    log('CLAIMING now');
    await page.click('button:has-text("Claim")').catch(e => log('claim click err', String(e).slice(0, 120)));
    await page.waitForTimeout(12000);
    const after = (await state()).txt;
    log('after claim:', after.slice(0, 500));
    if (/success|claimed|sent|reward|transaction/i.test(after)) { claimed = true; break; }
  }
}
await page.screenshot({ path: '/home/parzival/counterproof/.counterproof-tmp/pk910_final.png', fullPage: true });
log('RESULT claimed=', claimed);
await browser.close();
process.exit(claimed ? 0 : 3);
