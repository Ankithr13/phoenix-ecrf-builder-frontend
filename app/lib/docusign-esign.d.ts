/* eslint-disable @typescript-eslint/no-explicit-any */

declare module 'docusign-esign' {
  export class ApiClient {
    setBasePath(basePath: string): void;
    setOAuthBasePath(oauthBasePath: string): void;
    addDefaultHeader(header: string, value: string): void;
    requestJWTUserToken(
      clientId: string,
      userId: string,
      scopes: string[],
      privateKey: Buffer,
      expiresIn: number,
    ): Promise<{ body: { access_token: string } }>;
  }

  export class EnvelopeDefinition {
    emailSubject: string;
    documents: any[];
    recipients: any;
    status: string;
  }

  export class EnvelopesApi {
    constructor(client: ApiClient);
    createEnvelope(
      accountId: string,
      options: { envelopeDefinition: EnvelopeDefinition },
    ): Promise<{ envelopeId: string }>;
    getEnvelope(
      accountId: string,
      envelopeId: string,
    ): Promise<{
      envelopeId: string;
      status: string;
      statusChangedDateTime: string;
    }>;
    getDocument(
      accountId: string,
      envelopeId: string,
      documentId: string,
    ): Promise<any>;
  }

  export const Document: {
    constructFromObject(obj: any): any;
  };

  export const Signer: {
    constructFromObject(obj: any): any;
  };

  export const SignHere: {
    constructFromObject(obj: any): any;
  };
}
