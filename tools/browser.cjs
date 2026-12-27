const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const path = require("node:path");
(async () => {
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  try {
    for (const width of [1320, 390, 320]) {
      let page = await browser.newPage({
        viewport: { width, height: width > 850 ? 846 : 844 },
        locale: "en-US",
      });
      let errors = [];
      page.on("pageerror", (e) => errors.push(e.message));
      await page.goto(
        process.argv[2].startsWith("https://")
          ? process.argv[2]
          : "file://" + path.resolve(process.argv[2]),
      );
      await page.screenshot({
        path: path.resolve(process.argv[3], width + ".png"),
        fullPage: true,
      });
      console.log(
        width,
        await page.title(),
        await page.locator("h1").textContent(),
      );
      assert.equal(await page.locator(".pick").count(), 5);
      assert.equal(
        await page.evaluate(() => document.body.scrollWidth <= innerWidth),
        true,
      );
      await page
        .getByText("test_shop.Cart.test_last_item", { exact: true })
        .first()
        .click();
      assert.match(await page.locator("#reason").innerText(), /distinguishes/);
      await page.locator("#filter").selectOption("skipped");
      assert.equal(await page.locator(".pick").count(), 1);
      await page.locator("#search").fill("zzz");
      assert.equal(await page.locator(".pick").count(), 0);
      await page.locator("#search").fill("returns");
      await page.locator(".pick").click();
      await page.locator("#lang").click();
      assert.match(await page.locator("#reason").innerText(), /跳过/);
      await page.locator("#overview").click();
      await page.locator("summary").click();
      assert.match(await page.locator("#files").innerText(), /shop.py/);
      assert.equal(
        await page.evaluate(() => document.body.scrollWidth <= innerWidth),
        true,
      );
      console.log(width, "interactions ok", errors);
      assert.deepEqual(errors, []);
      await page.close();
    }
  } finally {
    await browser.close();
  }
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
