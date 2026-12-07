---
title: Diagrams
summary: Every architecture, microservice, infrastructure, database, flow, behaviour and security diagram of Nexid in one place.
kind: diagram-index
order: 0
---

# Diagrams

This is the complete set of engineering diagrams for Nexid. Four kinds of diagrams are mixed here:

* **Generated from the source code** (marked *generated*): the service-dependency graph, the event topology and matrix, the gateway routing map and every per-schema ERD. `docs/tools/gen_diagrams.py` rebuilds them, so they can't drift from the code.
* **Engineering views**, drawn with Graphviz in a consistent notation: C4, DDD context map, UML deployment and use case, Yourdon data-flow, swimlanes, crow's-foot ERD and the STRIDE threat model.
* **Behaviour diagrams** in Mermaid: sequence, state machine, class, mind map, block, packet, requirement and git-flow diagrams.
* **Diagrams inside the guides and books**, which are listed in the [index of every diagram](#every-diagram-in-the-documentation) at the end of this page.

## Notation and colour key

| Colour | Tier | Services |
|---|---|---|
| Orange | Edge | gateway, console SPA, NGINX |
| Blue | Identity core | session, appregistry, directory, tenant |
| Teal | Authentication methods | password, totp, passkey, federation, ldap, kerberos |
| Purple | Protocol services | oidc, oauth, saml, wsfed, ldapserver, radius, scim |
| Red | Governance and compliance | governance, audit, privacy |
| Green | Authorization | authz-decision, authz-rbac, authz-groups, authz-abac, authz-rebac |
| Grey | Data and external systems | PostgreSQL, Redis, IdPs, directories |

C4 diagrams use the standard C4 palette: dark blue for people, blue for the system and containers, light blue for components, grey for external systems. ERDs use crow's-foot notation: a crow's foot means *many*, a bar means *exactly one*, and a circle means *optional*.

## Catalogue

<!-- gallery -->
