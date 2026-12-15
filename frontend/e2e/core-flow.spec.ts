import { expect, test } from "@playwright/test";

test("user can register, create a guild, send a message, and persist across reload", async ({ page }) => {
  const unique = Date.now();
  const email = `e2e_${unique}@example.kz`;
  const username = `e2euser_${unique}`;
  let guildListRequests = 0;
  let nativeDialogOpened = false;

  page.on("dialog", (dialog) => {
    nativeDialogOpened = true;
    void dialog.dismiss();
  });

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

  await page.getByRole("button", { name: "Create Server" }).click();
  let createServerDialog = page.getByRole("dialog", { name: "Create a server" });
  await expect(createServerDialog).toBeVisible();
  await createServerDialog.getByLabel("Server name").press("Escape");
  await expect(createServerDialog).toBeHidden();
  await expect(page.getByRole("button", { name: "Create Server" })).toBeFocused();
  await page.getByRole("button", { name: "Create Server" }).click();
  createServerDialog = page.getByRole("dialog", { name: "Create a server" });
  await createServerDialog.getByLabel("Server name").fill("  ");
  await expect(createServerDialog.getByRole("button", { name: "Create server" })).toBeDisabled();
  await createServerDialog.getByLabel("Server name").fill("E2E Squad");
  await createServerDialog.getByRole("button", { name: "Create server" }).click();

  // Default #general text channel should become active
  await expect(page.getByRole("heading", { name: "general" })).toBeVisible({ timeout: 15_000 });
  expect(guildListRequests).toBe(1);

  await page.getByRole("button", { name: "Server Settings" }).click();
  const serverSettings = page.getByRole("dialog", { name: "Server settings" });
  const joinPassword = serverSettings.getByRole("textbox", { name: /join password/i });
  await expect(joinPassword).toBeDisabled();
  await serverSettings.getByRole("checkbox", { name: "Public server" }).uncheck();
  await expect(joinPassword).toBeEnabled();
  await joinPassword.fill("private-server-password");
  await serverSettings.getByRole("button", { name: "Save settings" }).click();
  await expect(joinPassword).toHaveValue("");
  await serverSettings.getByRole("checkbox", { name: "Public server" }).check();
  await expect(joinPassword).toBeDisabled();
  await serverSettings.getByRole("button", { name: "Save settings" }).click();
  await serverSettings.getByRole("button", { name: "Close server settings" }).click();

  // Send a message
  const msgText = `Hello from Playwright E2E ${unique}`;
  await page.getByRole("textbox", { name: "Message" }).fill(msgText);
  await page.getByRole("button", { name: "Send message" }).click();
  await expect(page.getByRole("log", { name: "Messages" })).toContainText(msgText, { timeout: 10_000 });

  // Reload page and verify session + message persist
  await page.reload();
  await expect(page.getByRole("log", { name: "Messages" })).toContainText(msgText, { timeout: 15_000 });

  await page.getByRole("button", { name: "Create Channel" }).click();
  const createChannelDialog = page.getByRole("dialog", { name: "Create a channel" });
  await expect(createChannelDialog).toBeVisible();
  await createChannelDialog.getByLabel("Channel name").fill("e2e-room");
  await createChannelDialog.getByRole("button", { name: "Create channel" }).click();
  await expect(page.getByRole("heading", { name: "e2e-room" })).toBeVisible({ timeout: 15_000 });
  expect(nativeDialogOpened).toBe(false);
});

test("user can join a guild using the app invite dialog", async ({ page }) => {
  const unique = Date.now();
  const ownerName = `inviteowner_${unique}`;
  let nativeDialogOpened = false;
  page.on("dialog", (dialog) => {
    nativeDialogOpened = true;
    void dialog.dismiss();
  });

  await page.goto("/");
  await page.getByRole("button", { name: /Need an account\? Register/i }).click();
  await page.getByLabel("Email").fill(`inviteowner_${unique}@example.kz`);
  await page.getByLabel("Username").fill(ownerName);
  await page.getByLabel("Password").fill("supersecretpassword");
  await page.getByRole("button", { name: "Create Account" }).click();
  await expect(page.getByText(ownerName, { exact: true })).toBeVisible({ timeout: 15_000 });

  await page.getByRole("button", { name: "Create Server" }).click();
  const createServerDialog = page.getByRole("dialog", { name: "Create a server" });
  await createServerDialog.getByLabel("Server name").fill(`Invite Guild ${unique}`);
  await createServerDialog.getByRole("button", { name: "Create server" }).click();
  await page.getByRole("button", { name: "Create Invite" }).click();
  const inviteCode = await page.locator("span.select-all").innerText();
  expect(inviteCode).not.toBe("");

  await page.getByRole("button", { name: "Join by Invite Code" }).click();
  const joinDialog = page.getByRole("dialog", { name: "Join a server" });
  await expect(joinDialog).toBeVisible();
  await expect(joinDialog.getByRole("button", { name: "Join server" })).toBeDisabled();
  await joinDialog.getByLabel("Invite code").fill(inviteCode);
  await joinDialog.getByRole("button", { name: "Join server" }).click();
  await expect(joinDialog).toBeHidden();
  await expect(page.getByRole("button", { name: `Invite Guild ${unique}` })).toBeVisible({ timeout: 15_000 });
  expect(nativeDialogOpened).toBe(false);
});

test("user can update account identity and mention a person found by username", async ({ browser, page }) => {
  const unique = Date.now();
  const ownerUsername = `identity_${unique}`;
  const otherUsername = `lookup_${unique}`;

  await page.goto("/");
  await page.getByRole("button", { name: /Need an account\? Register/i }).click();
  await page.getByLabel("Email").fill(`identity_${unique}@example.kz`);
  await page.getByLabel("Username").fill(ownerUsername);
  await page.getByLabel("Password").fill("supersecretpassword");
  await page.getByRole("button", { name: "Create Account" }).click();
  await expect(page.getByText(`@${ownerUsername}`, { exact: true })).toBeVisible({ timeout: 15_000 });

  const otherContext = await browser.newContext();
  const otherPage = await otherContext.newPage();
  await otherPage.goto("/");
  await otherPage.getByRole("button", { name: /Need an account\? Register/i }).click();
  await otherPage.getByLabel("Email").fill(`lookup_${unique}@example.kz`);
  await otherPage.getByLabel("Username").fill(otherUsername);
  await otherPage.getByLabel("Password").fill("supersecretpassword");
  await otherPage.getByRole("button", { name: "Create Account" }).click();
  await expect(otherPage.getByText(`@${otherUsername}`, { exact: true })).toBeVisible({ timeout: 15_000 });

  await page.getByRole("button", { name: "Account Settings" }).click({ timeout: 10_000 });
  const accountDialog = page.getByRole("dialog", { name: "Account settings" });
  await expect(accountDialog).toBeVisible({ timeout: 10_000 });
  await accountDialog.getByLabel("Display name").fill("Updated identity");
  await accountDialog.getByRole("button", { name: "Save account" }).click({ timeout: 10_000 });
  await expect(page.getByText("Updated identity", { exact: true })).toBeVisible({ timeout: 10_000 });
  await accountDialog.getByRole("button", { name: "Close account settings" }).click();
  await expect(accountDialog).toBeHidden();

  await page.getByRole("button", { name: "Find People" }).click({ timeout: 10_000 });
  const searchDialog = page.getByRole("dialog", { name: "Find people" });
  await expect(searchDialog).toBeVisible({ timeout: 10_000 });
  await searchDialog.getByLabel("Search people by username").fill(`@${otherUsername.slice(0, 8)}`);
  const otherPerson = searchDialog.getByRole("button", { name: new RegExp(`@${otherUsername}`) });
  await expect(otherPerson).toBeVisible({ timeout: 10_000 });
  await otherPerson.click();
  await expect(searchDialog).toBeHidden();
  await expect(page.getByRole("textbox", { name: "Message" })).toHaveValue(new RegExp(`@${otherUsername} `));

  await otherContext.close();
});
