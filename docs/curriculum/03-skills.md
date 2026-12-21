# Skill taxonomy v0 (starting point)

Status: draft for review. Part of the B1 curriculum specification (S0). Nothing here is implemented.

**This is a starting point, not a final taxonomy.** Names, definitions and keys may be refined until B3 writes its first evidence row (decision D12). From that row on, a key is never renamed or repurposed; a skill is retired and a new one added instead.

## What a skill is

A skill is one observable capability, owned by a domain, with a stable key `domain.name`. The test for a good skill:

1. **One verb, one object.** "The learner can ..." fits in one sentence.
2. **Independently assessable.** At least three different questions, or one practical task, could test it without testing a neighbour.
3. **No overlap.** No two skills would be answered by the same question.
4. **Has a teacher.** At least one module teaches it. A skill that no module teaches is not seeded.
5. **Declares an evidence mode:** knowledge (questions), practical (a task or lab), or rubric (judged work). How each mode counts is decided in B3.

Three kinds of knowledge are kept separate everywhere (see `05-data-progress-xp.md`): **claimed** (what a learner says), **covered** (a module teaching the skill was completed) and **demonstrated** (evidence, from B3). Nothing in this file records any of them. A skill definition says what must be shown, not who has shown it.

## Counts

- 40 skills in 10 domains. Evidence modes: 32 knowledge, 6 practical, 2 rubric.
- The 10 domains are also stored as top-level rows with no parent (the data model uses `parent_id`). They are grouping rows only. They are never taught, assessed or required directly; a module attaches to leaf skills only.
- Planned domains with no skill yet: cloud, cti (threat intelligence), grc, def (defence and detection), ir (incident response), prog (programming and scripting), data (databases and SQL). They are added when a module teaches them.
- Not seeded: `pt.controlled-testing` (an umbrella, not assessable), `data.sql-basics` (no teaching module exists).

## Domains

| Domain | Name | Scope | Skills |
| --- | --- | --- | --- |
| `computing` | Computing | How computers, operating systems, processes and files work. | 5 |
| `net` | Networking | Addressing, ports, DNS and transport protocols. | 5 |
| `crypto` | Cryptography | Cryptography concepts and their use. Cross-cutting; one skill seeded so far. | 1 |
| `linux` | Linux | Working at the Linux shell. | 3 |
| `sec` | Security principles | Principles, threats, vulnerabilities and risk vocabulary. | 5 |
| `web` | Web security | HTTP and the common web vulnerability classes. | 7 |
| `iam` | Identity and access | Authentication and authorisation. Cross-cutting. | 2 |
| `recon` | Reconnaissance | Information gathering and enumeration. | 4 |
| `va` | Vulnerability assessment | Finding, validating and rating weaknesses. | 4 |
| `pt` | Penetration testing | Authorised testing method, evidence and reporting. | 4 |

## Skills

Taught in = the module or modules whose completion makes the skill *covered*. A skill may be taught in more than one module; completing any one covers it.

### Computing (`computing`)

| Key | Name | The learner can | Evidence | Taught in | Notes |
| --- | --- | --- | --- | --- | --- |
| `computing.hardware-memory` | Hardware and memory | Identify the roles of CPU, RAM and storage, and tell volatile from non-volatile memory. | knowledge | Computer Fundamentals |  |
| `computing.os-roles` | Operating system roles | Explain what an operating system and its kernel do, including how they control programs' access to hardware. | knowledge | Computer Fundamentals |  |
| `computing.processes` | Programs and processes | Distinguish a program from a process, and explain process IDs and the privileges a process runs with. | knowledge | Computer Fundamentals |  |
| `computing.files-filesystems` | Files and filesystems | Explain how files are organised in a filesystem and referred to by path. | knowledge | Computer Fundamentals |  |
| `computing.file-permissions` | File permissions | Read a permission string such as -rw-r----- and say who may read, write or run the file. | knowledge | Computer Fundamentals | Taught and tested in Computer Fundamentals, not Linux. |

### Networking (`net`)

| Key | Name | The learner can | Evidence | Taught in | Notes |
| --- | --- | --- | --- | --- | --- |
| `net.ip-addressing` | IP addressing | Say what an IP address identifies, and tell public from private IPv4 addresses. | knowledge | Networking Fundamentals |  |
| `net.ports-services` | Ports and services | Explain what a port is and give the default port of common services such as HTTPS. | knowledge | Networking Fundamentals |  |
| `net.dns` | DNS | Explain what DNS does and how a name is resolved to an address. | knowledge | Networking Fundamentals |  |
| `net.transport-tcp-udp` | TCP and UDP | Contrast TCP and UDP, including the TCP three-way handshake. | knowledge | Networking Fundamentals |  |
| `net.packets-layers` | Packets and layers | Describe how data is split into packets and passes between network layers. | knowledge | Networking Fundamentals | PROVISIONAL. Not final until Networking lesson 1 has been read in full and its learning outcomes verified. |

### Cryptography (`crypto`)

| Key | Name | The learner can | Evidence | Taught in | Notes |
| --- | --- | --- | --- | --- | --- |
| `crypto.tls-https-basics` | TLS and HTTPS basics | State what HTTPS protects (traffic in transit) and what it does not prove (that a site is trustworthy). | knowledge | Networking Fundamentals |  |

### Linux (`linux`)

| Key | Name | The learner can | Evidence | Taught in | Notes |
| --- | --- | --- | --- | --- | --- |
| `linux.shell-navigation` | Shell navigation | Move around the filesystem and create, copy, move and remove files from a Linux shell. | practical | Linux Fundamentals | B2 pilot lesson. |
| `linux.permission-commands` | Permission commands | Inspect and change file permissions and ownership with Linux commands. | practical | Linux Fundamentals |  |
| `linux.process-commands` | Process commands | List running processes and stop one with Linux commands. | practical | Linux Fundamentals |  |

### Security principles (`sec`)

| Key | Name | The learner can | Evidence | Taught in | Notes |
| --- | --- | --- | --- | --- | --- |
| `sec.cia-principles` | CIA principles | Define confidentiality, integrity and availability, and say which one a given example affects. | knowledge | Cybersecurity Fundamentals |  |
| `sec.least-privilege` | Least privilege | Explain least privilege and apply it to a user or process scenario. | knowledge | Cybersecurity Fundamentals | One seeded question tests it (Computer Fundamentals Check). |
| `sec.threats` | Threats | Describe common kinds of threat and threat actor, and match a scenario to one. | knowledge | Cybersecurity Fundamentals |  |
| `sec.vulnerabilities` | Vulnerabilities | Explain what a vulnerability is and how it differs from a threat and from an exploit. | knowledge | Cybersecurity Fundamentals |  |
| `sec.risk-concepts` | Risk concepts | Explain risk in terms of likelihood and impact, and order a small set of risks. | knowledge | Cybersecurity Fundamentals | Distinct from va.severity-rating, which ranks findings. |

### Web security (`web`)

| Key | Name | The learner can | Evidence | Taught in | Notes |
| --- | --- | --- | --- | --- | --- |
| `web.http-basics` | HTTP basics | Describe an HTTP request and response (method, status code, headers) and the client-server flow. | knowledge | Networking Fundamentals; Web Technology Fundamentals | Taught in two modules by design (decision S0-A). |
| `web.session-management` | Session management | Explain how sessions and cookies keep a user logged in, and name common session weaknesses. | knowledge | Authentication and Sessions |  |
| `web.sql-injection` | SQL injection | Explain how SQL injection works, recognise a vulnerable query, and explain how parameterised queries prevent it. | knowledge | Injection Vulnerabilities | Practised only in a controlled environment. |
| `web.other-injection` | Other injection classes | Recognise non-SQL injection (for example command injection) and explain the shared root cause. | knowledge | Injection Vulnerabilities |  |
| `web.xss` | Cross-site scripting | Tell reflected, stored and DOM-based XSS apart and explain output encoding as a defence. | knowledge | Cross-Site Scripting | May be split by type in B3 if evidence shows the types differ. |
| `web.idor` | Insecure direct object references | Identify an insecure direct object reference and explain how object-level authorisation prevents it. | knowledge | Access Control Security |  |
| `web.broken-access-control` | Broken access control | Identify access-control failures such as privilege escalation and explain server-side enforcement. | knowledge | Access Control Security |  |

### Identity and access (`iam`)

| Key | Name | The learner can | Evidence | Taught in | Notes |
| --- | --- | --- | --- | --- | --- |
| `iam.authentication` | Authentication | Explain how authentication establishes identity and compare common factors. | knowledge | Authentication and Sessions |  |
| `iam.authorization` | Authorisation | Explain authorisation as the decision about what an identity may do, and separate it from authentication. | knowledge | Authentication and Sessions |  |

### Reconnaissance (`recon`)

| Key | Name | The learner can | Evidence | Taught in | Notes |
| --- | --- | --- | --- | --- | --- |
| `recon.passive-active` | Passive and active reconnaissance | Tell passive from active reconnaissance and give an example of each. | knowledge | Introduction to Reconnaissance | B2 pilot lesson. |
| `recon.osint` | OSINT | Describe open-source intelligence sources and use them within legal and ethical limits. | knowledge | OSINT Fundamentals |  |
| `recon.network-discovery` | Network discovery | Interpret host and port discovery results. | practical | Network Discovery |  |
| `recon.service-enumeration` | Service enumeration | Identify services and versions from enumeration output and explain what they imply. | practical | Service Enumeration |  |

### Vulnerability assessment (`va`)

| Key | Name | The learner can | Evidence | Taught in | Notes |
| --- | --- | --- | --- | --- | --- |
| `va.methodology` | Assessment methodology | Describe the phases of a vulnerability assessment. | knowledge | Vulnerability Assessment Fundamentals |  |
| `va.scanning` | Security scanning | Explain how automated scanners work and what their limits are. | knowledge | Security Scanning |  |
| `va.validation` | Finding validation | Validate a scanner finding and tell a true positive from a false positive. | practical | Vulnerability Validation |  |
| `va.severity-rating` | Severity rating | Rank findings by impact and likelihood using a severity scheme. | knowledge | Risk and Severity Assessment |  |

### Penetration testing (`pt`)

| Key | Name | The learner can | Evidence | Taught in | Notes |
| --- | --- | --- | --- | --- | --- |
| `pt.methodology` | Testing methodology | Describe the phases of an authorised penetration test. | knowledge | Penetration Testing Methodology |  |
| `pt.authorisation-scope` | Authorisation and scope | Explain why written authorisation and a defined scope are required, and spot an out-of-scope action. | knowledge | Penetration Testing Methodology | Safety-critical; assessed on its own. |
| `pt.evidence` | Evidence collection | Collect and document evidence so that a finding can be reproduced. | rubric | Evidence Collection |  |
| `pt.reporting` | Reporting | Write a finding with its impact and remediation guidance for a technical and a non-technical reader. | rubric | Remediation and Reporting |  |

## The 21 existing modules

Module slugs are new (the `modules` table has none today). All 21 modules default to kind `core`: no seeded module is `optional` or `challenge` in B1, so those kinds are exercised by tests with fixture data. "Explicit requires" is used only where a module teaches nothing that would imply its prerequisites.

| Course | Module (slug) | Min | Teaches | Explicit requires | Published lessons today |
| --- | --- | --- | --- | --- | --- |
| Cybersecurity Foundations | Computer Fundamentals (`computer-fundamentals`) | 60 | `computing.hardware-memory`, `computing.os-roles`, `computing.processes`, `computing.files-filesystems`, `computing.file-permissions` | (none) | 3 lessons |
| Cybersecurity Foundations | Networking Fundamentals (`networking-fundamentals`) | 90 | `net.packets-layers`, `net.ip-addressing`, `net.ports-services`, `net.dns`, `net.transport-tcp-udp`, `crypto.tls-https-basics`, `web.http-basics` | (none) | 3 lessons |
| Cybersecurity Foundations | Linux Fundamentals (`linux-fundamentals`) | 90 | `linux.shell-navigation`, `linux.permission-commands`, `linux.process-commands` | (none) | none (1 pilot lesson in B2) |
| Cybersecurity Foundations | Cybersecurity Fundamentals (`cybersecurity-fundamentals`) | 75 | `sec.cia-principles`, `sec.least-privilege`, `sec.threats`, `sec.vulnerabilities`, `sec.risk-concepts` | (none) | none |
| Reconnaissance & Enumeration | Introduction to Reconnaissance (`introduction-to-reconnaissance`) | 60 | `recon.passive-active` | (none) | none (1 pilot lesson in B2) |
| Reconnaissance & Enumeration | OSINT Fundamentals (`osint-fundamentals`) | 75 | `recon.osint` | (none) | none |
| Reconnaissance & Enumeration | Network Discovery (`network-discovery`) | 90 | `recon.network-discovery` | (none) | none |
| Reconnaissance & Enumeration | Service Enumeration (`service-enumeration`) | 90 | `recon.service-enumeration` | (none) | none |
| Web Application Security | Web Technology Fundamentals (`web-technology-fundamentals`) | 75 | `web.http-basics` | (none) | none |
| Web Application Security | Authentication and Sessions (`authentication-and-sessions`) | 75 | `iam.authentication`, `iam.authorization`, `web.session-management` | (none) | none |
| Web Application Security | Injection Vulnerabilities (`injection-vulnerabilities`) | 90 | `web.sql-injection`, `web.other-injection` | (none) | none |
| Web Application Security | Cross-Site Scripting (`cross-site-scripting`) | 90 | `web.xss` | (none) | none |
| Web Application Security | Access Control Security (`access-control-security`) | 90 | `web.idor`, `web.broken-access-control` | (none) | none |
| Vulnerability Assessment | Vulnerability Assessment Fundamentals (`vulnerability-assessment-fundamentals`) | 60 | `va.methodology` | (none) | none |
| Vulnerability Assessment | Security Scanning (`security-scanning`) | 90 | `va.scanning` | (none) | none |
| Vulnerability Assessment | Vulnerability Validation (`vulnerability-validation`) | 90 | `va.validation` | (none) | none |
| Vulnerability Assessment | Risk and Severity Assessment (`risk-and-severity-assessment`) | 75 | `va.severity-rating` | (none) | none |
| Penetration Testing & Reporting | Penetration Testing Methodology (`penetration-testing-methodology`) | 75 | `pt.methodology`, `pt.authorisation-scope` | (none) | none |
| Penetration Testing & Reporting | Controlled Security Testing (`controlled-security-testing`) | 120 | (none) | `va.validation`, `pt.authorisation-scope` | none |
| Penetration Testing & Reporting | Evidence Collection (`evidence-collection`) | 60 | `pt.evidence` | (none) | none |
| Penetration Testing & Reporting | Remediation and Reporting (`remediation-and-reporting`) | 90 | `pt.reporting` | (none) | none |

`Controlled Security Testing` is accepted in B1 as an **integration and practice module that introduces no new standalone skill** (decision Q9). It may have explicit prerequisites (`va.validation`, `pt.authorisation-scope`) without teaching a skill. It is the only such module. Its classification and skill mapping are revisited when its lab content is designed.

## The six existing lessons (authoring note)

Lesson-level skill tags arrive in B2. This table records the intent now, so the tags and the module mapping agree. It is derived from lesson titles and parts of the lesson text (S); lesson 1 of Networking was not read in full, so its row (and `net.packets-layers`) stays provisional until that lesson is read in full and its learning outcomes are verified.

| Module | Lesson | Title | Intended skills |
| --- | --- | --- | --- |
| Computer Fundamentals | 1 | Understanding How Computers Work | computing.hardware-memory |
| Computer Fundamentals | 2 | Operating Systems and Processes | computing.os-roles, computing.processes |
| Computer Fundamentals | 3 | Files, Users and Permissions | computing.files-filesystems, computing.file-permissions |
| Networking Fundamentals | 1 | How Networks Communicate | net.packets-layers (provisional) |
| Networking Fundamentals | 2 | IP Addresses, Ports and DNS | net.ip-addressing, net.ports-services, net.dns |
| Networking Fundamentals | 3 | TCP, UDP, HTTP and HTTPS | net.transport-tcp-udp, web.http-basics, crypto.tls-https-basics |

## What the 10 seeded questions can evidence

The two seeded assessments hold 5 questions each. Mapping each question to a skill (an inference from the question text, I):

| Assessment | Question topic | Skill |
| --- | --- | --- |
| Computer Fundamentals Check | Process versus program | `computing.processes` |
| Computer Fundamentals Check | The kernel's job | `computing.os-roles` |
| Computer Fundamentals Check | RAM versus SSD | `computing.hardware-memory` |
| Computer Fundamentals Check | Reading -rw-r----- | `computing.file-permissions` |
| Computer Fundamentals Check | Least privilege | `sec.least-privilege` |
| Networking Fundamentals Check | Private IPv4 address | `net.ip-addressing` |
| Networking Fundamentals Check | Default HTTPS port | `net.ports-services` |
| Networking Fundamentals Check | Role of DNS | `net.dns` |
| Networking Fundamentals Check | TCP three-way handshake | `net.transport-tcp-udp` |
| Networking Fundamentals Check | What HTTPS proves | `crypto.tls-https-basics` |

Ten skills have exactly one question and **30 of 40 have none**. One question cannot support a proficiency band. As a planning assumption only (not a threshold), covering the roughly 20 foundation skills with 3 to 4 questions each needs about 60 to 80 questions against 10 today. B3 sets the real minimum from data.

Skills with no seeded question: `computing.files-filesystems`, `net.packets-layers`, `linux.shell-navigation`, `linux.permission-commands`, `linux.process-commands`, `sec.cia-principles`, `sec.threats`, `sec.vulnerabilities`, `sec.risk-concepts`, `web.http-basics`, `web.session-management`, `web.sql-injection`, `web.other-injection`, `web.xss`, `web.idor`, `web.broken-access-control`, `iam.authentication`, `iam.authorization`, `recon.passive-active`, `recon.osint`, `recon.network-discovery`, `recon.service-enumeration`, `va.methodology`, `va.scanning`, `va.validation`, `va.severity-rating`, `pt.methodology`, `pt.authorisation-scope`, `pt.evidence`, `pt.reporting`.

