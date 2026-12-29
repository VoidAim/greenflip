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
      await page.locator("#method").click();
      assert.match(await page.locator("#files").innerText(), /shop.py/);
      assert.equal(
        await page.evaluate(() => document.body.scrollWidth <= innerWidth),
        true,
      );
      assert.match(
        await page.locator("#flags").innerText(),
        /test_paid_shipping/,
      );
      if (await page.locator("#alt").isVisible()) {
        await page.locator("#alt").click();
        await page.waitForURL("**/weaker.html?lang=zh");
        const predicted = page.locator("#prediction strong");
        const cells = page.locator("#matrix .cell.pass");
        assert.equal(await cells.count(), 4);
        assert.match(await page.locator("h1").innerText(), /放宽/);
        assert.match(
          await page.locator("#flags").innerText(),
          /test_shop.py:6/,
        );
        for (const [option, before, after] of [
          ["True", "通过", "通过"],
          ["None", "失败", "失败"],
          ["False", "失败", "通过"],
        ]) {
          const btn = page.getByRole("button", { name: option, exact: true });
          await btn.press("Enter");
          assert.equal(await btn.getAttribute("aria-pressed"), "true");
          assert.deepEqual(await predicted.allTextContents(), [
            "旧 · " + before,
            "新 · " + after,
          ]);
          assert.equal(
            await cells.count(),
            4,
            "predictions must not change recorded results",
          );
        }
        assert.equal(
          await page.evaluate(() => document.body.scrollWidth <= innerWidth),
          true,
        );
        await page.screenshot({
          path: path.resolve(process.argv[3], width + "-weak-zh.png"),
          fullPage: true,
        });
        await page.locator("#jump").click();
        assert.equal(
          await page.evaluate(() => document.activeElement.id),
          "review",
        );
        await page.locator("#lang").click();
        assert.match(
          await page.locator("#flags").innerText(),
          /False also passes/,
        );
        await page.screenshot({
          path: path.resolve(process.argv[3], width + "-weak.png"),
          fullPage: true,
        });
        await page
          .getByText("test_shop.Cart.test_last_item", { exact: true })
          .first()
          .click();
        assert.equal(await page.locator("#whatIf").isVisible(), false);
        await page.locator("#examples").click();
        await page.waitForURL("**/more.html?lang=en");
        assert.equal(await page.locator(".pick").count(), 944);
        assert.equal(await page.locator("#review").isVisible(), false);
        await page.locator("#examples").click();
        await page.waitForURL("**/index.html?lang=en");
        assert.match(await page.locator("h1").innerText(), /old test failed/);
      }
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
