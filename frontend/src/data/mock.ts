/**
 * MOCK DATA. Every export here maps to a backend endpoint (see src/data/README.md).
 * Keep the shapes stable so the pages only need their data source swapped.
 */
import type { Difficulty, Status } from '../components/ui';
import type { Proficiency } from '../lib/proficiency';

export const user = { name: 'Bhargav', level: 'Beginner', role: 'learner' as 'learner' | 'instructor' | 'admin' };

export const nextActivity = {
  id: 'net-intro',
  title: 'Introduction to Networking',
  path: 'Foundations',
  difficulty: 'Beginner' as Difficulty,
  minutes: 25,
  reason: 'Understand how devices communicate before beginning network security exercises.',
  xp: 40,
};

export interface Module {
  id: string;
  title: string;
  status: Status;
  objectives: string[];
  skills: string[];
  prerequisites: string[];
  activities: string[];
  assessment: string;
  /** Minutes to complete. */
  minutes?: number;
  /** XP for completing the module. */
  xp?: number;
  /** The one-time activity key that completes this module. Modules without one have no content yet. */
  completesWith?: string;
  /** Where the learner goes to do it. */
  to?: string;
  /** Steps that can be tracked, in order. Each is complete when its key is in the learner's completed list. */
  trackedActivities?: TrackedActivity[];
}

export interface TrackedActivity { label: string; key: string; to: string; cta: string }
export interface Stage {
  id: string;
  name: string;
  description: string;
  progress: number;
  modules: Module[];
}

export const paths = ['Foundations', 'Ethical Hacking', 'Defensive Security', 'Digital Forensics', 'Cryptography'];
export const comingSoon = ['Digital Forensics', 'Cryptography'];

export const roadmap: Record<string, Stage[]> = {
  Foundations: [
    {
      id: 'f1', name: 'Stage 1 — Computer Fundamentals', description: 'How computers, operating systems and files work.', progress: 100,
      modules: [
        { id: 'm1', title: 'How Computers Work', status: 'Completed', objectives: ['Explain CPU, memory and storage'], skills: ['Computer Fundamentals'], prerequisites: [], activities: ['Lesson', 'Knowledge check'], assessment: 'Quiz (70% to pass)', minutes: 20, xp: 40, completesWith: 'lesson:m1' },
        { id: 'm2', title: 'Operating Systems Basics', status: 'Completed', objectives: ['Describe processes and file systems'], skills: ['Computer Fundamentals'], prerequisites: ['How Computers Work'], activities: ['Lesson', 'Guided exercise'], assessment: 'Quiz (70% to pass)', minutes: 25, xp: 40, completesWith: 'lesson:m2' },
      ],
    },
    {
      id: 'f2', name: 'Stage 2 — Networking & Linux', description: 'The two skills every security learner needs.', progress: 35,
      modules: [
        { id: 'm3', title: 'Introduction to Networking', status: 'In Progress', objectives: ['Explain IP, ports and protocols', 'Describe how DNS and HTTP work'], skills: ['Networking'], prerequisites: ['Operating Systems Basics'], activities: ['Lesson', 'Video', 'Knowledge check'], assessment: 'Quiz (70% to pass)', minutes: 25, xp: 40, completesWith: 'quiz:net-intro', to: '/app/academy/lesson',
          trackedActivities: [
            { label: 'What is a network?', key: 'lesson-part:1', to: '/app/academy/lesson', cta: 'Continue lesson' },
            { label: 'IP addresses and ports', key: 'lesson-part:2', to: '/app/academy/lesson', cta: 'Continue lesson' },
            { label: 'DNS and HTTP', key: 'lesson-part:3', to: '/app/academy/lesson', cta: 'Continue lesson' },
            { label: 'Module quiz', key: 'quiz:net-intro', to: '/app/quiz', cta: 'Take the quiz' },
          ] },
        { id: 'm4', title: 'Linux Command Line', status: 'Available', objectives: ['Navigate the file system', 'Use core commands'], skills: ['Linux'], prerequisites: ['Operating Systems Basics'], activities: ['Lesson', 'Lab: Linux Basics'], assessment: 'Practical lab', minutes: 30, xp: 80, completesWith: 'lab:linux-basics', to: '/app/labs/linux-basics',
          trackedActivities: [{ label: 'Lab: Linux Basics', key: 'lab:linux-basics', to: '/app/labs/linux-basics', cta: 'Open lab' }] },
        { id: 'm5', title: 'Network Protocols in Depth', status: 'Locked', objectives: ['Analyse TCP/UDP traffic'], skills: ['Networking'], prerequisites: ['Introduction to Networking'], activities: ['Lesson', 'Lab'], assessment: 'Quiz + lab' },
      ],
    },
    {
      id: 'f3', name: 'Stage 3 — Security Fundamentals', description: 'Core security concepts and vocabulary.', progress: 0,
      modules: [
        { id: 'm6', title: 'The CIA Triad & Threats', status: 'Locked', objectives: ['Define confidentiality, integrity, availability'], skills: ['Security Fundamentals'], prerequisites: ['Introduction to Networking', 'Linux Command Line'], activities: ['Lesson', 'Quiz'], assessment: 'Quiz (70% to pass)' },
      ],
    },
  ],
  'Ethical Hacking': [
    {
      id: 'e1', name: 'Stage 1 — Reconnaissance', description: 'Learn how attackers gather information — legally and in controlled labs.', progress: 0,
      modules: [
        { id: 'e-m1', title: 'Footprinting & Scanning', status: 'Locked', objectives: ['Use scanning tools in a lab'], skills: ['Ethical Hacking'], prerequisites: ['Network Protocols in Depth', 'Linux Command Line'], activities: ['Lesson', 'Lab: Network Scanning'], assessment: 'Practical lab' },
      ],
    },
  ],
  'Defensive Security': [
    {
      id: 'd1', name: 'Stage 1 — Monitoring Basics', description: 'Read logs and recognise suspicious activity.', progress: 0,
      modules: [
        { id: 'd-m1', title: 'Log Analysis', status: 'Locked', objectives: ['Read system and web server logs'], skills: ['Defensive Security'], prerequisites: ['Linux Command Line'], activities: ['Lesson', 'Lab: Log Investigation'], assessment: 'Practical lab' },
      ],
    },
  ],
};

export interface Lab {
  id: string; title: string; description: string; path: string; difficulty: Difficulty; minutes: number; skills: string[]; available: boolean; prerequisite?: string;
}
export const labs: Lab[] = [
  { id: 'linux-basics', title: 'Linux Basics', description: 'Practise core commands in a disposable Linux container.', path: 'Foundations', difficulty: 'Beginner', minutes: 30, skills: ['Linux'], available: true },
  { id: 'web-vuln', title: 'Intro to Web Vulnerabilities', description: 'Find and understand common web flaws in an isolated training app.', path: 'Ethical Hacking', difficulty: 'Intermediate', minutes: 45, skills: ['Ethical Hacking'], available: false, prerequisite: 'Complete "Linux Command Line" first' },
  { id: 'log-invest', title: 'Log Investigation', description: 'Trace a simulated incident through server logs.', path: 'Defensive Security', difficulty: 'Intermediate', minutes: 40, skills: ['Defensive Security'], available: false, prerequisite: 'Complete "Linux Command Line" first' },
];

export interface Challenge {
  id: string; title: string; category: string; difficulty: Difficulty; points: number; solved: boolean; scenario: string; hint: string; format: string; flag: string;
}
export const challenges: Challenge[] = [
  { id: 'c1', title: 'Hidden in Plain Sight', category: 'Linux', difficulty: 'Beginner', points: 50, solved: true, scenario: 'A file on a training server holds a secret.', hint: 'Hidden files start with a dot.', format: 'CR{...}', flag: 'CR{dotfiles_rule}' },
  { id: 'c2', title: 'Port Detective', category: 'Networking', difficulty: 'Beginner', points: 75, solved: false, scenario: 'Which well-known port does HTTPS use by default?', hint: 'It is a three-digit number.', format: 'CR{port_number}', flag: 'CR{443}' },
  { id: 'c3', title: 'Caesar Says', category: 'Cryptography', difficulty: 'Beginner', points: 100, solved: false, scenario: 'Decode "FU{fdhvdu_lv_ohdvwhg}" — it was shifted by 3.', hint: 'Shift each letter back by three.', format: 'CR{...}', flag: 'CR{caesar_is_leasted}' },
  { id: 'c4', title: 'Form Follows Function', category: 'Web Security', difficulty: 'Intermediate', points: 150, solved: false, scenario: 'Inspect how a login form validates input.', hint: 'Developer tools are your friend.', format: 'CR{...}', flag: 'CR{validate_server_side}' },
  { id: 'c5', title: 'Read the Signs', category: 'General Security', difficulty: 'Intermediate', points: 125, solved: false, scenario: 'Spot the phishing indicators in a sample email.', hint: 'Check the sender domain.', format: 'CR{...}', flag: 'CR{spoofed_domain}' },
];

/** A skill rises when learners demonstrate it: `key` is a completed-activity key or `flag:<challengeId>`. */
export interface SkillRaise { key: string; to: Proficiency; evidence: string; next: string }
export interface SkillDef { name: string; level: Proficiency; evidence: string; next: string; raises?: SkillRaise[] }

export const skillGroups: { category: string; skills: SkillDef[] }[] = [
  { category: 'Computer Fundamentals', skills: [
    { name: 'Hardware & OS concepts', level: 'Demonstrated', evidence: 'Quiz: 86%', next: 'Try the OS guided exercise' },
  ] },
  { category: 'Networking', skills: [
    { name: 'IP & protocols', level: 'Practising', evidence: 'Lesson in progress', next: 'Pass the Networking quiz', raises: [
      { key: 'quiz:net-intro', to: 'Demonstrated', evidence: 'Networking quiz passed', next: 'Capture the Port Detective flag' },
      { key: 'flag:c2', to: 'Proficient', evidence: 'Quiz passed and Port Detective flag captured', next: 'Keep practising with harder challenges' },
    ] },
  ] },
  { category: 'Linux', skills: [
    { name: 'Command line', level: 'Introduced', evidence: 'No practical evidence yet', next: 'Capture the Hidden in Plain Sight flag', raises: [
      { key: 'flag:c1', to: 'Practising', evidence: 'Hidden in Plain Sight flag captured', next: 'Complete the Linux Basics lab' },
      { key: 'lab:linux-basics', to: 'Demonstrated', evidence: 'Linux Basics lab completed', next: 'Keep practising with harder labs' },
    ] },
  ] },
  { category: 'Security Fundamentals', skills: [
    { name: 'Core concepts', level: 'Not Started', evidence: 'No evidence yet', next: 'Capture the Read the Signs flag', raises: [
      { key: 'flag:c5', to: 'Introduced', evidence: 'Read the Signs flag captured', next: 'Complete more security challenges' },
    ] },
  ] },
  { category: 'Ethical Hacking', skills: [{ name: 'Reconnaissance', level: 'Not Started', evidence: '—', next: 'Unlocks after Foundations' }] },
  { category: 'Defensive Security', skills: [{ name: 'Log analysis', level: 'Not Started', evidence: '—', next: 'Unlocks after Foundations' }] },
];

export const missions = [
  { id: 'ms1', title: 'The Suspicious Login', status: 'Planned', difficulty: 'Beginner' as Difficulty, skills: ['Defensive Security', 'Linux'], text: 'Investigate unusual sign-ins reported by a small company.' },
  { id: 'ms2', title: 'Open Door', status: 'Planned', difficulty: 'Intermediate' as Difficulty, skills: ['Networking', 'Ethical Hacking'], text: 'Assess a training network and recommend fixes.' },
];

export const quiz = {
  title: 'Introduction to Networking — Quiz',
  passMark: 70,
  questions: [
    { q: 'Which protocol translates domain names into IP addresses?', options: ['HTTP', 'DNS', 'FTP', 'SMTP'], answer: 1, why: 'DNS maps human-readable names to IP addresses.' },
    { q: 'What is the default port for HTTPS?', options: ['80', '22', '443', '25'], answer: 2, why: 'HTTPS uses TCP port 443 by default.' },
    { q: 'An IP address identifies…', options: ['A website', 'A device on a network', 'A user password', 'A file type'], answer: 1, why: 'IP addresses identify network interfaces, i.e. devices.' },
  ],
};
