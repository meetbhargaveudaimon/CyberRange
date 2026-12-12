from sqlalchemy import select

# Registers every model so relationship names resolve (see seed_learning.py).
import app.db.base  # noqa: F401
from app.db.session import SessionLocal
from app.models.learning import LearningPath, Course, Module
from app.services.seed_common import run_command


CURRICULUM = {
    "ethical-hacking": [
        {
            "title": "Cybersecurity Foundations",
            "slug": "cybersecurity-foundations",
            "description": "Understand computer systems, networks, Linux and core security principles.",
            "modules": [
                (
                    "Computer Fundamentals",
                    "Understand hardware, operating systems, processes and files.",
                    60,
                ),
                (
                    "Networking Fundamentals",
                    "Learn IP addressing, ports, protocols and network communication.",
                    90,
                ),
                (
                    "Linux Fundamentals",
                    "Learn Linux commands, permissions, filesystems and processes.",
                    90,
                ),
                (
                    "Cybersecurity Fundamentals",
                    "Explore security principles, threats, vulnerabilities and risk.",
                    75,
                ),
            ],
        },
        {
            "title": "Reconnaissance & Enumeration",
            "slug": "reconnaissance-enumeration",
            "description": "Learn structured information gathering and network discovery.",
            "modules": [
                (
                    "Introduction to Reconnaissance",
                    "Understand passive and active information gathering.",
                    60,
                ),
                (
                    "OSINT Fundamentals",
                    "Explore publicly available information and responsible OSINT methods.",
                    75,
                ),
                (
                    "Network Discovery",
                    "Understand hosts, ports and network scanning.",
                    90,
                ),
                (
                    "Service Enumeration",
                    "Identify and interpret services running on network systems.",
                    90,
                ),
            ],
        },
        {
            "title": "Web Application Security",
            "slug": "web-application-security",
            "description": "Understand web technologies and common application vulnerabilities.",
            "modules": [
                (
                    "Web Technology Fundamentals",
                    "Learn HTTP, HTTPS, requests, responses and web architecture.",
                    75,
                ),
                (
                    "Authentication and Sessions",
                    "Understand authentication, authorization and session management.",
                    75,
                ),
                (
                    "Injection Vulnerabilities",
                    "Study SQL injection and other injection vulnerabilities in controlled environments.",
                    90,
                ),
                (
                    "Cross-Site Scripting",
                    "Understand reflected, stored and DOM-based XSS.",
                    90,
                ),
                (
                    "Access Control Security",
                    "Study IDOR, privilege escalation and access-control failures.",
                    90,
                ),
            ],
        },
        {
            "title": "Vulnerability Assessment",
            "slug": "vulnerability-assessment",
            "description": "Learn to identify, validate and prioritize security weaknesses.",
            "modules": [
                (
                    "Vulnerability Assessment Fundamentals",
                    "Understand vulnerability assessment methodologies.",
                    60,
                ),
                (
                    "Security Scanning",
                    "Learn the principles of automated vulnerability scanning.",
                    90,
                ),
                (
                    "Vulnerability Validation",
                    "Validate findings and distinguish genuine vulnerabilities from false positives.",
                    90,
                ),
                (
                    "Risk and Severity Assessment",
                    "Understand impact, likelihood and vulnerability prioritization.",
                    75,
                ),
            ],
        },
        {
            "title": "Penetration Testing & Reporting",
            "slug": "penetration-testing-reporting",
            "description": "Apply controlled testing methods and communicate security findings professionally.",
            "modules": [
                (
                    "Penetration Testing Methodology",
                    "Understand the phases and rules of an authorized assessment.",
                    75,
                ),
                (
                    "Controlled Security Testing",
                    "Apply testing techniques in isolated practice environments.",
                    120,
                ),
                (
                    "Evidence Collection",
                    "Document findings, reproduce issues and collect relevant evidence.",
                    60,
                ),
                (
                    "Remediation and Reporting",
                    "Prepare professional reports with practical remediation guidance.",
                    90,
                ),
            ],
        },
    ],
}


def seed_curriculum():
    with SessionLocal() as db:
        for path_slug, courses_data in CURRICULUM.items():
            learning_path = db.scalar(
                select(LearningPath).where(LearningPath.slug == path_slug)
            )

            if learning_path is None:
                print(f"Learning path not found: {path_slug}")
                continue

            for course_data in courses_data:
                course = db.scalar(
                    select(Course).where(
                        Course.learning_path_id == learning_path.id,
                        Course.slug == course_data["slug"],
                    )
                )

                if course is None:
                    course = Course(
                        learning_path_id=learning_path.id,
                        title=course_data["title"],
                        slug=course_data["slug"],
                        description=course_data["description"],
                        sequence_order=courses_data.index(course_data) + 1,
                        is_published=True,
                    )
                    db.add(course)
                    db.flush()
                    print(f"Added course: {course.title}")

                for module_order, module_data in enumerate(
                    course_data["modules"], start=1
                ):
                    title, description, estimated_minutes = module_data

                    existing_module = db.scalar(
                        select(Module).where(
                            Module.course_id == course.id,
                            Module.title == title,
                        )
                    )

                    if existing_module:
                        continue

                    module = Module(
                        course_id=course.id,
                        title=title,
                        description=description,
                        sequence_order=module_order,
                        estimated_minutes=estimated_minutes,
                        is_published=True,
                    )

                    db.add(module)
                    print(f"  Added module: {title}")

        db.commit()
        print("Curriculum seeding completed.")


if __name__ == "__main__":
    run_command(seed_curriculum)
