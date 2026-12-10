# Walkthrough: using the app, role by role

This follows one study from protocol to locked data, in the order the work
happens, switching account at each step. To install and start the app, see
the [README](../README.md#installation-and-running-locally). To start from a
ready-made study with every status already filled in, see
[demo-data.md](demo-data.md).

## The accounts

Locally every demo account uses the password `demo1234` (the `DEMO_PASSWORD`
setting). In development the login page lists them, and clicking one fills
in the form; a production build does not list them, and the hosted app's
password is set privately.

| Account | Organisation | Role | What they do here |
|---|---|---|---|
| `builder@phoenix.demo` | Phoenix Clinical (sponsor) | database builder | Uploads protocols, runs extraction, edits and decides fields |
| `dm@phoenix.demo` | Phoenix Clinical (sponsor) | data manager | Names the approver, locks the form, assigns sites, approves data, closes queries, adds results, locks the study |
| `cra@phoenix.demo` | Phoenix Clinical (sponsor) | monitor, Boston General only | Marks visits reviewed when that step is on, raises and closes queries |
| `auditor@phoenix.demo` | Phoenix Clinical (sponsor) | read only | Sees forms, totals, the dashboard and PDFs; changes nothing |
| `admin@phoenix.demo` | Phoenix Clinical (sponsor) | admin | Users, roles, delegation and the approval chain |
| `crc@bgh.demo` | Boston General (site) | site coordinator | Registers patients, enters and submits visits, answers queries |
| `entry@bgh.demo` | Boston General (site) | site data entry | Enters and submits visits, answers queries |
| `pi@bgh.demo` | Boston General (site) | investigator | Signs off visits, raises and answers queries |
| `crc@mrc.demo` | Mercy Hospital (site) | site coordinator | As at Boston General, for Mercy's patients only |
| `pi@mrc.demo` | Mercy Hospital (site) | investigator | As at Boston General, for Mercy's patients only |

The full permission matrix is in
[roles-and-permissions.md](roles-and-permissions.md). Words used on the
pages are explained under **Glossary: what the words mean**, linked from
every page.

## 1. Build the form (`builder@phoenix.demo`)

1. **Protocols.** Click **Load sample protocol**, or **Upload a protocol
   PDF**. The offline mock extractor only knows the sample; any other PDF
   needs a real model (see the README). `test_protocols/test_protocol6.pdf`
   (31 pages) is a good real one. A scanned PDF with no text is refused. The
   PDF itself is not kept: only its text is stored.
2. Click **Extract**. This opens the **Visits** page.
3. **Find visits.** One model call reads the protocol and proposes the visit
   list. It runs while you wait.
4. Correct the list: rename a visit, move it with the arrows, **Remove** it,
   or type a name and **Add** one. **Save list** keeps your changes; **ask the
   model again** starts over.
5. **Confirm and extract fields (N calls).** One model call per visit. On
   the hosted app this goes to the background worker: the button shows
   "Queued, waiting for the worker…", then "Extracting fields, N calls…".
   You can leave the page; the run carries on, and the Protocols list shows
   **Queued…** or **Extracting…** until it is done. Locally it runs inside the
   request. Either way the Review page opens when it finishes. Running the
   same protocol again costs nothing, because every model call is cached.
6. **Review.** Every field shows the protocol sentence it quotes.
   **Dropped by verification** lists the fields the quote check deleted
   because their quote is not in the protocol.
   - Tabs per visit, and **All visits** for every field at once. Filter by
     status (**Needs a decision**, **Flagged**, **Draft**, **Approved**,
     **Rejected**) or by where a suggestion came from.
   - **Edit** a field's name, type, unit, range, choices, **SDV** (the monitor
     checks this value against source) or **show only when** another answer,
     at this visit or another, has a given value. The quote cannot be edited.
   - **Approve**, **Flag** or **Reject**. A reason is needed to reject or to
     **Restore** a rejected field, and optional otherwise; it stays with the
     field. **Accept N library suggestions** approves fields flagged
     only because the protocol gave no unit or range and the CDASH library
     has one.
   - **+ Add field or visit** adds what the protocol reading missed. It is
     marked manual, because no quote check applies.
   - **Check against Phoenix's standards** compares the form with Phoenix's
     guidelines and library ([standards-check.md](standards-check.md)).
   - **Preview form (PDF)** and **Annotated (PDF)** show this draft as a site
     would print it, and with the data-management annotations.
   - **Save review** writes a new version. Versions are never overwritten,
     so the history is the audit trail.

   Until someone is named in the **Approver** card, any form builder can
   approve, reject or restore.

## 2. Lock the form and assign sites (`dm@phoenix.demo`)

1. **Review.** In the **Approver** card, name one person; from then on only
   they approve, reject or restore, and everyone else can still edit, flag,
   add fields and comment. When every field is approved or rejected,
   **Lock form**. A locked version is frozen.
2. **Sites.** Tick Boston General (and Mercy) under **Assigned sites**. An
   assigned site sees the study in its portal.
3. **Dashboard.** **Blank eCRF PDF** is the locked form as a paper form to
   print and fill in by hand. **Annotated eCRF PDF** is the same pages with
   each field's name, type, CDASH code and domain, unit, range and codelist
   printed in blue.

## 3. Enter data (`crc@bgh.demo`, or `entry@bgh.demo`)

1. **Studies**, then **Patients**. **Register patient** (the coordinator
   only), fill in the optional details, **Register**. The system assigns a
   code such as BGH-011, never a name.
2. **Enter data** on the patient's row. Values save as you go. A value out of
   range still saves, with a note that it will raise a query on submit; only
   a wrong format is refused. BMI, age and similar are calculated from the
   other answers and cannot be typed.
3. If a visit did not happen, mark its visit date **Not done** and give a
   reason. Skipped visits show on the Dashboard's **Page status**.
4. **Submit visit.** The confirmation lists the queries the edit checks will
   raise ([edit-checks.md](edit-checks.md)). Submitting again sends the
   values to the sponsor.
5. **Queries** shows what the sponsor has asked. Answer it there, and
   correct the value with a reason if it was wrong.

## 4. Clean and approve (`dm@phoenix.demo`)

1. **Queries** has tabs **my turn**, **open**, **answered**, **closed**,
   **cancelled** and **all**, and filters by site, visit, who raised it and
   check. **New query** raises one on a value, a visit, a patient or the
   study. **Close query** closes one; if the value did not change, it asks
   why. **Cancel query** withdraws one you raised.
2. **Data review.** Tick the values and **Approve selected**. An open query
   on a value blocks its approval.

Optional: to require monitor review, sign in as `admin@phoenix.demo`, open
**Admin**, **Approval chain**, and tick **Monitor review required** for the
protocol. Then, as `cra@phoenix.demo`, **Data review** shows **Visits waiting
for monitor review**, each with a **Mark … reviewed** button. The monitor
sees only Boston General's data.

## 5. Sign off (`pi@bgh.demo`)

1. **Notifications** shows **Sign-off needed** when a visit is fully
   approved.
2. Open the patient's visit. It is read only, because an investigator
   reviews rather than enters data, unless an admin has delegated data
   entry to them.
3. **Sign off this visit**, enter your password again, **Sign**. The page
   shows who signed and when. If a value changes afterwards, the visit shows
   **Needs re-sign**.

## 6. Lock the study (`dm@phoenix.demo`)

**Data review** lists whatever still blocks **Lock study**: open queries,
values not approved, visits not signed. Once the list is clear, lock the
study. No data on it can change after that.

## 7. Statistics (`dm@phoenix.demo`)

1. **Dashboard**, **Results**. On a study with no data, **Seed 20 synthetic
   subjects**, then approve their values on **Data review**.
2. **Add result**: pick a **Field**, a **Calculation** (only those that fit
   the field are offered) and the visits, such as Systolic Blood Pressure,
   change from Day 1 to Week 12. A choice or yes/no field gets a frequency
   table instead.
3. Each card shows **This website** next to **Checked again**, the same
   number worked out by separate code, with **PASS**, **FAIL** or **not
   available**. There is no free-text query: only the approved calculations
   in [sap-mapping.md](sap-mapping.md) exist.
4. **Traceability matrix** links each result to its form, fields and visits,
   with **Download PDF**.

The Dashboard's other tabs: **Queries 360** shows where queries stand, by
week and site; **Page status** shows how far each subject has got, per
site.

## Other roles and pages

- **`auditor@phoenix.demo`** sees the protocols, the Review page read only,
  the Dashboard and the PDFs, but not individual values.
- **`admin@phoenix.demo`**, **Admin**: **Users** (**New user**, **Edit**,
  **Reset password**, **Deactivate**), the **Access log**, and the **Approval
  chain** switches (**Monitor review required**, **Investigator sign-off
  required**) per protocol. Editing an investigator offers **Delegated to
  enter data**, which lets them enter and submit values as well as sign.
- **Mercy** (`crc@mrc.demo`, `pi@mrc.demo`) sees only Mercy's patients, never
  Boston General's.
- **Data listing** shows one form's values across subjects, with **Export
  CSV**. Each subject has a **Casebook** PDF of everything on file.
- **Change password** sits under your name, beside **Sign out**. Changing
  it signs out your other sessions.

Site staff have a short completion guide in
[ecrf-completion-guidelines.md](ecrf-completion-guidelines.md).

## If something goes wrong

- **502 "extraction failed"**: the model call failed. Check the key and the
  model name against the provider's model list.
- **413 or a rate-limit error on Find visits**: the first call sends the
  whole protocol, so free tiers with small per-minute limits cannot read a
  long one. Use a paid key or a short protocol (`test_protocol2.pdf`, 6
  pages). A 413 on upload means the PDF is over `MAX_UPLOAD_MB` (50 MB by
  default).
- **"Last run failed"** on the Protocols list: hover over it for the reason.
  The extraction ran on the worker and the error is stored with the job.
