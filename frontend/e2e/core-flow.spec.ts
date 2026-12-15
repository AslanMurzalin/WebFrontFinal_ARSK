import { expect, test } from "@playwright/test";

test("user can register, create a guild, send a message, and persist across reload", async ({ page }) => {
  const unique = Date.now();
  const email = `e2e_${unique}@example.kz`;
  const username = `e2euser_${unique}`;
  let guildListRequests = 0;

  page.on("request", (request) => {
    const url = new URL(request.url());
    if (request.method() === "GET" && url.pathname === "/api/v1/guilds") {
      guildListRequests += 1;
    }
  });

  await page.goto("/");

  // Switch to registration mode
  await page.getByRole("button", { name: /Need an account\? Register/i }).click();
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Password").fill("supersecretpassword");
  await page.getByRole("button", { name: "Create Account" }).click();

  // Verify logged in and WebSocket connects
  await expect(page.getByText(username, { exact: true })).toBeVisible({ timeout: 15_000 });
  await expect(page.getByRole("status")).toContainText("Connected", { timeout: 15_000 });

  // Create a guild via prompt dialog
  page.once("dialog", async (dialog) => {
    await dialog.accept("E2E Squad");
  });
  await page.getByRole("button", { name: "Create Server" }).click();

  // Default #general text channel should become active
  await expect(page.getByRole("heading", { name: "general" })).toBeVisible({ timeout: 15_000 });
  expect(guildListRequests).toBe(1);

  // Send a message
  const msgText = `Hello from Playwright E2E ${unique}`;
  await page.getByRole("textbox", { name: "Message" }).fill(msgText);
  await page.getByRole("button", { name: "Send message" }).click();
  await expect(page.getByRole("log", { name: "Messages" })).toContainText(msgText, { timeout: 10_000 });

  // Reload page and verify session + message persist
  await page.reload();
  await expect(page.getByRole("log", { name: "Messages" })).toContainText(msgText, { timeout: 15_000 });
});
