/**
 * The parts of Nexid's IdP metadata a SAML SP needs: entity id, signing certificates, SSO and SLO endpoints. A small
 * extraction for the example; production SPs should use a metadata library and verify the metadata signature.
 */
export interface IdpMetadata { entityId: string; signingCertificates: string[]; ssoRedirect: string; sloRedirect?: string }

export async function loadIdpMetadata(url: string): Promise<IdpMetadata> {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`IdP metadata ${url} answered ${response.status}`);
  const xml = await response.text();
  const entityId = /<(?:\w+:)?EntityDescriptor\b[^>]*\bentityID="([^"]+)"/.exec(xml)?.[1];
  const signing = [...xml.matchAll(/<(?:\w+:)?KeyDescriptor\b(?![^>]*use="encryption")[^>]*>[\s\S]*?<(?:\w+:)?X509Certificate>([^<]+)</g)]
    .map(m => (m[1] ?? '').replace(/\s+/g, ''));
  const endpoint = (element: string) =>
    [...xml.matchAll(new RegExp(`<(?:\\w+:)?${element}\\b[^>]*>`, 'g'))]
      .map(m => m[0])
      .find(tag => tag.includes('HTTP-Redirect'))
      ?.match(/Location="([^"]+)"/)?.[1];
  const ssoRedirect = endpoint('SingleSignOnService');
  if (!entityId || signing.length === 0 || !ssoRedirect) throw new Error('IdP metadata lacks the entity id, a signing certificate or an HTTP-Redirect SSO endpoint.');
  return { entityId, signingCertificates: signing, ssoRedirect, sloRedirect: endpoint('SingleLogoutService') };
}
