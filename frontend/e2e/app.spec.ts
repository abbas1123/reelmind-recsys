import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

// These tests check real user flows through the UI. They are NOT evidence that the ML is
// correct — that is verified separately by the backend pytest suite (unit + real_data).

const API = "http://127.0.0.1:8010/api";
const unique = (p: string) => `${p} ${Date.now().toString(36)}`;

async function createProfile(request: APIRequestContext, name: string, profile?: Record<string, unknown>): Promise<number> {
  const res = await request.post(`${API}/users`, { data: { display_name: name } });
  expect(res.ok()).toBeTruthy();
  const id = (await res.json()).id;
  if (profile) {
    const put = await request.put(`${API}/users/${id}/profile?complete=true`, { data: profile });
    expect(put.ok()).toBeTruthy();
  }
  return id;
}

async function useProfile(page: Page, id: number) {
  await page.addInitScript((pid) => localStorage.setItem("acrs.profileId", String(pid)), id);
}

async function firstCareer(request: APIRequestContext, word: string): Promise<string> {
  const options = await (await request.get(`${API}/meta/options`)).json();
  const hit = (options.careers as string[]).find((c) => c.toLowerCase().includes(word));
  expect(hit).toBeTruthy();
  return hit!.split("|")[0];
}

test("new student: onboarding -> dashboard with every section", async ({ page }) => {
  const name = unique("E2E Aysel");
  await page.goto("/");
  await page.getByTestId("new-profile-name").fill(name);
  await page.getByTestId("create-profile").click();
  await expect(page).toHaveURL(/\/onboarding$/);

  await page.getByTestId("ob-university").fill("Test University");
  await page.getByTestId("ob-department").selectOption("Computer Science");
  await page.getByTestId("ob-semester").selectOption("3");
  await page.getByTestId("ob-next").click();

  await page.getByTestId("ob-interests").fill("machine learning");
  await page.getByTestId("ob-interests").press("Enter");
  await page.getByTestId("ob-next").click();

  await page.getByTestId("ob-skill").fill("Python");
  await page.getByTestId("ob-skill").press("Enter");
  await page.getByTestId("ob-skills-want").fill("SQL");
  await page.getByTestId("ob-skills-want").press("Enter");
  await page.getByTestId("ob-next").click();

  await page.getByTestId("ob-careers").fill("data scientist");
  await page.getByRole("button", { name: /\+ Data Scientists/ }).click();
  await page.getByTestId("ob-next").click();
  await page.getByTestId("ob-finish").click();

  await expect(page).toHaveURL(/\/home$/);
  await expect(page.getByTestId("current-profile")).toHaveText(name);
  for (const t of ["ocw_course", "mooc_course", "book", "paper", "career", "technology", "skill"]) {
    await expect(page.getByTestId(`section-${t}`).getByTestId("resource-card").first()).toBeVisible();
  }
  // No official catalogue is bundled: the elective section must say so instead of inventing courses.
  const uni = await (await page.request.get(`${API}/university/status`)).json();
  if (uni.status === "awaiting_official_data") await expect(page.getByTestId("awaiting-official-data")).toBeVisible();
});

test("rejecting a recommendation removes it from the next ranking", async ({ page, request }) => {
  const id = await createProfile(request, unique("E2E Reject"), { department: "Mathematics", interests: ["probability", "statistics"] });
  await useProfile(page, id);
  await page.goto("/home");
  const books = page.getByTestId("section-book").getByTestId("resource-card");
  await expect(books.first()).toBeVisible();
  const title = await books.first().getByTestId("resource-title").innerText();
  await books.first().getByTestId("fb-rejected").click();
  await expect(page.getByTestId("section-book").getByText(title, { exact: true })).toHaveCount(0);
  await page.goto("/me");
  await expect(page.getByText(title, { exact: true })).toBeVisible();
});

test("careers: skill gap and roadmap", async ({ page, request }) => {
  const career = await firstCareer(request, "data scientist");
  const id = await createProfile(request, unique("E2E Career"), {
    department: "Data Science", skills_have: [{ name: "Python", level: 3 }], career_goals: [career], weekly_hours: 12, semester: 2,
  });
  await useProfile(page, id);
  await page.goto("/careers");
  await expect(page.getByTestId("skill-gap")).toContainText("Skill gap for");
  await expect(page.locator('[data-testid="gap-row"][data-have="true"]').first()).toBeVisible();
  await page.goto("/roadmap");
  await expect(page.getByTestId("roadmap").getByTestId("roadmap-entry").first()).toBeVisible();
  await expect(page.getByText(/course\(s\) per semester/)).toBeVisible();
});

test("explore: search, open a resource with provenance", async ({ page }) => {
  await page.goto("/explore?q=linear%20algebra&type=ocw_course");
  const card = page.getByTestId("resource-card").first();
  await expect(card).toBeVisible();
  await card.getByTestId("resource-title").click();
  await expect(page).toHaveURL(/\/resource\?id=/);
  await expect(page.getByTestId("provenance")).toContainText("CC BY-NC-SA");
  await expect(page.getByText("External learning material", { exact: true })).toBeVisible();
});

test("insights show the reports", async ({ page }) => {
  await page.goto("/insights");
  await expect(page.getByTestId("metrics-table")).toBeVisible();
  await page.getByTestId("tab-data").click();
  await expect(page.getByText("Resources by type")).toBeVisible();
  await page.getByTestId("tab-oulad").click();
  await expect(page.getByText("Fairness audit (test)")).toBeVisible();
});
