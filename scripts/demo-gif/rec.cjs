// renders frames from real `parity report` and `mismatches` output (scenes.json); see `make demo-gif`
const { chromium } = require('../../dashboard/node_modules/@playwright/test');
const fs = require('fs');
(async () => {
  const b = await chromium.launch({ channel: 'chrome' });
  const p = await b.newPage({ viewport: { width: 1000, height: 626 } });
  await p.goto('file://' + __dirname + '/index.html');
  await p.evaluate(s => window.load(s), JSON.parse(fs.readFileSync(__dirname + '/scenes.json')));
  const end = await p.evaluate(() => window.render(1e9));
  fs.mkdirSync(__dirname + '/f', { recursive: true });
  let i = 0;
  for (let t = 0; t <= end + 3000; t += 100) {
    await p.evaluate(t => window.render(t), t);
    await p.screenshot({ path: `${__dirname}/f/${String(i++).padStart(4, '0')}.png` });
  }
  console.log(i, 'frames');
  await b.close();
})();
