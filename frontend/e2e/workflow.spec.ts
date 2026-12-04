import { expect, test } from "@playwright/test";

test("create a base, upload, ask, inspect and verify citation deletion", async ({
  page,
}) => {
  test.setTimeout(65_000);
  await page.goto("/");
  await page.getByRole("button", { name: "New knowledge base" }).click();
  await page
    .getByLabel("Name", { exact: true })
    .fill(`Northwind test ${Date.now()}`);
  await page.getByRole("button", { name: "Save knowledge base" }).click();
  await page.getByLabel("Upload documents").setInputFiles({
    name: "policy.txt",
    mimeType: "text/plain",
    buffer: Buffer.from(
      "Northwind Lantern full-time employees receive 18 days of annual leave.",
    ),
  });
  await expect(page.getByText("indexed · 1 chunks")).toBeVisible({
    timeout: 35_000,
  });
  await page.getByRole("button", { name: "Document chat" }).click();
  await page
    .getByRole("textbox", { name: "Question", exact: true })
    .fill("How many annual leave days do full-time employees receive?");
  await page.getByRole("button", { name: "Send question" }).click();
  await expect(page.getByText(/Simulated excerpt.*18 days/)).toBeVisible();
  await page.getByRole("button", { name: "[S1]", exact: true }).click();
  await expect(page.getByText("Citation valid")).toBeVisible();
  await page.getByRole("button", { name: "Execution", exact: true }).click();
  await expect(page.getByText("semantic cosine")).toBeVisible();
  if (process.env.DOCUCHAT_SCREENSHOT) {
    await page.screenshot({ path: process.env.DOCUCHAT_SCREENSHOT });
  }
  await page.getByRole("button", { name: "Documents 1", exact: true }).click();
  page.once("dialog", (dialog) => dialog.accept());
  await page
    .locator(".document")
    .getByRole("button", { name: "Delete" })
    .click();
  await expect(page.locator(".document")).toHaveCount(0);
  await page.getByRole("button", { name: "Document chat" }).click();
  await page.getByRole("button", { name: "[S1]", exact: true }).click();
  await expect(page.getByText("Citation unavailable")).toBeVisible();
});
