# LKYGBPC tracker

Public page: https://eversinceiwasagit.github.io/lkygbpc-tracker/

Shows funds raised, participants, and days left to the application deadline (31 Mar 2027, SGT).
Every day at 09:00 SGT a GitHub Action runs `scrape.py`, which updates `data.json`.
If a source fails or isn't set up yet, its old number stays.

- **Funds:** Power Automate emails the total from the confidential Excel file to a dedicated Gmail inbox. The job reads the latest email. Only the total ever leaves the company.
- **Participants:** the job logs into the Agorize organiser dashboard (not set up yet).
- **Manual fix:** edit `data.json` on GitHub.

## Setup: funds

### 1. Gmail inbox (one-time)
1. Create a new Gmail account just for this job, e.g. `lkygbpc.tracker@gmail.com`.
2. Turn on 2-Step Verification: Google Account → Security.
3. Create an app password: Google Account → Security → App passwords. Copy the 16 characters.

### 2. Excel file (one-time)
Power Automate can only read Excel **tables**, not single cells. In the file:
1. Somewhere out of the way (or on a new sheet), type `Funds` in a cell and a formula for the total in the cell below it, e.g. `=SUM(Donations!C:C)`.
2. Select those two cells → Insert → Table → tick "My table has headers".
3. Table Design → Table Name: `FundsTotal`.

### 3. Power Automate flow (one-time)
make.powerautomate.com → Create → **Scheduled cloud flow** → every 1 day, at 08:00, time zone Singapore.
1. **Excel Online (Business) → List rows present in a table**: pick the site, file, and table `FundsTotal`.
2. **Office 365 Outlook → Send an email (V2)**:
   - To: the Gmail address
   - Subject: `LKYGBPC funds: ` followed by this expression (Expression tab):
     `first(body('List_rows_present_in_a_table')?['value'])?['Funds']`
   - Body: anything, e.g. `automated`
3. Save → Test → Manually. Check that the email arrives in Gmail with a subject like `LKYGBPC funds: 45000`.
   If it lands in Spam, open it and click "Not spam". If it never arrives, your company may block external email, so ask IT to allow this one address.

### 4. GitHub (one-time)
Repo → Settings → Secrets and variables → Actions:
- Secrets: `MAIL_USER` = the Gmail address, `MAIL_APP_PASSWORD` = the app password
- Variables: `MAIL_FROM` = the work email address the flow sends from

Then Actions → daily update → Run workflow. A green tick means the page shows the new total.

## Setup: participants (later)
Once there's an Agorize organiser login, add secrets `AGORISE_EMAIL`, `AGORISE_PASSWORD` and
variables `AGORISE_LOGIN_URL`, `AGORISE_COUNT_URL`, `AGORISE_COUNT_SELECTOR`. The last three are worked out from the dashboard page.
