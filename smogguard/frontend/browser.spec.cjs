const { test, expect } = require("@playwright/test");
test.use({ channel: "chrome", viewport: { width: 1440, height: 960 } });
test("forecast, map, scenario and explorer", async ({ page }) => {
  let errors = [];
  page.on("pageerror", (e) => {
    errors.push(e.message);
    console.log(e.message);
  });
  page.on("console", (m) => {
    if (m.type() === "error") {
      errors.push(m.text());
      console.log(m.text());
    }
  });
  await page.goto("http://127.0.0.1:8000/");
  await expect(page.locator("h1")).toHaveText("Air quality forecast");
  await page.waitForTimeout(3000);
  await page.screenshot({
    path: "../artifacts/district/dashboard.png",
    fullPage: true,
  });
  await expect(page.locator(".pin")).toHaveCount(5);
  await page.getByLabel("Issue date").selectOption("2026-09-05");
  await expect(page.locator(".stationbar button")).toHaveCount(4);
  await page.locator(".stationbar button").last().click();
  await page.getByLabel("Facilities").check();
  await page.getByText("Review priorities").click();
  await expect(page.locator("input[type=range]")).toHaveCount(4);
  await page.locator("input[type=range]").first().fill("80");
  await expect(page.locator(".slider b").first()).toHaveText("57.1%");
  await page.getByText("Reset").click();
  for (let name of [
    "Performance",
    "Explanations",
    "Data explorer",
    "Forecast",
  ]) {
    await page.getByRole("button", { name, exact: true }).click();
    await expect(page.locator(".panel").first()).toBeVisible();
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(900);
  await page.screenshot({
    path: "../artifacts/district/mobile.png",
    fullPage: true,
  });
  expect(
    await page.evaluate(() => document.body.scrollWidth <= window.innerWidth),
  ).toBeTruthy();
  expect(errors).toEqual([]);
});
test("district map layers, feature inspection and date fallback", async ({
  page,
}) => {
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (e) => {
    if (e.type() === "error") errors.push(e.text());
  });
  await page.goto("http://127.0.0.1:8000");
  const layer = page.getByLabel("District layer");
  await expect(layer).toHaveValue("pred");
  await page.waitForTimeout(1900);
  const canvas = page.locator(".maplibregl-canvas");
  const size = await canvas.boundingBox();
  const inspect = async (label) => {
    await canvas.click({
      position: { x: size.width * 0.54, y: size.height * 0.63 },
    });
    await expect(page.locator(".cellinfo")).toContainText(label);
    await page.locator(".maplibregl-popup-close-button").click();
  };
  await inspect("Experimental estimate");
  await page.getByLabel("Layer opacity").fill("42");
  for (const name of [
    "uncertainty",
    "status",
    "priority",
    "coverage",
    "cams",
  ]) {
    await layer.selectOption(name);
    await page.waitForTimeout(420);
    if (name === "coverage") await inspect("D−5");
    if (name === "cams") await inspect("CAMS Global");
  }
  await page.getByLabel("Issue date").selectOption("2026-12-10");
  await expect(layer.locator("option[value=cams]")).toBeDisabled();
  await page.getByText("Forecast · show observed").click();
  await page.getByRole("button", { name: "Decisions" }).click();
  await expect(page.getByText("District planning scenario")).toBeVisible();
  await page.getByRole("button", { name: "Performance" }).click();
  await expect(
    page.getByText("District transfer · experimental"),
  ).toBeVisible();
  await page.getByRole("button", { name: "Data explorer" }).click();
  await expect(page.getByText(/47 additional locations/)).toBeVisible();
  expect(errors).toEqual([]);
});
