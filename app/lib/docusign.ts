/**
 * DocuSign eSignature Integration
 * --------------------------------
 * Ported from phoenix-demo/docusign.js → Next.js App Router (TypeScript)
 *
 * Handles:
 *  - JWT authentication (grant type: urn:ietf:params:oauth:grant-type:jwt-bearer)
 *  - Envelope creation & sending
 *  - Downloading signed (completed) documents
 *
 * Required env vars:
 *   DOCUSIGN_INTEGRATION_KEY
 *   DOCUSIGN_USER_ID
 *   DOCUSIGN_ACCOUNT_ID
 *   DOCUSIGN_PRIVATE_KEY  (PEM string, newlines can be literal or escaped \\n)
 */

import docusign from 'docusign-esign';
import fs from 'fs';
import path from 'path';

// ── Helpers ──────────────────────────────────────────────────────────────────

function getPrivateKey(): Buffer {
  // Option 1: key provided as env var (preferred in production)
  if (process.env.DOCUSIGN_PRIVATE_KEY) {
    const raw = process.env.DOCUSIGN_PRIVATE_KEY.replace(/\\n/g, '\n');
    return Buffer.from(raw);
  }
  // Option 2: fall back to file in project root
  const keyPath = path.resolve(process.cwd(), 'private.key');
  if (fs.existsSync(keyPath)) {
    return fs.readFileSync(keyPath);
  }
  throw new Error(
    'No DocuSign private key found. Set DOCUSIGN_PRIVATE_KEY env var or place private.key in project root.',
  );
}

// ── Token ────────────────────────────────────────────────────────────────────

export async function getAccessToken(): Promise<string> {
  const client = new docusign.ApiClient();
  client.setBasePath('https://demo.docusign.net/restapi');
  client.setOAuthBasePath('account-d.docusign.com');

  const privateKey = getPrivateKey();

  const response = await client.requestJWTUserToken(
    process.env.DOCUSIGN_INTEGRATION_KEY!,
    process.env.DOCUSIGN_USER_ID!,
    ['signature', 'impersonation'],
    privateKey,
    3600, // 1-hour token
  );

  return response.body.access_token;
}

function buildClient(token: string): docusign.ApiClient {
  const client = new docusign.ApiClient();
  client.setBasePath('https://demo.docusign.net/restapi');
  client.addDefaultHeader('Authorization', `Bearer ${token}`);
  return client;
}

// ── Send Envelope ────────────────────────────────────────────────────────────

export interface Signer {
  name: string;
  email: string;
  routingOrder?: number;
}

export interface SendEnvelopeParams {
  filePath: string;
  fileName: string;
  signers: Signer[];
  subject?: string;
}

export async function sendEnvelope({
  filePath,
  fileName,
  signers,
  subject,
}: SendEnvelopeParams) {
  const token = await getAccessToken();
  const client = buildClient(token);

  const fileBytes = fs.readFileSync(filePath);
  const fileB64 = Buffer.from(fileBytes).toString('base64');

  const envelope = new docusign.EnvelopeDefinition();
  envelope.emailSubject = subject || 'Please sign this document';

  envelope.documents = [
    docusign.Document.constructFromObject({
      documentBase64: fileB64,
      name: fileName,
      fileExtension: 'pdf',
      documentId: '1',
    }),
  ];

  envelope.recipients = {
    signers: signers.map((signer, index) =>
      docusign.Signer.constructFromObject({
        email: signer.email,
        name: signer.name,
        recipientId: String(index + 1),
        routingOrder: String(signer.routingOrder || index + 1),
        tabs: {
          signHereTabs: [
            docusign.SignHere.constructFromObject({
              documentId: '1',
              pageNumber: '1',
              xPosition: '100',
              yPosition: String(600 - index * 100),
            }),
          ],
        },
      }),
    ),
  };

  envelope.status = 'sent';

  const api = new docusign.EnvelopesApi(client);
  return api.createEnvelope(process.env.DOCUSIGN_ACCOUNT_ID!, {
    envelopeDefinition: envelope,
  });
}

// ── Download Signed Document ─────────────────────────────────────────────────

export async function downloadSigned(envelopeId: string) {
  const token = await getAccessToken();
  const client = buildClient(token);
  const api = new docusign.EnvelopesApi(client);
  return api.getDocument(process.env.DOCUSIGN_ACCOUNT_ID!, envelopeId, 'combined');
}

// ── Check Envelope Status ────────────────────────────────────────────────────

export async function getEnvelopeStatus(envelopeId: string) {
  const token = await getAccessToken();
  const client = buildClient(token);
  const api = new docusign.EnvelopesApi(client);
  const envelope = await api.getEnvelope(process.env.DOCUSIGN_ACCOUNT_ID!, envelopeId);
  return {
    envelopeId: envelope.envelopeId,
    status: envelope.status, // 'sent' | 'delivered' | 'completed' | 'declined' | 'voided'
    statusChangedDateTime: envelope.statusChangedDateTime,
  };
}
