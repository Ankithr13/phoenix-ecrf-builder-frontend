// eslint-disable-next-line @typescript-eslint/no-require-imports
const docusign = require('docusign-esign');
import fs from 'fs';

async function getToken(): Promise<string> {
  const client = new docusign.ApiClient();
  client.setBasePath('https://demo.docusign.net/restapi');
  client.setOAuthBasePath('account-d.docusign.com');

  const privateKey = fs.readFileSync('./private.key');

  const response = await client.requestJWTUserToken(
    process.env.DOCUSIGN_INTEGRATION_KEY!,
    process.env.DOCUSIGN_USER_ID!,
    ['signature', 'impersonation'],
    privateKey,
    3600
  );

  return response.body.access_token;
}

function buildClient(token: string) {
  const client = new docusign.ApiClient();
  client.setBasePath('https://demo.docusign.net/restapi');
  client.addDefaultHeader('Authorization', `Bearer ${token}`);
  return client;
}

interface Signer {
  name: string;
  email: string;
  routingOrder?: number;
}

interface SendEnvelopeParams {
  filePath: string;
  fileName: string;
  signers: Signer[];
  subject?: string;
}

export async function sendEnvelope({ filePath, fileName, signers, subject }: SendEnvelopeParams) {
  const token = await getToken();
  const client = buildClient(token);

  const fileBytes = fs.readFileSync(filePath);
  const fileB64 = Buffer.from(fileBytes).toString('base64');
  const fileExt = fileName.split('.').pop() || 'pdf';

  const envelopeDef = {
    emailSubject: subject || 'Please sign this document',
    documents: [
      {
        documentBase64: fileB64,
        name: fileName,
        fileExtension: fileExt,
        documentId: '1',
      },
    ],
    recipients: {
      signers: signers.map((signer, index) => ({
        email: signer.email,
        name: signer.name,
        recipientId: String(index + 1),
        routingOrder: String(signer.routingOrder || index + 1),
        tabs: {
          signHereTabs: [
            {
              documentId: '1',
              pageNumber: '1',
              xPosition: '100',
              yPosition: String(600 - index * 100),
            },
          ],
        },
      })),
    },
    status: 'sent',
  };

  const api = new docusign.EnvelopesApi(client);
  return api.createEnvelope(process.env.DOCUSIGN_ACCOUNT_ID!, {
    envelopeDefinition: envelopeDef,
  });
}

export async function downloadSigned(envelopeId: string) {
  const token = await getToken();
  const client = buildClient(token);
  const api = new docusign.EnvelopesApi(client);
  return api.getDocument(
    process.env.DOCUSIGN_ACCOUNT_ID!,
    envelopeId,
    'combined'
  );
}