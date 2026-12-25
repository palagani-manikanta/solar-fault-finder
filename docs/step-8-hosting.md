# Step 8: put the app online

The app can now run on [Railway's free plan](https://docs.railway.com/pricing/free-plan). It needs no payment card and gives $5 of use each month.

## What had to change

Railway's free plan allows three services, and our app had four parts. It also puts a service to sleep when it is quiet, but our worker asked the database for new work every two seconds, which would have kept everything awake.

| Change | Why | Where |
| --- | --- | --- |
| The API can run the worker itself, with `WORKER_IN_API=true` | Three services instead of four | `WorkerInApi` in `backend/app/worker.py` |
| The worker starts when a file arrives, not every two seconds | Nothing runs while nobody visits | `backend/app/routes/systems.py` |
| No open database connections between requests | An open connection keeps the database awake | `backend/app/db.py` |
| The website tries again while the server wakes up | The first request after a sleep can fail | `web/lib/api.ts` |
| At most two password checks at once, not four | Each needs 64 MB, and a free service has 512 MB | `backend/app/security.py` |

On your own computer nothing changes: `docker compose up --build` still runs the worker as a separate program.

## Set it up

You need a [Railway](https://railway.com) account connected to GitHub. The button names below come from Railway's guides and may change.

1. **Project:** click **New Project**, then **Empty project**.
2. **Database:** click **New**, **Database**, **PostgreSQL**. Keep the name `Postgres`.
3. **API:** click **New**, **GitHub Repo** and choose `solar-fault-finder`. Rename the service to `api`. Open **Variables**, then **Raw Editor**, and paste:

   ```
   RAILWAY_DOCKERFILE_PATH=backend/Dockerfile
   DATABASE_URL=${{Postgres.DATABASE_URL}}
   WORKER_IN_API=true
   PORT=8000
   ```

4. **Website:** add the same GitHub repo again. Rename it to `web`. In **Settings**, set **Root Directory** to `/web`. In **Variables**, paste:

   ```
   API_URL=http://api.railway.internal:8000
   PORT=3000
   ```

5. Click **Deploy** and wait until all three are running.
6. **Address:** open `web`, then **Settings**, **Networking**, **Generate Domain**. Only `web` needs one, because the API and the database stay private.

`API_URL` is built into the website. If you change it, deploy `web` again.

After this, Railway deploys the new version each time a change reaches `main`.

## How we tested it

We ran the same three services on our own computer with Railway's limit of 512 MB each:

- all 8 browser tests pass;
- the database has no open connections while the app is idle;
- a new user can sign up after the API and database were stopped and started again;
- a file of nearly 10 MB, the largest allowed, is judged without running out of memory.

We have not yet run it on Railway itself.

## Good to know

- The first visit after a quiet spell is slower, and may need a refresh.
- If the $5 runs out, the site stops until the next month. We estimate about $3 a month even if it never slept.
- Anyone with the link can create an account.
