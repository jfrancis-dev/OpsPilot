// Run on the isolated Compose test instance with playwright-cli run-code --filename.
async page => {
  const intake = async () => {
    await page.getByRole("radio", {name: /^Search errors/}).check();
    await page.getByRole("button", {name: "Start investigation"}).click();
    await page.getByRole("heading", {name: "Operator decision"}).waitFor();
  };
  await intake();
  const firstRun = page.url();
  await page.locator(".cause").getByRole("button", {name: "src-rel001"}).click();
  await page.locator("#evidence-record").getByText("search-4.8", {exact: true}).waitFor();
  await page.getByText("get_recent_deployments", {exact: true}).waitFor();
  await page.getByLabel("Local operator token").fill("incorrect-synthetic-token");
  await page.getByRole("button", {name: "Approve rollback"}).click();
  await page.getByRole("alert").filter({hasText: "Local operator authorization required."}).waitFor();
  await page.getByLabel("Local operator token").fill("session-three-synthetic");
  await page.getByRole("button", {name: "Approve rollback"}).click();
  await page.getByText(/^Rolled back search-4.8/).waitFor();
  await page.reload();
  await page.getByText(/^Rolled back search-4.8/).waitFor();
  await page.getByRole("button", {name: /New investigation/}).click();
  await intake();
  await page.getByLabel("Local operator token").fill("session-three-synthetic");
  await page.getByRole("button", {name: "Reject", exact: true}).click();
  await page.getByText(/^Rollback rejected/).waitFor();
  await page.getByRole("navigation").getByRole("button").nth(1).click();
  await page.getByText(/^Rolled back search-4.8/).waitFor();
  if (page.url() !== firstRun) throw new Error("History did not reopen the approved investigation");
  return "browser review passed";
}
