# Step 4: the website

**The tool now works from start to finish in a browser.** You sign in, add a solar system, upload readings and see a verdict for each day.

![Results for the example file: 16 of 31 sunny days look faulty](images/results.png)

## Try it

You need [Docker](https://docs.docker.com/get-docker/).

```bash
cp .env.example .env             # then change the password inside
docker compose up --build
```

Open <http://localhost:3000>, create an account, add a system and press **Try the example**. The example is a real roof that researchers shaded on purpose. All 16 days with staged shade come out as faults, and no other day does.

## The pages

| Page | What it does | Where |
| --- | --- | --- |
| Front page | Explains the tool, sign in or create an account | `web/app/page.tsx` |
| Your solar systems | Lists systems and adds new ones | `web/app/systems/page.tsx` |
| One system | Uploads a file, lists earlier results, deletes the system | `web/app/systems/[id]/page.tsx` |
| Result | Shows the verdict for each day | `web/app/analyses/[id]/page.tsx` |

## Choices we made, and why

- **A drop at the same time every day is pointed out.** That pattern often means shade, so the page suggests when to go and look. It needs at least 5 fault days.
- **The main finding is the title.** "16 of 31 sunny days look faulty" is what a person wants first. Details come after it.
- **Symptoms, not causes.** Step 2 showed that the cause cannot be named reliably on a new site. So the page gives the symptom and lists what could cause it.
- **"Cannot tell" gets its own count.** Hiding uncertain days would make the tool look surer than it is.
- **Days without readings stay as gaps** in the chart, so missing data is not mistaken for healthy days.
- **Colour is never the only signal.** Each verdict has an icon and a word. The chart works with the arrow keys, and the table holds the same numbers.

## What we used, and why

| Part | What it does here | Why we need it |
| --- | --- | --- |
| Next.js and React | Build the pages | The most common choice in industry, with routing and fast builds included |
| TypeScript | Checks that the code uses the right kind of data | Catches mistakes before anyone opens the page |
| Plain CSS | Colours and layout, light and dark | The site is small, so a styling library would add more than it saves |
| Vitest | Tests small pieces, such as the title wording | Runs in under a second |
| Playwright | Uses the whole app in a real browser, at desktop and phone size | Proves that the parts work together |

**Why the browser only talks to the website.** The website passes `/api` requests on to the API. With one address, the sign-in cookie stays private to this site and needs no extra cross-site rules.

## How to test it

```bash
cd web
npm ci
npm run lint && npm run typecheck && npm test
npx playwright install chromium  # first time only
npm run e2e                      # needs the app running
```

GitHub runs all of these on every change.

## Limits

- It needs sunlight readings in the file. Many homes have no sensor. We tried sunlight from a weather service, but it was [not accurate enough](step-7-sunlight-lookup.md).
- It runs on your own computer. It is not on the public internet yet.
- There is no password reset, because that needs an email service.
