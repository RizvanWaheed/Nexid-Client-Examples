"""Nexid LDAP server (read-only LDAPv3) with ldap3: service bind, paged search, user bind.

    python ldap_client.py [login] [password]

NEXID_LDAP_URL: ldap://localhost:3389 (Aspire), ldap://localhost:389 (Compose), ldaps://… ; LDAP_STARTTLS=true for StartTLS.
"""
import sys

from ldap3 import LEVEL, SIMPLE, SUBTREE, Connection, Server, Tls
from ldap3.core.exceptions import LDAPBindError
from ldap3.utils.conv import escape_filter_chars

from nexid_examples import settings

url = settings.required("NEXID_LDAP_URL")
base_dn = settings.required("NEXID_LDAP_BASE_DN")
login = sys.argv[1] if len(sys.argv) > 1 else "alice@acme.test"
password = sys.argv[2] if len(sys.argv) > 2 else settings.required("EXAMPLE_USER_PASSWORD")
start_tls = settings.optional("LDAP_STARTTLS") == "true"
server = Server(url, tls=Tls() if start_tls or url.startswith("ldaps") else None, connect_timeout=10)


def connect(dn: str, secret: str) -> Connection:
    connection = Connection(server, user=dn, password=secret, authentication=SIMPLE, receive_timeout=10, raise_exceptions=True)
    connection.open()
    if start_tls:
        connection.start_tls()  # the bind then travels inside TLS
    connection.bind()
    return connection


service = connect(settings.required("NEXID_LDAP_BIND_DN"), settings.required("NEXID_LDAP_BIND_PASSWORD"))
print(f"Bound as {settings.required('NEXID_LDAP_BIND_DN')} to {url}")

users = service.extend.standard.paged_search(f"ou=users,{base_dn}", "(objectClass=inetOrgPerson)", search_scope=LEVEL, paged_size=100, generator=False,
                                              attributes=["uid", "cn", "mail", "displayName", "title", "departmentNumber", "memberOf", "nexidRole", "entryUUID"])
users = [u for u in users if u.get("type") == "searchResEntry"]
print(f"\n{len(users)} user(s):")
for user in users:
    print(user["dn"], dict(user["attributes"]))

service.search(f"ou=groups,{base_dn}", "(objectClass=groupOfNames)", search_scope=LEVEL, attributes=["cn", "member"])
print(f"\n{len(service.entries)} group(s):")
for group in service.entries:
    print(group.entry_dn, group.entry_attributes_as_dict)

# Authenticate a user: find the DN (RFC 4515 escaping), then bind as the user (password + 6-digit code when MFA is required).
value = escape_filter_chars(login)
service.search(base_dn, f"(&(objectClass=inetOrgPerson)(|(uid={value})(mail={value})))", search_scope=SUBTREE, attributes=["uid"], size_limit=2)
found = list(service.entries)
service.unbind()
if len(found) != 1:
    print(f"\n{login}: {'not found (is the user assigned to the LDAP application?)' if not found else 'ambiguous'}")
    sys.exit(1)
dn = found[0].entry_dn
try:
    connect(dn, password).unbind()
    print(f"\nPassword of {login} verified by a bind as {dn}.")
except LDAPBindError:
    print(f"\nBind as {dn} refused: invalid credentials (or MFA required and the code was not appended).")
    sys.exit(1)
