# Skill prerequisites and module prerequisites

Status: draft for review. Part of the B1 curriculum specification (S0). Nothing here is implemented.

## Rules

1. Prerequisites are edges **between skills**, never between modules. A module's prerequisites are derived (below), so they stay explainable.
2. Every edge in B1 is **soft**: it explains and recommends, it never blocks. There are 39 edges and **0 hard edges**. A hard edge needs a written rationale and a reason why the content cannot be followed without it. None of the current content needs one.
3. The graph must be acyclic and no skill may require itself. A skill's prerequisites are never transitive in the display: the roadmap lists the **direct** uncovered prerequisites only.
4. A skill is **covered** when a module that teaches it is completed. Coverage is not mastery, and self-report never creates it.
5. **A skill has available teaching content** when at least one of its teaching modules has at least one published lesson. A skill taught in several modules is available if any one of them is. Coverage is separate and unchanged (rule 4): any one completed teaching module covers the skill, whether or not the others have content.
6. **An uncovered prerequisite skill with no available teaching content** must: (a) be displayed as "not yet available"; (b) never be recommended as the next action; (c) never cause a soft lock; and (d) never be accepted as a hard prerequisite. Availability is computed from published content on every read, so the same prerequisite becomes actionable (and can soft-lock) as soon as a teaching module gets a published lesson.
7. Start mode (`pathway_first`) never changes which prerequisites exist or whether they are covered. It only changes recommendation order.

## How a module's prerequisites are derived

For a module M: the direct prerequisites of every skill M teaches, plus M's explicit requires, minus the skills M itself teaches. A module is **soft-locked** when that set contains a skill that is **not covered and has available teaching content** (rules 5 and 6). An uncovered prerequisite with no available teaching content is shown as "not yet available" and does not lock. The result for each module is below; S3's validator and tests should reproduce these sets exactly.

## Skill prerequisite edges (all soft)

### Computing (`computing`)

| Skill | Requires | Why |
| --- | --- | --- |
| `computing.processes` | `computing.os-roles` | A process is explained through what the operating system does. |
| `computing.file-permissions` | `computing.files-filesystems` | Permissions attach to files and directories. |

### Networking (`net`)

| Skill | Requires | Why |
| --- | --- | --- |
| `net.ports-services` | `net.ip-addressing` | A port is always used together with an address. |
| `net.dns` | `net.ip-addressing` | DNS resolves a name to an address. |
| `net.transport-tcp-udp` | `net.ports-services` | TCP and UDP connections are made to ports. |

### Cryptography (`crypto`)

| Skill | Requires | Why |
| --- | --- | --- |
| `crypto.tls-https-basics` | `net.ports-services` | HTTPS is a service on a port. |

### Linux (`linux`)

| Skill | Requires | Why |
| --- | --- | --- |
| `linux.shell-navigation` | `computing.files-filesystems` | Shell navigation moves through the filesystem. |
| `linux.permission-commands` | `linux.shell-navigation` | The commands are run from the shell. |
| `linux.permission-commands` | `computing.file-permissions` | Changing permissions needs the permission model first. |
| `linux.process-commands` | `linux.shell-navigation` | The commands are run from the shell. |
| `linux.process-commands` | `computing.processes` | Listing and stopping processes needs the idea of a process. |

### Security principles (`sec`)

| Skill | Requires | Why |
| --- | --- | --- |
| `sec.least-privilege` | `sec.cia-principles` | Least privilege is a way of protecting confidentiality and integrity. |
| `sec.risk-concepts` | `sec.threats` | Risk combines a threat with a weakness. |
| `sec.risk-concepts` | `sec.vulnerabilities` | Risk combines a threat with a weakness. |

### Web security (`web`)

| Skill | Requires | Why |
| --- | --- | --- |
| `web.http-basics` | `net.ports-services` | HTTP runs on ports 80 and 443. |
| `web.session-management` | `web.http-basics` | Sessions are carried in requests and responses. |
| `web.session-management` | `iam.authentication` | A session records who has authenticated. |
| `web.sql-injection` | `web.http-basics` | The attack arrives in a request. |
| `web.other-injection` | `web.http-basics` | The attack arrives in a request. |
| `web.xss` | `web.http-basics` | XSS depends on how responses are built and rendered. |
| `web.idor` | `iam.authorization` | IDOR is a failure of object-level authorisation. |
| `web.idor` | `web.http-basics` | Object identifiers travel in requests. |
| `web.broken-access-control` | `iam.authorization` | It is a failure to enforce authorisation. |

### Identity and access (`iam`)

| Skill | Requires | Why |
| --- | --- | --- |
| `iam.authorization` | `iam.authentication` | Authorisation decides for an identity that has been established. |

### Reconnaissance (`recon`)

| Skill | Requires | Why |
| --- | --- | --- |
| `recon.osint` | `recon.passive-active` | OSINT is a passive technique. |
| `recon.network-discovery` | `net.ip-addressing` | Discovery results are addresses. |
| `recon.network-discovery` | `net.ports-services` | Discovery results include open ports. |
| `recon.network-discovery` | `recon.passive-active` | Scanning is the active side of reconnaissance. |
| `recon.service-enumeration` | `recon.network-discovery` | Enumeration follows discovery. |
| `recon.service-enumeration` | `net.ports-services` | Services are identified by port. |

### Vulnerability assessment (`va`)

| Skill | Requires | Why |
| --- | --- | --- |
| `va.scanning` | `va.methodology` | Scanning is a phase of the method. |
| `va.scanning` | `recon.network-discovery` | A scan needs targets and an understanding of discovery output. |
| `va.validation` | `va.scanning` | Validation checks what a scanner reported. |
| `va.severity-rating` | `sec.risk-concepts` | Severity is built on likelihood and impact. |

### Penetration testing (`pt`)

| Skill | Requires | Why |
| --- | --- | --- |
| `pt.methodology` | `sec.cia-principles` | The goals of testing are framed by the CIA principles. |
| `pt.evidence` | `va.validation` | Evidence supports a validated finding. |
| `pt.evidence` | `pt.authorisation-scope` | Evidence may only be collected inside the scope. |
| `pt.reporting` | `pt.evidence` | A report rests on the evidence. |
| `pt.reporting` | `va.severity-rating` | A report states severity. |

## Derived module prerequisites

"Taught in" names the module or modules that would cover the missing skill. "Avail." is "yes" when at least one of them has published lessons today; otherwise the prerequisite is shown as not yet available, is never recommended and never soft-locks (rules 5 and 6). `web.http-basics` has two teaching modules and is "yes" through Networking Fundamentals even though Web Technology Fundamentals has no lessons.

| Course | Module | Uncovered prerequisite skill | Taught in | Avail. |
| --- | --- | --- | --- | --- |
| Cybersecurity Foundations | Computer Fundamentals | (none) | | |
| Cybersecurity Foundations | Networking Fundamentals | (none) | | |
| Cybersecurity Foundations | Linux Fundamentals | `computing.file-permissions` | Computer Fundamentals | yes |
| Cybersecurity Foundations | Linux Fundamentals | `computing.files-filesystems` | Computer Fundamentals | yes |
| Cybersecurity Foundations | Linux Fundamentals | `computing.processes` | Computer Fundamentals | yes |
| Cybersecurity Foundations | Cybersecurity Fundamentals | (none) | | |
| Reconnaissance & Enumeration | Introduction to Reconnaissance | (none) | | |
| Reconnaissance & Enumeration | OSINT Fundamentals | `recon.passive-active` | Introduction to Reconnaissance | no, not yet available |
| Reconnaissance & Enumeration | Network Discovery | `net.ip-addressing` | Networking Fundamentals | yes |
| Reconnaissance & Enumeration | Network Discovery | `net.ports-services` | Networking Fundamentals | yes |
| Reconnaissance & Enumeration | Network Discovery | `recon.passive-active` | Introduction to Reconnaissance | no, not yet available |
| Reconnaissance & Enumeration | Service Enumeration | `net.ports-services` | Networking Fundamentals | yes |
| Reconnaissance & Enumeration | Service Enumeration | `recon.network-discovery` | Network Discovery | no, not yet available |
| Web Application Security | Web Technology Fundamentals | `net.ports-services` | Networking Fundamentals | yes |
| Web Application Security | Authentication and Sessions | `web.http-basics` | Networking Fundamentals, Web Technology Fundamentals | yes |
| Web Application Security | Injection Vulnerabilities | `web.http-basics` | Networking Fundamentals, Web Technology Fundamentals | yes |
| Web Application Security | Cross-Site Scripting | `web.http-basics` | Networking Fundamentals, Web Technology Fundamentals | yes |
| Web Application Security | Access Control Security | `iam.authorization` | Authentication and Sessions | no, not yet available |
| Web Application Security | Access Control Security | `web.http-basics` | Networking Fundamentals, Web Technology Fundamentals | yes |
| Vulnerability Assessment | Vulnerability Assessment Fundamentals | (none) | | |
| Vulnerability Assessment | Security Scanning | `recon.network-discovery` | Network Discovery | no, not yet available |
| Vulnerability Assessment | Security Scanning | `va.methodology` | Vulnerability Assessment Fundamentals | no, not yet available |
| Vulnerability Assessment | Vulnerability Validation | `va.scanning` | Security Scanning | no, not yet available |
| Vulnerability Assessment | Risk and Severity Assessment | `sec.risk-concepts` | Cybersecurity Fundamentals | no, not yet available |
| Penetration Testing & Reporting | Penetration Testing Methodology | `sec.cia-principles` | Cybersecurity Fundamentals | no, not yet available |
| Penetration Testing & Reporting | Controlled Security Testing | `pt.authorisation-scope` | Penetration Testing Methodology | no, not yet available |
| Penetration Testing & Reporting | Controlled Security Testing | `va.validation` | Vulnerability Validation | no, not yet available |
| Penetration Testing & Reporting | Evidence Collection | `pt.authorisation-scope` | Penetration Testing Methodology | no, not yet available |
| Penetration Testing & Reporting | Evidence Collection | `va.validation` | Vulnerability Validation | no, not yet available |
| Penetration Testing & Reporting | Remediation and Reporting | `pt.evidence` | Evidence Collection | no, not yet available |
| Penetration Testing & Reporting | Remediation and Reporting | `va.severity-rating` | Risk and Severity Assessment | no, not yet available |

## Checks run on this data (S0)

A throwaway script (kept outside the repository) validated the data before these tables were written:

- 40 unique skill keys, each of the form `domain.name` with a known domain.
- 21 modules, each referencing only existing skills; no module requires a skill it teaches.
- Every skill has at least one teaching module.
- 39 edges: no duplicates, no self edges, all endpoints exist, graph acyclic.
- Longest prerequisite chain: 6 edges (all soft).

This is not the S3 validator. It is a consistency check of the specification only; it was not run as a test and nothing in the repository executes it.

## Validator and test requirements (for S3 and S5)

The S3 seed validator and the S5 tests must, at minimum:

| ID | Requirement |
| --- | --- |
| P-01 | Reject a duplicate key, an unknown domain, a self edge, a duplicate edge or a cycle. |
| P-02 | Reject a skill that no module teaches. |
| P-03 | Reject a module that requires a skill it teaches. |
| P-04 | **Reject a hard edge whose target skill has no teaching module with published lessons**, at seed time and at every later change. (There are 0 hard edges today, so this is a guard, tested with fixture data.) |
| P-05 | A skill taught in two modules is **available** when only one of them has published lessons, and **not available** when neither has. Fixture: `web.http-basics` with Networking published and Web Technology unpublished, then the reverse. |
| P-06 | A skill taught in two modules is **covered** when either teaching module is completed, independent of the other module's content. |
| P-07 | An uncovered prerequisite with no available teaching content is returned as `not_yet_available`; it is never the `next` action, never an alternative recommendation of kind PREREQUISITE_FOR_NEXT, and its module is **not** `soft_locked` because of it. |
| P-08 | When the same prerequisite gains a published lesson in a teaching module, the same read now recommends it and may soft-lock the dependent module. No stored state changes between the two reads. |
| P-09 | A prerequisite that is covered never soft-locks, whatever its content availability. |

Deepest chains by skill: `pt.reporting` (6), `pt.evidence` (5), `va.validation` (4), `web.xss` (3), `web.sql-injection` (3).

