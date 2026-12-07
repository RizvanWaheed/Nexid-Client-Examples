import '../shared/settings.js';
import { Client, InvalidCredentialsError } from 'ldapts';
import { optional, required } from '../shared/settings.js';

// Nexid LDAP server (read-only LDAPv3) from Node with ldapts.
//   npm run ldap -- [login] [password]
// NEXID_LDAP_URL: ldap://localhost:3389 (Aspire), ldap://localhost:389 (Compose), ldaps://… ; LDAP_STARTTLS=true for StartTLS.
const url = required('NEXID_LDAP_URL');
const baseDn = required('NEXID_LDAP_BASE_DN');
const login = process.argv[2] ?? 'alice@acme.test';
const password = process.argv[3] ?? required('EXAMPLE_USER_PASSWORD');
const startTls = optional('LDAP_STARTTLS') === 'true';

/** RFC 4515 escaping: never put user input into a filter unescaped. */
const escape = (value: string) => value.replace(/[\\*()\0]/g, c => `\\${c.charCodeAt(0).toString(16).padStart(2, '0')}`);

async function connect(): Promise<Client> {
  const ldap = new Client({ url, timeout: 10_000, connectTimeout: 10_000 });
  if (startTls) await ldap.startTLS({});
  return ldap;
}

const service = await connect();
try {
  await service.bind(required('NEXID_LDAP_BIND_DN'), required('NEXID_LDAP_BIND_PASSWORD'));
  console.log(`Bound as ${required('NEXID_LDAP_BIND_DN')} to ${url}`);

  // Users and groups of the application's subtree, with the simple paged results control.
  const { searchEntries: users } = await service.search(`ou=users,${baseDn}`, {
    scope: 'one', filter: '(objectClass=inetOrgPerson)', paged: { pageSize: 100 },
    attributes: ['uid', 'cn', 'mail', 'displayName', 'title', 'departmentNumber', 'memberOf', 'nexidRole', 'entryUUID'],
  });
  console.log(`\n${users.length} user(s):`);
  for (const user of users) console.log(user);

  const { searchEntries: groups } = await service.search(`ou=groups,${baseDn}`, { scope: 'one', filter: '(objectClass=groupOfNames)', attributes: ['cn', 'member'] });
  console.log(`\n${groups.length} group(s):`);
  for (const group of groups) console.log(group);

  // Authenticate a user: find the DN, then bind as the user (password + 6-digit code if the application requires MFA).
  const { searchEntries: found } = await service.search(baseDn, {
    scope: 'sub', filter: `(&(objectClass=inetOrgPerson)(|(uid=${escape(login)})(mail=${escape(login)})))`, attributes: ['uid'], sizeLimit: 2,
  });
  if (found.length !== 1 || !found[0]) {
    console.log(`\n${login}: ${found.length === 0 ? 'not found (is the user assigned to the LDAP application?)' : 'ambiguous'}`);
    process.exitCode = 1;
  } else {
    const user = await connect();
    try {
      await user.bind(found[0].dn, password);
      console.log(`\nPassword of ${login} verified by a bind as ${found[0].dn}.`);
    } catch (error) {
      if (!(error instanceof InvalidCredentialsError)) throw error;
      console.log(`\nBind as ${found[0].dn} refused: invalid credentials (or MFA required and the code was not appended).`);
      process.exitCode = 1;
    } finally {
      await user.unbind();
    }
  }
} finally {
  await service.unbind();
}
