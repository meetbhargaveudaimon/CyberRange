# Pathway outlines

Status: draft for review. Part of the B1 curriculum specification (S0). Nothing here is implemented.

## How to read this

A **pathway** is a `learning_paths` row: an ordered set of courses that leads to an outcome. B1 delivers **seven specialisation pathways** and **one foundation pathway**. All eight are visible in the catalogue; only some have learnable content. The learner is always told which, so a pathway is never presented as more complete than it is.

Evidence labels: (S) read in source or verified in this specification's checks, (I) inference, (P) a proposal for you to accept or change. Course titles below are working titles (P). Only the courses marked "existing" exist today.

### Availability (how the catalogue states what is real)

Availability depends on the pathway's `kind` (decision S0-G, corrected after review):

| Pathway kind | `available` when | Otherwise |
| --- | --- | --- |
| `specialisation` | At least one course with role `core` or `elective` in that pathway has a published lesson. Courses with role `foundation` are ignored. | `coming_soon` |
| `foundation` | At least one course with role `foundation` in that pathway has a published lesson. Courses with role `core` or `elective` are ignored. | `coming_soon` |

Both states are **computed from published content on every read and never stored**. "Published" means the full publication rule in `02-foundations-and-courses.md` (lesson, module, course and the course's home path all published).

Why the split: a specialisation must not become "available" just because the shared foundation course gained a lesson, which would be untrue of its own content. But the foundation pathway's own content *is* its foundation course, so ignoring foundation-role courses there would make `security-foundations` permanently `coming_soon` even though it already has six published lessons. Acceptance tests for both kinds are in section "Availability acceptance tests" of `02`.

Consequence for today's data: `security-foundations` is `available` (Computer and Networking lessons). `ethical-hacking` is `coming_soon` until its first core-course lesson exists, which is the Reconnaissance pilot in B2. After B2 both are `available`; the other six pathways stay `coming_soon`.

`estimated_hours` is a stored column that is NOT NULL (S). It is `0` for pathways with no content; the interface must show "Content in preparation" instead of "0 hours" (decision S0-E).

### April status in one table

| Pathway | Slug | Level | Courses today | Available in April? |
| --- | --- | --- | --- | --- |
| Security Foundations | `security-foundations` | beginner | 1 linked (existing) | Yes (kind foundation): Computer and Networking lessons today, plus the Linux pilot lesson in B2 |
| Ethical Hacking & Penetration Testing | `ethical-hacking` | beginner | 5 (existing) | Only after B2: the Reconnaissance pilot is its first core-course lesson. Before that it is `coming_soon` |
| Defensive Security & SOC | `defensive-security` | beginner | 0 (existing path) | No. Outline only |
| Application Security & Secure Development | `application-security` | intermediate | 1 linked (existing) | Coming soon |
| Cloud & Infrastructure Security | `cloud-infrastructure-security` | intermediate | 0 | Coming soon |
| Digital Forensics & Incident Response | `digital-forensics-incident-response` | intermediate | 0 | Coming soon |
| Threat Intelligence & Malware Analysis | `threat-intelligence-malware-analysis` | intermediate | 0 | Coming soon |
| Governance, Risk & Compliance | `governance-risk-compliance` | beginner | 0 | Coming soon |

"Available" for Ethical Hacking, once the pilot exists, is generous: the whole learnable catalogue today is about 125 minutes of lessons in the two foundation modules (S). After the two B2 pilots it is about 165 minutes. This is a prototype of breadth, not of depth, and the interface and the demonstration script must say so.

## Foundation pathway

### Security Foundations (`security-foundations`, kind `foundation`)

- **Audience:** a learner with no prior security knowledge, or one who wants the base before a specialisation.
- **Outcome:** the learner can explain how computers and networks work, use a Linux shell safely, and state core security principles. This is the prerequisite base for every specialisation.
- **Scope:** the existing **Cybersecurity Foundations** course (existing, linked, not moved: decision D1) as order 1. One further outline-only course is proposed: **Programming, Web and Data Foundations** (P). It is not a database course in B1, because it has no content and no module list yet.
- **Existing course unchanged:** Cybersecurity Foundations stays a course under `ethical-hacking` as its home (S). Its identity, its four modules, its six lessons and two assessments, and every progress and XP record about them are untouched. See `02-foundations-and-courses.md`.
- **Skill domains:** `computing`, `net`, `linux`, `sec`, `crypto` (one skill), `web.http-basics`.
- **April status:** two modules have lessons (Computer, Networking). Linux gets one pilot lesson (B2). Cybersecurity Fundamentals has none.
- **Risk:** the pathway looks half empty. The roadmap shows Cybersecurity Fundamentals as "Coming soon" rather than hiding it.

## Specialisation pathways

Each outline below gives: audience, outcome, working courses (P), the skill domains it will draw on, soft prerequisites from the foundation, April status and the main risk. Course lists for pathways without content are intentionally short: a pathway outline is not a syllabus, and inventing 25 modules per pathway now would be unreviewed content.

### 1. Ethical Hacking & Penetration Testing (`ethical-hacking`) — existing

- **Audience:** a learner who wants to perform authorised security testing.
- **Outcome:** plan and carry out a scoped test of a deliberately vulnerable target, validate and rate findings, and report them.
- **Courses (S, existing, in order):**
  1. Cybersecurity Foundations (role `foundation`)
  2. Reconnaissance & Enumeration (core)
  3. Web Application Security (core)
  4. Vulnerability Assessment (core)
  5. Penetration Testing & Reporting (core)
- **Size (S):** 5 courses, 21 modules, module minutes 1,710 (28.5 hours) against a stored `estimated_hours` of 80. Stored values are left unchanged in S0 and S1 and are not authoritative learning time; the roadmap computes remaining time from published lesson minutes (see Q3 in `07`).
- **Skill domains:** all of `recon`, `va`, `pt`, `web`, `iam`, plus the foundation domains.
- **Soft prerequisites:** the Networking Fundamentals and Computer Fundamentals skills (`net.ip-addressing`, `net.ports-services`) feed Network Discovery and Service Enumeration; see `04-prerequisites.md`.
- **April status:** available, with the two foundation modules plus the Reconnaissance pilot lesson.
- **Risk:** most modules are empty, so the roadmap is mostly "Coming soon". A `pathway_first` learner can only be shown a real soft lock after Network Discovery has a lesson (see `06-pilot-lessons.md`).

### 2. Defensive Security & SOC (`defensive-security`) — existing path, no courses

- **Audience:** a learner who wants to detect and respond to attacks as a blue-team or SOC analyst.
- **Outcome:** read and triage alerts and logs, describe common attack techniques from the defender's side, and escalate with a clear note.
- **Working courses (P):** Cybersecurity Foundations (linked, foundation); Security Operations Fundamentals; Log Analysis and Detection; Alert Triage and Escalation.
- **Skill domains (new, not seeded):** `def` (detection and monitoring), `ir` (basic response), with `net`, `sec`, `linux`.
- **Soft prerequisites:** Networking, Linux, `sec.threats`.
- **April status:** coming soon. The path row exists and is published (S), with `estimated_hours` 75 stored. With no courses linked, B1 must show it as coming soon and must not show "75 hours" as available content (decision S0-E, applies to existing rows too: display rule, not a data change).
- **Risk:** the stored 75 hours misleads. The interface rule handles it; the data is not edited.

### 3. Application Security & Secure Development (`application-security`) — new

- **Audience:** a learner who builds or reviews web applications.
- **Outcome:** recognise the common web vulnerability classes in code and requests, and apply the standard defences.
- **Courses:** **Web Application Security** (existing, linked as `core`, order 2; its home stays `ethical-hacking`); Programming, Web and Data Foundations (outline, foundation role, order 1) (P); Secure Coding Practices (P); Security in the Software Development Lifecycle (P).
- **Skill domains:** `web`, `iam`, `crypto`, new `prog`.
- **Soft prerequisites:** `web.http-basics` from Networking Fundamentals; programming basics from the outline course.
- **April status:** coming soon. The linked Web Application Security course has no published lessons.
- **Risk:** sharing one course between two pathways. This is the first real test of the link table, and a reason to keep progress independent of path (it already is).

### 4. Cloud & Infrastructure Security (`cloud-infrastructure-security`) — new

- **Audience:** a learner who wants to secure systems and cloud accounts.
- **Outcome:** describe the shared-responsibility model, configure identity and access sensibly, and harden a basic host.
- **Working courses (P):** Cybersecurity Foundations (linked, foundation); Cloud Security Fundamentals; Identity and Access in the Cloud; Hardening Linux Hosts.
- **Skill domains:** new `cloud`, `iam`, `linux`, `net`.
- **Soft prerequisites:** Linux Fundamentals, Networking Fundamentals, `iam.authorization`.
- **April status:** coming soon. Content would need a provider-neutral approach, because cloud consoles change and labs need accounts (cost and network risk, outside B1).
- **Risk:** cloud labs need real accounts or an emulator; unresolved (Q8).

### 5. Digital Forensics & Incident Response (`digital-forensics-incident-response`) — new

- **Audience:** a learner who wants to investigate incidents after the fact.
- **Outcome:** follow an incident-response lifecycle, preserve and examine evidence, and write a timeline.
- **Working courses (P):** Cybersecurity Foundations (linked, foundation); Incident Response Fundamentals; Digital Forensics Fundamentals.
- **Skill domains:** new `ir`, new `forensics` (as a domain; or a part of `ir`, decide before B3), plus `linux`, `computing.files-filesystems`, `pt.evidence`.
- **Soft prerequisites:** filesystems and processes.
- **April status:** coming soon.
- **Risk:** evidence-handling content is safety- and law-adjacent; it needs a review step before any publication (see the review checklist in `06`).

### 6. Threat Intelligence & Malware Analysis (`threat-intelligence-malware-analysis`) — new, one pathway (decision D4)

- **Audience:** a learner interested in how threats are tracked, and later in how malware behaves.
- **Outcome:** describe the intelligence cycle and use indicators of compromise; later, analyse a sample's behaviour safely.
- **Working courses (P):** Cybersecurity Foundations (linked, foundation); Threat Intelligence Fundamentals (core); Malware Analysis Fundamentals (advanced, a separate course so it can carry its own prerequisites).
- **Skill domains:** new `cti`, new `malware`, plus `computing.processes`, `linux`, `net`.
- **Soft prerequisites:** `computing.processes`, Linux shell skills, `net.*`. Malware analysis modules carry **candidate hard prerequisites** (Linux and process skills) that need a rationale and a published teaching module before they may be made hard (rule 5 in `04`).
- **April status:** coming soon. D4 keeps this as one pathway for April; splitting is revisited after B3 with evidence of how learners use it.
- **Risk:** malware content must be strictly conceptual or sandboxed. No live samples, no step-by-step weaponisation. It is not authorised in B1 and should be reviewed separately before B2-style authoring.

### 7. Governance, Risk & Compliance (`governance-risk-compliance`) — new

- **Audience:** a learner on a non-technical or policy route, such as risk, audit or compliance roles.
- **Outcome:** explain risk management, policies and controls, and read a security framework.
- **Working courses (P):** Cybersecurity Foundations (linked, foundation; only its concept modules are essential); Risk Management Fundamentals; Security Policy and Controls; Frameworks and Compliance Concepts.
- **Skill domains:** new `grc`, plus `sec.risk-concepts`, `sec.cia-principles`.
- **Soft prerequisites:** `sec.*` only. It is the pathway least dependent on Linux and networking, which makes it a useful test that the prerequisite graph is not assumed to be technical-only.
- **April status:** coming soon.
- **Risk:** paid or licensed standards. The pathway covers concepts only and does not reproduce standards text. No framework mappings are stored in B1 (the NICE and other framework IDs were not verified; see Q6).

## Common rules for all pathways

1. Every specialisation links Cybersecurity Foundations with role `foundation`. That is one course row linked eight times, not eight copies.
2. A pathway row is created in S3 with `is_published = true` only if it has an outline description (needed so that "coming soon" is meaningful). Unpublished rows are invisible, including to the catalogue.
3. The interest model (`following`, `exploring`, `archived`) works for any pathway, available or not. Following a coming-soon pathway creates no content and no progress.
4. No pathway has a score, a badge, a certificate or an XP value in B1.
