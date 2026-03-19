# DocuSign Integration — Module 2

Built as part of the Phoenix Clinical platform to automate the regulatory document signing process for clinical trial sites.

## What it does

When a site is invited into a study, the sponsor needs to collect signed regulatory documents from the site. This integration handles that entire process — the sponsor uploads the documents, DocuSign emails the site to sign, and once signed the documents are automatically saved and the site profile updates to show completion.

## The flow

1. Sponsor uploads a document through the web interface
2. Sponsor sends it to the site for signature
3. Site receives an email from DocuSign with a signing link
4. Site signs the document
5. Signed PDF is automatically saved to the Trial Master File with a standard naming convention
6. Site profile page shows a green checkmark when all documents are complete

---

## First time setup

Follow these steps if you are running this for the first time.

### Step 1 — Create a free DocuSign developer account

Go to [developers.docusign.com](https://developers.docusign.com) and click **Create a Free Account**. Fill in your details — no credit card needed. This gives you a sandbox environment for testing.

### Step 2 — Get your API credentials

1. Log into [admindemo.docusign.com](https://admindemo.docusign.com)
2. Click **Settings** in the left menu
3. Click **Apps and Keys**
4. At the top of the page, copy your **API Account ID** and **User ID** — save these somewhere
5. Click **Add App and Integration Key**, name it anything (e.g. `phoenix-demo`), click Create
6. Copy the **Integration Key** that appears

### Step 3 — Generate your RSA key pair

1. Still on the Apps and Keys page, click **Actions → Edit** on your app
2. Scroll down to **Authentication**
3. Click **Generate RSA Keypair**
4. A popup shows two keys — copy the entire **Private Key** (starts with `-----BEGIN RSA PRIVATE KEY-----`)
5. Create a file called `private.key` in the root of the project and paste the private key in

### Step 4 — Create your environment file

Create a file called `.env.local` in the root of the project and add your credentials:

```
DOCUSIGN_INTEGRATION_KEY=paste-your-integration-key-here
DOCUSIGN_USER_ID=paste-your-user-id-here
DOCUSIGN_ACCOUNT_ID=paste-your-account-id-here
```

> Both `private.key` and `.env.local` are in `.gitignore` and will never be pushed to GitHub.

### Step 5 — Grant consent (one time only)

Copy this URL, replace `YOUR_INTEGRATION_KEY` with your actual key, and paste it in your browser:

```
https://account-d.docusign.com/oauth/auth?response_type=code&scope=signature%20impersonation&client_id=YOUR_INTEGRATION_KEY&redirect_uri=https://example.com
```

Click **Accept** when it asks for permission. It will redirect to example.com — that is expected, just close the tab. You only need to do this once.

### Step 6 — Install dependencies

```bash
npm install
```

### Step 7 — Set up ngrok

DocuSign needs a public URL to send webhook events to your local machine. ngrok creates that tunnel.

```bash
npx ngrok config add-authtoken YOUR_NGROK_TOKEN
```

Get your token from [dashboard.ngrok.com/get-started/your-authtoken](https://dashboard.ngrok.com/get-started/your-authtoken) after creating a free ngrok account.

### Step 8 — Register the webhook in DocuSign

1. Go to [admindemo.docusign.com](https://admindemo.docusign.com) → **Settings → Connect → Add Configuration → Custom**
2. Start ngrok first: `npx ngrok http 3000` — copy the `https://` URL it gives you
3. Set the webhook URL to: `https://YOUR-NGROK-URL.ngrok-free.app/api/docusign/webhook`
4. Check these events: **Envelope Sent**, **Envelope Signed/Completed**, **Recipient Signed/Completed**
5. Click **Save**

---

## How to run

Every time you want to run the project, open two terminal tabs.

**Terminal 1**
```bash
npx ngrok http 3000
```

**Terminal 2**
```bash
npm run dev
```

Then open `http://localhost:3000` in the browser.

> If ngrok gives you a different URL than last time, go to DocuSign Connect and update the webhook URL.

---

## Using the interface

The homepage has three tabs:

**Upload** — pick a PDF, choose the document type, upload it to the study. You'll get a document ID back.

**Send** — enter the document ID, add the signer's name and email, click send. The signer gets an email from DocuSign.

**Site Profile** — shows the current status of all documents and whether Module 2 is complete.

---

## Resetting test data

```bash
node -e "const db = require('better-sqlite3')('demo.db'); db.prepare('DELETE FROM documents').run(); db.prepare('UPDATE sites SET module2_status = ?').run('pending'); console.log('Cleared');"
```

---

## Notes

- Currently running on DocuSign sandbox (demo environment)
- Database is SQLite for now, can be swapped out later
- Each person on the team needs their own DocuSign sandbox account and credentials