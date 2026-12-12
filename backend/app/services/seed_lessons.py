from sqlalchemy import select

# Registers every model so relationship names resolve (see seed_learning.py).
import app.db.base  # noqa: F401
from app.db.session import SessionLocal
from app.models.learning import Lesson
from app.models.lesson_content import (
    ContentBlockType,
    ContentLevel,
    LessonContentBlock,
    LessonVariant,
)
from app.services.seed_common import find_module, run_command
from app.services.seed_demo_content import DEMO_LESSONS


# The module is found by its title (inside the course set in seed_common), not
# by a UUID, because a UUID differs in every database.
MODULE_TITLE = "Computer Fundamentals"

LESSON_SLUG = "understanding-how-computers-work"


LESSON_VARIANTS = {
    ContentLevel.BEGINNER: {
        "estimated_minutes": 20,
        "blocks": [
            {
                "block_type": ContentBlockType.TEXT,
                "title": "What is a computer?",
                "content": {
                    "body": (
                        "A computer is an electronic device that accepts "
                        "input, processes information, stores data and "
                        "produces output. Think of it as a system that "
                        "follows instructions to perform tasks."
                    ),
                    "key_concept": ("Input → Processing → Output → Storage"),
                    "example": (
                        "When you type a calculation into a calculator, "
                        "your input is processed and the result is displayed."
                    ),
                },
                "sequence_order": 1,
            },
            {
                "block_type": ContentBlockType.TEXT,
                "title": "Hardware and software",
                "content": {
                    "body": (
                        "Hardware refers to the physical components "
                        "of a computer, such as the keyboard, processor, "
                        "memory and storage drive. Software refers to "
                        "the programs and instructions that tell the "
                        "hardware what to do."
                    ),
                    "examples": {
                        "hardware": ["CPU", "RAM", "Keyboard", "SSD"],
                        "software": [
                            "Operating system",
                            "Web browser",
                            "Text editor",
                        ],
                    },
                },
                "sequence_order": 2,
            },
            {
                "block_type": ContentBlockType.INTERACTIVE,
                "title": "Check your understanding",
                "content": {
                    "interaction": "multiple_choice",
                    "question": (
                        "Which component temporarily stores data "
                        "currently being used by the computer?"
                    ),
                    "options": [
                        "SSD",
                        "RAM",
                        "Keyboard",
                        "Monitor",
                    ],
                    "correct_answer": "RAM",
                    "explanation": (
                        "RAM temporarily holds data and instructions "
                        "that the CPU needs while programs are running."
                    ),
                },
                "sequence_order": 3,
            },
        ],
    },
    ContentLevel.INTERMEDIATE: {
        "estimated_minutes": 25,
        "blocks": [
            {
                "block_type": ContentBlockType.TEXT,
                "title": "The computer processing cycle",
                "content": {
                    "body": (
                        "A computer processes instructions through a "
                        "sequence of operations. Input devices provide "
                        "data, the CPU executes instructions, memory "
                        "holds active data, and output devices present "
                        "the results. Storage preserves data beyond "
                        "the current session."
                    ),
                    "key_concepts": [
                        "Input and output devices",
                        "CPU instruction execution",
                        "Primary memory",
                        "Persistent storage",
                    ],
                    "example": (
                        "Opening a file involves retrieving stored data, "
                        "loading it into memory and allowing applications "
                        "to process and display it."
                    ),
                },
                "sequence_order": 1,
            },
            {
                "block_type": ContentBlockType.TEXT,
                "title": "CPU, RAM and storage",
                "content": {
                    "body": (
                        "The CPU executes program instructions and "
                        "performs arithmetic and logical operations. "
                        "RAM provides fast, temporary working memory. "
                        "Storage devices such as SSDs retain data even "
                        "when the computer is powered off."
                    ),
                    "comparison": {
                        "CPU": "Executes instructions",
                        "RAM": "Holds active data temporarily",
                        "SSD": "Stores data persistently",
                    },
                    "important_distinction": (
                        "RAM is volatile memory, while SSD storage is non-volatile."
                    ),
                },
                "sequence_order": 2,
            },
            {
                "block_type": ContentBlockType.INTERACTIVE,
                "title": "Apply your understanding",
                "content": {
                    "interaction": "multiple_choice",
                    "question": (
                        "A computer loses the contents of its working "
                        "memory after power is removed. Which component "
                        "is being described?"
                    ),
                    "options": [
                        "SSD",
                        "RAM",
                        "CPU cache only",
                        "Power supply",
                    ],
                    "correct_answer": "RAM",
                    "explanation": (
                        "RAM is volatile memory, meaning its contents "
                        "are not retained when power is removed."
                    ),
                },
                "sequence_order": 3,
            },
        ],
    },
    ContentLevel.ADVANCED: {
        "estimated_minutes": 30,
        "blocks": [
            {
                "block_type": ContentBlockType.TEXT,
                "title": "Computer architecture and execution",
                "content": {
                    "body": (
                        "A computer system coordinates processor "
                        "execution, memory access and input/output "
                        "operations. The CPU fetches instructions, "
                        "decodes them and executes them. Registers and "
                        "cache provide fast storage close to the "
                        "processor, while main memory holds active "
                        "program data."
                    ),
                    "key_concepts": [
                        "Fetch-decode-execute cycle",
                        "CPU registers",
                        "Cache hierarchy",
                        "Main memory",
                        "Input/output operations",
                    ],
                    "security_relevance": (
                        "Understanding memory and execution helps "
                        "explain vulnerabilities involving memory "
                        "corruption, process isolation and resource "
                        "management."
                    ),
                },
                "sequence_order": 1,
            },
            {
                "block_type": ContentBlockType.TEXT,
                "title": "Operating systems and processes",
                "content": {
                    "body": (
                        "An operating system manages hardware resources "
                        "and provides services to applications. A process "
                        "is an executing instance of a program. The "
                        "operating system manages process scheduling, "
                        "virtual memory, files and access permissions."
                    ),
                    "key_concepts": {
                        "process": "An executing program instance",
                        "virtual_memory": (
                            "An abstraction that gives processes "
                            "their own virtual address spaces"
                        ),
                        "permissions": ("Rules controlling access to system resources"),
                    },
                    "security_relevance": (
                        "Process isolation and access controls help "
                        "prevent one application from freely accessing "
                        "another application's resources."
                    ),
                },
                "sequence_order": 2,
            },
            {
                "block_type": ContentBlockType.INTERACTIVE,
                "title": "Analyse a system scenario",
                "content": {
                    "interaction": "multiple_choice",
                    "question": (
                        "Why does an operating system provide separate "
                        "virtual address spaces to processes?"
                    ),
                    "options": [
                        "To eliminate the need for RAM",
                        "To isolate process memory and manage access",
                        "To make every process execute on a separate CPU",
                        "To permanently store process instructions",
                    ],
                    "correct_answer": ("To isolate process memory and manage access"),
                    "explanation": (
                        "Virtual address spaces provide memory isolation "
                        "between processes and allow the operating system "
                        "to control access to memory."
                    ),
                },
                "sequence_order": 3,
            },
        ],
    },
}


# The lesson that existed before the demo content was added, followed by the
# demo lessons. Each entry names its module by title.
LESSONS = [
    {
        "module_title": MODULE_TITLE,
        "lesson": {
            "title": "Understanding How Computers Work",
            "slug": LESSON_SLUG,
            "short_description": (
                "Explore computer hardware, software, "
                "processing, memory and operating systems."
            ),
            "content": (
                "Learn how computer systems accept input, "
                "process instructions, manage memory, store "
                "information and execute programs."
            ),
            "sequence_order": 1,
            "estimated_minutes": 25,
        },
        "variants": LESSON_VARIANTS,
    },
    *DEMO_LESSONS,
]


def ensure_lesson(db, module, lesson_data, variants):
    """Add a lesson, its variants and its blocks if they are missing.

    Nothing that already exists is changed or deleted, so a lesson edited in
    the database keeps its edits when the seed runs again.
    """
    lesson = db.scalar(
        select(Lesson).where(
            Lesson.module_id == module.id,
            Lesson.slug == lesson_data["slug"],
        )
    )

    if lesson is None:
        lesson = Lesson(
            module_id=module.id,
            is_published=True,
            **lesson_data,
        )

        db.add(lesson)
        db.flush()

        print(f"Created lesson: {lesson.title}")
    else:
        print(f"Lesson already exists: {lesson.title}")

    for level, variant_data in variants.items():
        variant = db.scalar(
            select(LessonVariant).where(
                LessonVariant.lesson_id == lesson.id,
                LessonVariant.level == level,
            )
        )

        if variant is None:
            variant = LessonVariant(
                lesson_id=lesson.id,
                level=level,
                estimated_minutes=variant_data["estimated_minutes"],
                is_published=True,
            )

            db.add(variant)
            db.flush()

            print(f"  Created {level.value} variant.")
        else:
            print(f"  {level.value} variant already exists.")

        existing_orders = set(
            db.scalars(
                select(LessonContentBlock.sequence_order).where(
                    LessonContentBlock.variant_id == variant.id
                )
            ).all()
        )

        for block_data in variant_data["blocks"]:
            if block_data["sequence_order"] in existing_orders:
                continue

            block = LessonContentBlock(
                variant_id=variant.id,
                block_type=block_data["block_type"],
                title=block_data["title"],
                content=block_data["content"],
                sequence_order=block_data["sequence_order"],
            )

            db.add(block)


def seed_lessons():
    with SessionLocal() as db:
        try:
            for entry in LESSONS:
                module = find_module(db, entry["module_title"])
                ensure_lesson(db, module, entry["lesson"], entry["variants"])

            db.commit()
            print("Lesson seeding completed successfully!")

        except Exception:
            db.rollback()
            raise


if __name__ == "__main__":
    run_command(seed_lessons)
