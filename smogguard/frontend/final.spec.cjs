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
    path: "../artifacts/hybrid/dashboard.png",
    fullPage: true,
  });
  await page.getByRole("button", { name: "Forecast map", exact: true }).click();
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
    "Model performance",
    "Explainable AI",
    "Data explorer",
    "Forecast map",
  ]) {
    await page.getByRole("button", { name, exact: true }).click();
    await expect(page.locator(".panel").first()).toBeVisible();
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(900);
  await page.screenshot({
    path: "../artifacts/hybrid/mobile.png",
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
  await page.getByRole("button", { name: "Forecast map", exact: true }).click();
  const layer = page.getByLabel("District layer");
  await expect(layer).toHaveValue("pred");
  await page.waitForTimeout(1900);
  await page.screenshot({
    path: "../artifacts/hybrid/detailed.png",
    fullPage: true,
  });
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
    "E1",
    "E2",
    "E3",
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
  await page
    .getByRole("button", { name: "Show pooled station forecasts" })
    .click();
  await expect(
    page.getByText("Show measurements", { exact: true }),
  ).toBeVisible();
  await page.getByLabel("Issue date").selectOption("2026-12-10");
  await expect(layer.locator("option[value=cams]")).toBeDisabled();
  await page.getByText("Forecast · show observed").click();
  await page.getByRole("button", { name: "Decision support" }).click();
  await expect(page.getByText("District planning scenario")).toBeVisible();
  await page.getByRole("button", { name: "Model performance" }).click();
  await expect(
    page.getByText("District transfer · experimental"),
  ).toBeVisible();
  await page.getByRole("button", { name: "Data explorer" }).click();
  await expect(page.getByText(/47 additional locations/)).toBeVisible();
  expect(errors).toEqual([]);
});

test("public search, map and mobile", async ({ page }) => {
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("http://127.0.0.1:8000");
  await expect(page.locator(".reading")).toBeVisible();
  await expect(page.locator("main")).not.toContainText(/RMSE|MAE|SHAP|GPU/);
  if (
    (await page.getByRole("button", { name: "Today", exact: true }).count()) &&
    (await page.getByRole("button", { name: "Tomorrow", exact: true }).count())
  ) {
    await page.getByRole("button", { name: "Today", exact: true }).click();
    await expect(
      page.getByRole("button", { name: "Today", exact: true }),
    ).toHaveAttribute("aria-pressed", "true");
    await page.getByRole("button", { name: "Tomorrow", exact: true }).click();
  }
  await page.getByLabel("Search locations").fill("Barki");
  await page.locator(".suggestions button").first().click();
  await expect(page.locator("aside h2")).toHaveText("Barki");
  await page.getByLabel("Issue date").selectOption("2026-12-20");
  await expect(page.locator(".fine")).toContainText("2026-12-20");
  await page.getByLabel("Show whole district").click();
  await page.waitForTimeout(1200);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.reload();
  await expect(page.locator(".reading")).toBeVisible();
  await page.waitForTimeout(1400);
  await page.screenshot({
    path: "../artifacts/hybrid/overview-mobile.png",
    fullPage: true,
  });
  expect(
    await page.evaluate(() => document.body.scrollWidth <= window.innerWidth),
  ).toBeTruthy();
  await page.locator("canvas").click({ position: { x: 180, y: 224 } });
  await expect(page.locator("aside h2")).toHaveText("Selected area", {
    timeout: 3000,
  });
  expect(errors).toEqual([]);
});
