"""Demo learning content: one coherent journey through Cybersecurity Foundations.

DRAFT: this content is awaiting the project owner's accuracy review.

The journey covers two modules of the "Cybersecurity Foundations" course:

* Computer Fundamentals: the existing lesson (in seed_lessons.py) plus two new
  lessons, then a module check.
* Networking Fundamentals: three new lessons, then a module check.

Every lesson has a beginner, intermediate and advanced variant. Each variant
has two text blocks and one multiple-choice block. An assessment belongs to a
lesson in the data model, so each module check is attached to the module's
last lesson.

This file holds data only. The seed commands add what is missing and never
edit or delete existing rows.
"""

from app.models.lesson_content import ContentBlockType, ContentLevel


def text(order: int, title: str, **content) -> dict:
    return {
        "block_type": ContentBlockType.TEXT,
        "title": title,
        "content": content,
        "sequence_order": order,
    }


def choice(
    order: int,
    title: str,
    question: str,
    options: list[str],
    correct: str,
    explanation: str,
) -> dict:
    return {
        "block_type": ContentBlockType.INTERACTIVE,
        "title": title,
        "content": {
            "interaction": "multiple_choice",
            "question": question,
            "options": options,
            "correct_answer": correct,
            "explanation": explanation,
        },
        "sequence_order": order,
    }


def variant(minutes: int, *blocks: dict) -> dict:
    return {"estimated_minutes": minutes, "blocks": list(blocks)}


COMPUTER_FUNDAMENTALS = "Computer Fundamentals"
NETWORKING_FUNDAMENTALS = "Networking Fundamentals"


DEMO_LESSONS = [
    # ------------------------------------------------------------------
    # Computer Fundamentals, lesson 2
    # ------------------------------------------------------------------
    {
        "module_title": COMPUTER_FUNDAMENTALS,
        "lesson": {
            "title": "Operating Systems and Processes",
            "slug": "operating-systems-and-processes",
            "short_description": (
                "Learn what an operating system does, how programs become "
                "processes and why the privileges of a process matter."
            ),
            "content": (
                "Explore the role of the operating system, how processes are "
                "created and scheduled, and how the permissions a process "
                "runs with limit the damage if it is compromised."
            ),
            "sequence_order": 2,
            "estimated_minutes": 20,
        },
        "variants": {
            ContentLevel.BEGINNER: variant(
                15,
                text(
                    1,
                    "What does an operating system do?",
                    body=(
                        "An operating system (OS) is the main software on a "
                        "computer. It starts the hardware, shares the "
                        "processor and memory between programs, manages "
                        "files and decides which program may do what. "
                        "Windows, macOS, Linux and Android are operating "
                        "systems."
                    ),
                    key_concepts=[
                        "Manages hardware",
                        "Runs programs",
                        "Manages files",
                        "Controls access",
                    ],
                ),
                text(
                    2,
                    "Programs and processes",
                    body=(
                        "A program is a file of instructions stored on disk. "
                        "When you open it, the operating system loads it "
                        "into memory and starts a process: a running copy of "
                        "that program. Each process gets its own process ID "
                        "(PID)."
                    ),
                    example=(
                        "Opening a calculator twice gives you two separate "
                        "processes of the same program."
                    ),
                ),
                choice(
                    3,
                    "Check your understanding",
                    "What is a process?",
                    [
                        "A file stored on the hard drive",
                        "A running instance of a program",
                        "A type of computer cable",
                        "A user account",
                    ],
                    "A running instance of a program",
                    "A program is the stored set of instructions. A process "
                    "is that program while the operating system is running "
                    "it.",
                ),
            ),
            ContentLevel.INTERMEDIATE: variant(
                20,
                text(
                    1,
                    "The kernel and system calls",
                    body=(
                        "The kernel is the core of the operating system and "
                        "has full access to the hardware. Ordinary programs "
                        "run in a restricted mode and must ask the kernel, "
                        "through system calls, to open a file, send data "
                        "over the network or allocate memory. This lets the "
                        "kernel check every request before allowing it."
                    ),
                    key_concepts=[
                        "Kernel",
                        "System calls",
                        "User mode and kernel mode",
                    ],
                    security_relevance=(
                        "Because every sensitive action goes through the "
                        "kernel, it can enforce access rules. A flaw in the "
                        "kernel is therefore especially serious."
                    ),
                ),
                text(
                    2,
                    "Process lifecycle and scheduling",
                    body=(
                        "A process is created, runs, may wait for input or "
                        "data, and eventually exits. Many processes appear "
                        "to run at once because the scheduler gives each one "
                        "a short slice of processor time in turn. Some "
                        "processes are long-running background services "
                        "(called daemons on Linux) that start when the "
                        "system boots."
                    ),
                    key_concepts=[
                        "Process ID (PID)",
                        "Parent and child processes",
                        "Scheduler",
                        "Background services",
                    ],
                    example=(
                        "On Linux the ps command lists processes. On "
                        "Windows, Task Manager shows the same information."
                    ),
                ),
                choice(
                    3,
                    "Apply your understanding",
                    "Why must programs use system calls instead of "
                    "controlling hardware directly?",
                    [
                        "So that programs run faster",
                        "So the kernel can check and control each request",
                        "Because programs cannot use hardware at all",
                        "So that every program has the same permissions",
                    ],
                    "So the kernel can check and control each request",
                    "System calls are the controlled doorway to hardware "
                    "and resources. The kernel can verify that a request is "
                    "allowed before carrying it out.",
                ),
            ),
            ContentLevel.ADVANCED: variant(
                25,
                text(
                    1,
                    "Process privileges",
                    body=(
                        "Every process runs with the identity of an account "
                        "and uses that account's permissions. A process "
                        "started by an administrator or root can read, "
                        "change or delete far more than one started by a "
                        "standard user. If an attacker takes control of a "
                        "process, they gain whatever access that process "
                        "had."
                    ),
                    key_concepts={
                        "least_privilege": (
                            "Run each process with only the permissions it "
                            "needs"
                        ),
                        "service_accounts": (
                            "Dedicated low-privilege accounts that "
                            "background services run under"
                        ),
                    },
                    security_relevance=(
                        "A web server running as an administrator turns any "
                        "flaw in that server into a compromise of the whole "
                        "machine. The same server running under a dedicated "
                        "low-privilege account limits the damage."
                    ),
                ),
                text(
                    2,
                    "Observing running processes",
                    body=(
                        "Defenders and investigators examine running "
                        "processes to spot unexpected behaviour: an "
                        "unfamiliar name, a program running from an unusual "
                        "folder, a surprising parent process, or unusual "
                        "use of processor, memory or network. These are "
                        "indicators, not proof, and each needs context to "
                        "judge."
                    ),
                    key_concepts=[
                        "Process name and path",
                        "Parent-child relationships",
                        "Resource usage",
                        "Network connections",
                    ],
                    security_relevance=(
                        "Malware often tries to look like a legitimate "
                        "process, so analysts compare names, paths and "
                        "parents instead of trusting the name alone."
                    ),
                ),
                choice(
                    3,
                    "Analyse a system scenario",
                    "A web server process is running as the administrator "
                    "account. What is the main security concern?",
                    [
                        "The server will run more slowly",
                        "The server cannot open network ports",
                        "A compromise of the server would give the attacker "
                        "administrator-level access",
                        "The server will use more disk space",
                    ],
                    "A compromise of the server would give the attacker "
                    "administrator-level access",
                    "A process uses the permissions of the account it runs "
                    "as. Running with excessive privileges increases the "
                    "impact of any vulnerability in that process.",
                ),
            ),
        },
    },
    # ------------------------------------------------------------------
    # Computer Fundamentals, lesson 3
    # ------------------------------------------------------------------
    {
        "module_title": COMPUTER_FUNDAMENTALS,
        "lesson": {
            "title": "Files, Users and Permissions",
            "slug": "files-users-and-permissions",
            "short_description": (
                "Understand how files are organised and how permissions "
                "control who can read, change or run them."
            ),
            "content": (
                "Learn how file systems organise data, how user accounts "
                "relate to files, and how permissions and the principle of "
                "least privilege protect information."
            ),
            "sequence_order": 3,
            "estimated_minutes": 20,
        },
        "variants": {
            ContentLevel.BEGINNER: variant(
                15,
                text(
                    1,
                    "Files and folders",
                    body=(
                        "A file system organises data into files and folders "
                        "(also called directories). Every file has a name, "
                        "a location called its path, and details such as its "
                        "size, its owner and when it was last changed."
                    ),
                    example=(
                        "The path /home/ana/notes.txt (Linux) or "
                        "C:\\Users\\Ana\\notes.txt (Windows) tells the "
                        "computer exactly where to find a file."
                    ),
                ),
                text(
                    2,
                    "Users and permissions",
                    body=(
                        "Each person who uses a computer has a user account. "
                        "Permissions decide what an account may do with a "
                        "file: read it, write (change) it or execute (run) "
                        "it. This keeps one user's private files away from "
                        "other users and stops ordinary users from changing "
                        "important system files."
                    ),
                    key_concepts=["Read", "Write", "Execute"],
                ),
                choice(
                    3,
                    "Check your understanding",
                    "Which permission lets a user change the contents of a "
                    "file?",
                    ["Read", "Write", "Execute", "Search"],
                    "Write",
                    "Write permission allows the contents of a file to be "
                    "changed. Read only allows viewing it, and execute "
                    "allows running it as a program.",
                ),
            ),
            ContentLevel.INTERMEDIATE: variant(
                20,
                text(
                    1,
                    "Owner, group and others",
                    body=(
                        "On Linux and similar systems each file has an "
                        "owner, a group and permissions for three classes: "
                        "the owner, the group and everyone else (others). "
                        "Each class can have read (r), write (w) and "
                        "execute (x) permission. The ls -l command shows "
                        "them."
                    ),
                    example=(
                        "-rw-r----- means the owner can read and write, the "
                        "group can read, and others have no access. In "
                        "numeric form r=4, w=2 and x=1 are added for each "
                        "class, so this is 640."
                    ),
                ),
                text(
                    2,
                    "Folder permissions and least privilege",
                    body=(
                        "For a folder, read lets you list its contents and "
                        "execute lets you enter it and reach items inside "
                        "by name. Creating, deleting or renaming an entry "
                        "in a folder generally needs both write and execute "
                        "permission on that folder: write alone is not "
                        "enough. Whether a file can be deleted is therefore "
                        "decided by the permissions of the folder that holds "
                        "it, not by the file's own permissions. Giving more "
                        "access than is needed, for "
                        "example making a sensitive file readable or "
                        "writable by everyone, is a common "
                        "misconfiguration that exposes data."
                    ),
                    key_concepts=[
                        "Principle of least privilege: grant only the "
                        "access that is needed"
                    ],
                ),
                choice(
                    3,
                    "Apply your understanding",
                    "A file has the permissions -rwxr-xr-x. Who can modify "
                    "it?",
                    [
                        "Everyone",
                        "The owner and the group",
                        "Only the owner",
                        "No one",
                    ],
                    "Only the owner",
                    "In -rwxr-xr-x the owner has rwx, the group has r-x and "
                    "others have r-x. Only the owner class includes write "
                    "(w) permission.",
                ),
            ),
            ContentLevel.ADVANCED: variant(
                25,
                text(
                    1,
                    "Access control models",
                    body=(
                        "Most desktop and server systems use discretionary "
                        "access control: the owner of a file decides who "
                        "may access it. Access control lists (ACLs) extend "
                        "the owner, group and others model with rules for "
                        "specific users or groups. Administrator accounts "
                        "such as root can override most of these checks, "
                        "which is why they are protected so carefully."
                    ),
                    key_concepts={
                        "dac": "Owners control permissions on their own files",
                        "acl": "A list of rules naming who may do what",
                        "administrator": (
                            "Accounts such as root that can override normal "
                            "permission checks"
                        ),
                    },
                ),
                text(
                    2,
                    "Special permissions and misconfiguration",
                    body=(
                        "Some executable files carry the setuid permission, "
                        "which makes them run with the privileges of the "
                        "file's owner instead of the user who started them. "
                        "A few tools need this, such as the one that "
                        "changes your password. A setuid program owned by "
                        "root that contains a flaw can let an ordinary user "
                        "gain administrator access."
                    ),
                    security_relevance=(
                        "Misconfigured permissions are a common route to "
                        "privilege escalation. Auditing for unexpected "
                        "setuid files and overly broad permissions is a "
                        "routine hardening step."
                    ),
                ),
                choice(
                    3,
                    "Analyse a system scenario",
                    "Why is a vulnerable setuid-root program particularly "
                    "dangerous?",
                    [
                        "It cannot be updated",
                        "It disables file permissions for the whole system",
                        "It runs with root's privileges, so exploiting it "
                        "can give an attacker those privileges",
                        "It is always writable by everyone",
                    ],
                    "It runs with root's privileges, so exploiting it can "
                    "give an attacker those privileges",
                    "A setuid program runs with its owner's privileges. If "
                    "the owner is root and the program can be abused, the "
                    "attacker may act with root's access.",
                ),
            ),
        },
    },
    # ------------------------------------------------------------------
    # Networking Fundamentals, lesson 1
    # ------------------------------------------------------------------
    {
        "module_title": NETWORKING_FUNDAMENTALS,
        "lesson": {
            "title": "How Networks Communicate",
            "slug": "how-networks-communicate",
            "short_description": (
                "Learn how devices connect, how data travels as packets and "
                "why protocols and layers organise communication."
            ),
            "content": (
                "Understand hosts, clients and servers, packets, switches "
                "and routers, protocols and the layered model of network "
                "communication."
            ),
            "sequence_order": 1,
            "estimated_minutes": 20,
        },
        "variants": {
            ContentLevel.BEGINNER: variant(
                15,
                text(
                    1,
                    "What is a network?",
                    body=(
                        "A network connects devices so they can share data. "
                        "Each connected device is called a host. In a home "
                        "network, your phone, laptop and router are all "
                        "hosts. The Internet is a huge network made of many "
                        "smaller networks joined together."
                    ),
                    key_concept=(
                        "Network = devices + connections + agreed rules"
                    ),
                ),
                text(
                    2,
                    "Clients, servers and packets",
                    body=(
                        "In the client-server model, a client (such as your "
                        "browser) asks for something and a server (the "
                        "computer behind a website) replies. Data does not "
                        "travel as one large block. It is split into small "
                        "pieces called packets, which are sent separately "
                        "and put back together at the destination."
                    ),
                    example=(
                        "Loading a web page sends your request as packets "
                        "and receives the page back as many packets."
                    ),
                ),
                choice(
                    3,
                    "Check your understanding",
                    "What is a packet?",
                    [
                        "A small piece of data sent across a network",
                        "A type of network cable",
                        "A password for a Wi-Fi network",
                        "A program that blocks viruses",
                    ],
                    "A small piece of data sent across a network",
                    "Networks split data into packets. Each packet carries "
                    "addressing information so it can reach its "
                    "destination.",
                ),
            ),
            ContentLevel.INTERMEDIATE: variant(
                20,
                text(
                    1,
                    "Switches, routers and protocols",
                    body=(
                        "A switch connects devices inside one local area "
                        "network (LAN) and passes data between them. A "
                        "router connects different networks, such as your "
                        "home LAN and your Internet provider, and decides "
                        "where each packet should go next. For devices to "
                        "understand each other they follow protocols: "
                        "agreed rules for formatting and exchanging data."
                    ),
                    comparison={
                        "Switch": "Connects devices within one LAN",
                        "Router": "Forwards packets between networks",
                        "Protocol": "Rules that define how data is exchanged",
                    },
                ),
                text(
                    2,
                    "Layers",
                    body=(
                        "Network communication is organised in layers, each "
                        "with one job. In a simplified four-layer view the "
                        "application layer carries what programs say (for "
                        "example HTTP), the transport layer delivers data "
                        "between programs (TCP or UDP), the internet layer "
                        "handles addressing and routing (IP), and the link "
                        "layer moves data across one local connection "
                        "(Ethernet or Wi-Fi). Each layer wraps the data it "
                        "receives from the layer above with its own header."
                    ),
                    key_concepts=[
                        "Application",
                        "Transport",
                        "Internet",
                        "Link",
                    ],
                ),
                choice(
                    3,
                    "Apply your understanding",
                    "Which device forwards packets between different "
                    "networks?",
                    ["Switch", "Router", "Monitor", "Keyboard"],
                    "Router",
                    "A router connects separate networks and chooses the "
                    "next hop for each packet. A switch works inside a "
                    "single local network.",
                ),
            ),
            ContentLevel.ADVANCED: variant(
                25,
                text(
                    1,
                    "Encapsulation and addressing",
                    body=(
                        "As data moves down the layers it is encapsulated. "
                        "The application data gets a transport header that "
                        "includes source and destination ports, then an IP "
                        "header with source and destination IP addresses, "
                        "then a link-layer header with MAC addresses that "
                        "are only meaningful on the local link. Routers "
                        "replace the link-layer information at every hop "
                        "but forward packets using the IP destination."
                    ),
                    key_concepts={
                        "ip_address": "Identifies a host across networks",
                        "mac_address": (
                            "Identifies a network interface on the local "
                            "link"
                        ),
                        "port": (
                            "Identifies an application endpoint on a host"
                        ),
                    },
                ),
                text(
                    2,
                    "Why visibility matters",
                    body=(
                        "Anything on the path between two hosts may be able "
                        "to observe or alter traffic that is not encrypted: "
                        "another device on the same Wi-Fi network, a "
                        "compromised router or a network provider. Security "
                        "therefore relies on two ideas: limit who can reach "
                        "a network segment, and encrypt data so that "
                        "observing it is not enough to understand it."
                    ),
                    security_relevance=(
                        "Defenders use network monitoring because packets "
                        "are visible on the network. The same visibility is "
                        "what an attacker exploits when traffic is not "
                        "encrypted."
                    ),
                ),
                choice(
                    3,
                    "Analyse a system scenario",
                    "Why is encryption used on a network?",
                    [
                        "It makes packets travel faster",
                        "It removes the need for IP addresses",
                        "Packets can be observed along their path, so "
                        "encryption keeps their contents unreadable",
                        "It prevents the use of routers",
                    ],
                    "Packets can be observed along their path, so "
                    "encryption keeps their contents unreadable",
                    "Traffic passes through devices the sender does not "
                    "control. Encryption protects the contents even if the "
                    "packets are observed.",
                ),
            ),
        },
    },
    # ------------------------------------------------------------------
    # Networking Fundamentals, lesson 2
    # ------------------------------------------------------------------
    {
        "module_title": NETWORKING_FUNDAMENTALS,
        "lesson": {
            "title": "IP Addresses, Ports and DNS",
            "slug": "ip-addresses-ports-and-dns",
            "short_description": (
                "Learn how IP addresses, port numbers and the Domain Name "
                "System identify the devices and services you connect to."
            ),
            "content": (
                "Understand IPv4 addressing, private address ranges, port "
                "numbers and listening services, and how DNS turns names "
                "into addresses."
            ),
            "sequence_order": 2,
            "estimated_minutes": 20,
        },
        "variants": {
            ContentLevel.BEGINNER: variant(
                15,
                text(
                    1,
                    "IP addresses",
                    body=(
                        "Every device on a network needs an address so data "
                        "can find it. An IPv4 address is written as four "
                        "numbers from 0 to 255 separated by dots. Some "
                        "addresses are private and used only inside homes "
                        "and offices. Others are public and can be reached "
                        "across the Internet."
                    ),
                    example=(
                        "A home router often gives devices private "
                        "addresses that start with 192.168."
                    ),
                ),
                text(
                    2,
                    "Ports and names",
                    body=(
                        "An IP address finds the computer. A port number "
                        "finds the program on that computer. Web servers "
                        "normally listen on port 80 for HTTP and port 443 "
                        "for HTTPS. People prefer names such as "
                        "example.com to numbers, so the Domain Name System "
                        "(DNS) looks up information about a name. The most "
                        "common answer is the IP address to connect to, "
                        "either an IPv4 address or a longer IPv6 address. "
                        "DNS can also hold other information about a name, "
                        "such as which servers receive its email."
                    ),
                    key_concept=(
                        "IP address = which computer. Port = which service. "
                        "DNS = looks up information about a name, most often "
                        "its IP address."
                    ),
                ),
                choice(
                    3,
                    "Check your understanding",
                    "What does DNS do?",
                    [
                        "It encrypts web traffic",
                        "It looks up information about domain names, most "
                        "often their IP addresses",
                        "It assigns passwords to users",
                        "It stores files on a server",
                    ],
                    "It looks up information about domain names, most "
                    "often their IP addresses",
                    "DNS lets people use memorable names. Most often it "
                    "returns the IPv4 or IPv6 address that computers use to "
                    "connect, and it can return other records too.",
                ),
            ),
            ContentLevel.INTERMEDIATE: variant(
                20,
                text(
                    1,
                    "Private ranges and NAT",
                    body=(
                        "Three IPv4 ranges are reserved for private "
                        "networks: 10.0.0.0 to 10.255.255.255, 172.16.0.0 "
                        "to 172.31.255.255 and 192.168.0.0 to "
                        "192.168.255.255. Private addresses are not routed "
                        "on the public Internet. A router that uses network "
                        "address translation (NAT) lets many private "
                        "devices share one public address. The address "
                        "127.0.0.1 is the loopback address and always means "
                        "the computer itself."
                    ),
                    key_concepts=[
                        "Private ranges",
                        "NAT",
                        "Loopback address",
                    ],
                ),
                text(
                    2,
                    "Port numbers and services",
                    body=(
                        "A port is a 16-bit number, so ports range from 0 "
                        "to 65535. Ports 0 to 1023 are well-known ports "
                        "assigned to standard services. A service that is "
                        "waiting for connections on a port is said to be "
                        "listening."
                    ),
                    comparison={
                        "22": "SSH (secure remote login)",
                        "53": "DNS",
                        "80": "HTTP",
                        "443": "HTTPS",
                    },
                ),
                choice(
                    3,
                    "Apply your understanding",
                    "Which of these is a private IPv4 address?",
                    ["8.8.4.4", "172.32.4.9", "172.20.4.9", "1.1.1.1"],
                    "172.20.4.9",
                    "The private range is 172.16.0.0 to 172.31.255.255. "
                    "172.20.4.9 is inside it, while 172.32.4.9 is just "
                    "outside it and is a public address.",
                ),
            ),
            ContentLevel.ADVANCED: variant(
                25,
                text(
                    1,
                    "How DNS resolution works",
                    body=(
                        "When you enter a name, your device asks a "
                        "recursive resolver, usually run by your network or "
                        "Internet provider. If the answer is not cached, the "
                        "resolver queries the DNS hierarchy: the root "
                        "servers, then the servers for the top-level domain "
                        "(such as .com), then the domain's authoritative "
                        "servers. Records have types: A for IPv4 addresses, "
                        "AAAA for IPv6 addresses and MX for mail servers. "
                        "Answers are cached for a time set by the record's "
                        "TTL."
                    ),
                    key_concepts=[
                        "Recursive resolver",
                        "Authoritative server",
                        "A, AAAA and MX records",
                        "TTL and caching",
                    ],
                ),
                text(
                    2,
                    "Attack surface and DNS trust",
                    body=(
                        "Every open port is a service an attacker can "
                        "probe, so exposing only the services that are "
                        "required reduces the attack surface. DNS is also a "
                        "target. Classic DNS answers are not authenticated, "
                        "so forged answers (spoofing or cache poisoning) can "
                        "send users to the wrong address. DNSSEC adds "
                        "digital signatures to DNS data to detect this, and "
                        "encrypted transports such as DNS over HTTPS stop "
                        "queries being read in transit."
                    ),
                    security_relevance=(
                        "Reducing exposed services and verifying DNS data "
                        "are two separate defences. Closing a port does not "
                        "protect against a forged DNS answer."
                    ),
                ),
                choice(
                    3,
                    "Analyse a system scenario",
                    "Why does closing unused ports and services improve "
                    "security?",
                    [
                        "It makes DNS faster",
                        "It reduces the number of entry points an attacker "
                        "can probe",
                        "It gives every host a public IP address",
                        "It encrypts the remaining traffic",
                    ],
                    "It reduces the number of entry points an attacker can "
                    "probe",
                    "Each listening service is potential attack surface. "
                    "Fewer exposed services means fewer opportunities for "
                    "an attacker.",
                ),
            ),
        },
    },
    # ------------------------------------------------------------------
    # Networking Fundamentals, lesson 3
    # ------------------------------------------------------------------
    {
        "module_title": NETWORKING_FUNDAMENTALS,
        "lesson": {
            "title": "TCP, UDP, HTTP and HTTPS",
            "slug": "tcp-udp-http-and-https",
            "short_description": (
                "Compare TCP and UDP, follow an HTTP request and learn "
                "what HTTPS does and does not protect."
            ),
            "content": (
                "Understand reliable and unreliable delivery, the TCP "
                "handshake, HTTP requests and status codes, and the "
                "protections and limits of HTTPS."
            ),
            "sequence_order": 3,
            "estimated_minutes": 20,
        },
        "variants": {
            ContentLevel.BEGINNER: variant(
                15,
                text(
                    1,
                    "Two ways to deliver data",
                    body=(
                        "TCP and UDP are two protocols for delivering data "
                        "between programs. TCP sets up a connection first "
                        "and makes sure data arrives complete and in order, "
                        "sending again anything that is lost, like a phone "
                        "call where both sides confirm they can hear each "
                        "other. UDP sends each message on its own, like "
                        "posting letters: it sets up no connection and does "
                        "not promise that messages arrive, or arrive in "
                        "order. Because it does less work, UDP has less "
                        "overhead and can start sending at once. UDP does "
                        "include a checksum, which lets the receiver detect "
                        "damaged data, and an application that uses UDP can "
                        "add its own reliability if it needs it."
                    ),
                    key_concept=(
                        "UDP trades built-in reliability for lower overhead "
                        "and flexibility. It is not simply a faster TCP."
                    ),
                    example=(
                        "Web pages have traditionally used TCP. Live video "
                        "calls and many online games use UDP, because a "
                        "late packet is often no use and an application may "
                        "prefer to handle loss itself. Some newer protocols, "
                        "such as QUIC, build their own reliability on top of "
                        "UDP."
                    ),
                ),
                text(
                    2,
                    "HTTP and HTTPS",
                    body=(
                        "HTTP is the protocol a browser uses to ask a web "
                        "server for pages and receive them. Plain HTTP "
                        "sends everything in a form that anyone who can see "
                        "the traffic can read. HTTPS is HTTP protected by "
                        "encryption, so passwords and other data cannot "
                        "easily be read in transit."
                    ),
                    key_concept=(
                        "A padlock means the connection is encrypted. It "
                        "does not mean the website is trustworthy."
                    ),
                ),
                choice(
                    3,
                    "Check your understanding",
                    "What does HTTPS add to HTTP?",
                    [
                        "Faster downloads",
                        "Encryption of data in transit",
                        "Free Internet access",
                        "Automatic virus removal",
                    ],
                    "Encryption of data in transit",
                    "HTTPS uses TLS to encrypt the connection between the "
                    "browser and the server.",
                ),
            ),
            ContentLevel.INTERMEDIATE: variant(
                20,
                text(
                    1,
                    "The TCP handshake",
                    body=(
                        "Before sending data, TCP performs a three-way "
                        "handshake. The client sends SYN, the server "
                        "replies SYN-ACK and the client answers ACK. Both "
                        "sides then track sequence numbers, so lost data "
                        "can be sent again and arriving data can be put in "
                        "order. UDP has no handshake and no built-in "
                        "retransmission."
                    ),
                    key_concepts=[
                        "SYN",
                        "SYN-ACK",
                        "ACK",
                        "Sequence numbers",
                    ],
                ),
                text(
                    2,
                    "HTTP requests and responses",
                    body=(
                        "An HTTP request has a method such as GET (retrieve) "
                        "or POST (send data), a path, headers and "
                        "sometimes a body. The server replies with a status "
                        "code and content. Status codes are grouped: 2xx "
                        "means success, 3xx redirection, 4xx a client error "
                        "(404 Not Found, 403 Forbidden) and 5xx a server "
                        "error. HTTP does not remember earlier requests by "
                        "itself, so websites use cookies or tokens to keep "
                        "a user signed in."
                    ),
                    key_concepts=[
                        "Method and path",
                        "Headers",
                        "Status code",
                        "Cookies and tokens",
                    ],
                ),
                choice(
                    3,
                    "Apply your understanding",
                    "What does the HTTP status code 404 mean?",
                    [
                        "The request succeeded",
                        "The requested resource was not found",
                        "The server crashed",
                        "The request was redirected",
                    ],
                    "The requested resource was not found",
                    "4xx codes are client errors. 404 means the server "
                    "could not find what was requested.",
                ),
            ),
            ContentLevel.ADVANCED: variant(
                25,
                text(
                    1,
                    "What TLS provides",
                    body=(
                        "TLS gives HTTPS three protections: confidentiality "
                        "(traffic is encrypted), integrity (tampering is "
                        "detected) and server authentication. For "
                        "authentication the server presents a certificate "
                        "that ties a public key to one or more hostnames. "
                        "The browser validates the certificate chain: each "
                        "certificate must be signed by the one above it, the "
                        "chain must end at a root certificate authority (CA) "
                        "that the browser or operating system already "
                        "trusts, and every certificate must be within its "
                        "validity dates and not known to be revoked. The "
                        "browser then checks that the hostname it is "
                        "connecting to appears in the certificate, and the "
                        "server must prove during the handshake that it "
                        "holds the matching private key. If any step fails, "
                        "the browser warns the user."
                    ),
                    key_concepts={
                        "confidentiality": "Observers cannot read the traffic",
                        "integrity": "Changes to the traffic are detected",
                        "certificate chain": (
                            "Certificates signed in turn, ending at a root CA "
                            "that the browser already trusts"
                        ),
                        "hostname matching": (
                            "The name you connected to must appear in the "
                            "certificate"
                        ),
                    },
                ),
                text(
                    2,
                    "Limits of HTTPS and plain-text protocols",
                    body=(
                        "HTTPS protects data in transit between the browser "
                        "and the server. A valid certificate shows that a "
                        "trusted CA issued it for a hostname, usually after "
                        "checking only that the requester controls that "
                        "domain. It does not show who runs the site in the "
                        "real world, and it does not make the website "
                        "honest or secure. Attackers can obtain valid "
                        "certificates for domains they own, including "
                        "look-alike domains. Older protocols such as "
                        "Telnet, FTP and plain HTTP send credentials in "
                        "clear text, which is why SSH, SFTP or FTPS and "
                        "HTTPS are used instead."
                    ),
                    security_relevance=(
                        "A padlock means the connection is encrypted and the "
                        "certificate matched the hostname in the address "
                        "bar. It says nothing about who operates the site or "
                        "whether it is trustworthy, so check the domain name "
                        "itself."
                    ),
                ),
                choice(
                    3,
                    "Analyse a system scenario",
                    "A phishing site shows a valid HTTPS padlock. What does "
                    "the padlock tell you?",
                    [
                        "The site has been checked and approved as safe",
                        "The site cannot collect passwords",
                        "The connection is encrypted and the certificate "
                        "matches the site's name, but the site may still be "
                        "malicious",
                        "The site is run by a trusted organisation",
                    ],
                    "The connection is encrypted and the certificate "
                    "matches the site's name, but the site may still be "
                    "malicious",
                    "HTTPS protects the connection, not the intentions of "
                    "the site's owner. Attackers can obtain certificates "
                    "for their own domains.",
                ),
            ),
        },
    },
]


def question(
    text_: str,
    options: list[str],
    correct: str,
    explanation: str,
) -> dict:
    return {
        "question_text": text_,
        "options": options,
        "correct": correct,
        "explanation": explanation,
        "points": 1,
    }


DEMO_ASSESSMENTS = [
    {
        "module_title": COMPUTER_FUNDAMENTALS,
        "lesson_slug": "files-users-and-permissions",
        "title": "Computer Fundamentals Check",
        "description": (
            "Check your understanding of operating systems, processes, "
            "files and permissions."
        ),
        "passing_score": 70.0,
        "questions": [
            question(
                "How is a process related to a program?",
                [
                    "They are two names for the same thing",
                    "A process is a running instance of a program",
                    "A program is a running instance of a process",
                    "A process is a file stored on disk",
                ],
                "A process is a running instance of a program",
                "A program is stored instructions. A process is that "
                "program while the operating system is running it.",
            ),
            question(
                "What is the main job of the operating system kernel?",
                [
                    "To display web pages",
                    "To manage hardware resources and control programs' "
                    "access to them",
                    "To store the user's documents",
                    "To encrypt all network traffic",
                ],
                "To manage hardware resources and control programs' "
                "access to them",
                "The kernel is the core of the operating system. It "
                "mediates every request that programs make for hardware "
                "and resources.",
            ),
            question(
                "Which statement about RAM and SSD storage is correct?",
                [
                    "Both keep their data when power is removed",
                    "RAM keeps its data without power, an SSD does not",
                    "RAM loses its data without power, an SSD keeps it",
                    "Neither can be used by the processor",
                ],
                "RAM loses its data without power, an SSD keeps it",
                "RAM is volatile working memory. An SSD is non-volatile "
                "storage that retains data when powered off.",
            ),
            question(
                "A Linux file has the permissions -rw-r-----. Which "
                "statement is true?",
                [
                    "Everyone can read and write the file",
                    "Only the group can write to the file",
                    "The owner can read and write, the group can read, and "
                    "others have no access",
                    "The owner can run the file as a program",
                ],
                "The owner can read and write, the group can read, and "
                "others have no access",
                "The owner class is rw-, the group class is r-- and the "
                "others class is ---.",
            ),
            question(
                "What does the principle of least privilege mean?",
                [
                    "Giving every user administrator access for convenience",
                    "Giving users and programs only the access they need "
                    "to do their job",
                    "Removing all permissions from every file",
                    "Letting each program choose its own permissions",
                ],
                "Giving users and programs only the access they need to "
                "do their job",
                "Limiting access reduces the damage if an account or "
                "process is compromised.",
            ),
        ],
    },
    {
        "module_title": NETWORKING_FUNDAMENTALS,
        "lesson_slug": "tcp-udp-http-and-https",
        "title": "Networking Fundamentals Check",
        "description": (
            "Check your understanding of IP addresses, ports, DNS, TCP and "
            "HTTPS."
        ),
        "passing_score": 70.0,
        "questions": [
            question(
                "Which of these is a private IPv4 address?",
                [
                    "8.8.8.8",
                    "192.168.1.20",
                    "1.1.1.1",
                    "142.250.80.46",
                ],
                "192.168.1.20",
                "192.168.0.0 to 192.168.255.255 is one of the three "
                "private IPv4 ranges. The others are public addresses.",
            ),
            question(
                "Which port does HTTPS use by default?",
                ["21", "80", "443", "3389"],
                "443",
                "HTTPS normally listens on port 443. Port 80 is used by "
                "plain HTTP.",
            ),
            question(
                "What is the role of DNS?",
                [
                    "It encrypts traffic between a browser and a server",
                    "It looks up information about domain names, most often "
                    "their IP addresses",
                    "It assigns private addresses to devices",
                    "It blocks malicious websites",
                ],
                "It looks up information about domain names, most often "
                "their IP addresses",
                "DNS lets people use names. Most often it returns the IPv4 "
                "or IPv6 address that computers use to make the connection.",
            ),
            question(
                "Which protocol provides reliable, ordered delivery using "
                "a three-way handshake?",
                ["UDP", "TCP", "DNS", "ARP"],
                "TCP",
                "TCP sets up a connection with SYN, SYN-ACK and ACK and "
                "tracks sequence numbers. UDP does neither.",
            ),
            question(
                "Which statement about HTTPS is correct?",
                [
                    "It guarantees that a website is not malicious",
                    "It encrypts traffic in transit but does not prove a "
                    "site is trustworthy",
                    "It hides all data from the website operator",
                    "It works only on port 80",
                ],
                "It encrypts traffic in transit but does not prove a "
                "site is trustworthy",
                "HTTPS protects the connection. A malicious site can also "
                "use HTTPS with a valid certificate.",
            ),
        ],
    },
]
