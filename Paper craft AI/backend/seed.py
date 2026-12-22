"""Idempotent seed script with sample academic questions for Paper Craft AI.

Run directly from the backend folder:
    python seed.py
"""

from sqlalchemy import func
from sqlalchemy.orm import Session

from database import SessionLocal, init_db
from models import Question

SAMPLE_QUESTIONS = [
    # --- Data Structures | Unit 1 | 5 Marks | Medium (5 questions -> supports swap & DB-only) ---
    {
        "subject": "Data Structures",
        "unit": "Unit 1",
        "marks": 5,
        "difficulty": "Medium",
        "question": "Compare static arrays and dynamic arrays in terms of memory allocation, resizing cost, and cache locality.",
        "answer": (
            "Static arrays allocate a fixed contiguous block at compile time with O(1) access and no resizing overhead. "
            "Dynamic arrays double capacity when full, giving amortized O(1) append with occasional O(n) copy overhead. "
            "Both store elements contiguously, providing strong spatial cache locality."
        ),
    },
    {
        "subject": "Data Structures",
        "unit": "Unit 1",
        "marks": 5,
        "difficulty": "Medium",
        "question": "Explain the difference between time complexity and space complexity using Big-O notation with an example.",
        "answer": (
            "Time complexity measures how runtime grows with input size n, while space complexity measures auxiliary memory growth. "
            "For example, linear search takes O(n) time and O(1) space, whereas merge sort takes O(n log n) time and O(n) auxiliary space."
        ),
    },
    {
        "subject": "Data Structures",
        "unit": "Unit 1",
        "marks": 5,
        "difficulty": "Medium",
        "question": "Differentiate between a singly linked list and a doubly linked list with respect to insertion, deletion, and memory overhead.",
        "answer": (
            "A singly linked list stores data and one next pointer per node, using less memory but requiring traversal to find the predecessor during deletion. "
            "A doubly linked list adds a prev pointer, enabling O(1) deletion when the node reference is known and bidirectional traversal at the cost of extra memory."
        ),
    },
    {
        "subject": "Data Structures",
        "unit": "Unit 1",
        "marks": 5,
        "difficulty": "Medium",
        "question": "How is a circular linked list different from a linear linked list? State two practical applications of circular linked lists.",
        "answer": (
            "In a circular linked list, the last node points back to the head instead of NULL, allowing continuous traversal from any node. "
            "Applications include round-robin CPU scheduling and circular buffer/playlist implementations."
        ),
    },
    {
        "subject": "Data Structures",
        "unit": "Unit 1",
        "marks": 5,
        "difficulty": "Medium",
        "question": "Trace the steps to reverse a singly linked list iteratively and state its time and space complexity.",
        "answer": (
            "Maintain three pointers: prev (NULL), curr (head), and next. In each iteration, save next = curr.next, redirect curr.next = prev, "
            "advance prev = curr and curr = next. When curr is NULL, prev is the new head. Time: O(n), Space: O(1)."
        ),
    },
    # --- Data Structures | Unit 1 | 2 Marks | Easy (4 questions) ---
    {
        "subject": "Data Structures",
        "unit": "Unit 1",
        "marks": 2,
        "difficulty": "Easy",
        "question": "Define an Abstract Data Type (ADT) and give one example.",
        "answer": "An ADT specifies a data model and the operations allowed on it without exposing implementation details. Example: Stack ADT (push, pop, peek).",
    },
    {
        "subject": "Data Structures",
        "unit": "Unit 1",
        "marks": 2,
        "difficulty": "Easy",
        "question": "What is the time complexity of accessing the k-th element in an array versus a linked list?",
        "answer": "Array access is O(1) using index arithmetic; linked list access is O(n) due to sequential pointer traversal.",
    },
    {
        "subject": "Data Structures",
        "unit": "Unit 1",
        "marks": 2,
        "difficulty": "Easy",
        "question": "State the difference between best-case, average-case, and worst-case analysis.",
        "answer": "Best-case uses the most favorable input, average-case measures expected performance across inputs, and worst-case bounds the maximum resource usage for any input of size n.",
    },
    {
        "subject": "Data Structures",
        "unit": "Unit 1",
        "marks": 2,
        "difficulty": "Easy",
        "question": "What is a sentinel (dummy) node in a linked list?",
        "answer": "A sentinel node is an extra placeholder node at the head or tail that simplifies edge-case logic during insertion and deletion.",
    },
    # --- Data Structures | Unit 1 | 10 Marks | Hard (2 questions -> ideal for AI fallback demo) ---
    {
        "subject": "Data Structures",
        "unit": "Unit 1",
        "marks": 10,
        "difficulty": "Hard",
        "question": "Prove using the potential method or aggregate analysis that appending n elements to a dynamic array that doubles in size runs in O(1) amortized time.",
        "answer": (
            "Starting at capacity 1, resizing occurs at sizes 1, 2, 4, ..., 2^k. Total copy cost for n appends is at most 1 + 2 + 4 + ... + n <= 2n, "
            "plus n constant-time insertions, yielding total cost <= 3n. Dividing by n gives O(1) amortized time per append."
        ),
    },
    {
        "subject": "Data Structures",
        "unit": "Unit 1",
        "marks": 10,
        "difficulty": "Hard",
        "question": "Design an O(n) time, O(1) extra space algorithm to detect a cycle in a singly linked list and locate the cycle's starting node. Justify correctness.",
        "answer": (
            "Use Floyd's Tortoise and Hare pointers moving 1 and 2 steps. If they meet, a cycle exists. Reset one pointer to head and advance both by 1 step; "
            "because the distance from head to cycle start equals the remaining distance around the cycle modulo cycle length, they meet at the cycle entry."
        ),
    },
    # --- Data Structures | Unit 2 | 5 Marks | Medium (3 questions) ---
    {
        "subject": "Data Structures",
        "unit": "Unit 2",
        "marks": 5,
        "difficulty": "Medium",
        "question": "Convert the infix expression A + (B * C - D) / E into postfix notation showing stack states.",
        "answer": "Postfix expression: A B C * D - E / +. Operators are pushed respecting precedence and parentheses are popped when ')' is encountered.",
    },
    {
        "subject": "Data Structures",
        "unit": "Unit 2",
        "marks": 5,
        "difficulty": "Medium",
        "question": "Explain how a circular queue overcomes the false overflow problem of a linear array queue.",
        "answer": "A circular queue wraps front and rear indices modulo capacity, reusing freed slots at the beginning of the array whenever dequeue operations advance front.",
    },
    {
        "subject": "Data Structures",
        "unit": "Unit 2",
        "marks": 5,
        "difficulty": "Medium",
        "question": "Describe how two stacks can be used to implement a FIFO queue and analyze the amortized cost of enqueue and dequeue.",
        "answer": "Push new items onto stack_in (O(1)). On dequeue, if stack_out is empty, pop all items from stack_in onto stack_out, reversing order, then pop stack_out. Each element moves at most once, giving amortized O(1) per operation.",
    },
    # --- DBMS | Unit 1 | 5 Marks | Easy (4 questions) ---
    {
        "subject": "Database Management Systems",
        "unit": "Unit 1",
        "marks": 5,
        "difficulty": "Easy",
        "question": "Explain the three-schema architecture of a DBMS and how it supports data independence.",
        "answer": "The external, conceptual, and internal schemas separate user views, logical structure, and physical storage. Logical data independence shields views from conceptual changes; physical data independence shields the conceptual schema from storage changes.",
    },
    {
        "subject": "Database Management Systems",
        "unit": "Unit 1",
        "marks": 5,
        "difficulty": "Easy",
        "question": "Differentiate between primary key, candidate key, super key, and foreign key with brief examples.",
        "answer": "A super key uniquely identifies tuples; a candidate key is a minimal super key; the primary key is the chosen candidate key; a foreign key references a primary/unique key in another table to enforce referential integrity.",
    },
    {
        "subject": "Database Management Systems",
        "unit": "Unit 1",
        "marks": 5,
        "difficulty": "Easy",
        "question": "What are the advantages of using a DBMS over a traditional file-processing system?",
        "answer": "A DBMS reduces data redundancy, maintains consistency via constraints, supports concurrent multi-user access, provides backup/recovery, and enforces fine-grained security.",
    },
    {
        "subject": "Database Management Systems",
        "unit": "Unit 1",
        "marks": 5,
        "difficulty": "Easy",
        "question": "Define entity integrity and referential integrity constraints in relational databases.",
        "answer": "Entity integrity ensures primary key attributes cannot contain NULL values. Referential integrity ensures every non-NULL foreign key value matches an existing key value in the referenced relation.",
    },
    # --- DBMS | Unit 2 | 5 Marks | Hard (2 questions) ---
    {
        "subject": "Database Management Systems",
        "unit": "Unit 2",
        "marks": 5,
        "difficulty": "Hard",
        "question": "Distinguish between 3NF and BCNF and provide an example of a relation that is in 3NF but violates BCNF.",
        "answer": "BCNF requires every non-trivial functional dependency X -> Y to have a superkey on the left. 3NF relaxes this when Y is a prime attribute. Example: Enrollment(student, subject, teacher) with teacher -> subject and (student, subject) -> teacher is in 3NF but not BCNF.",
    },
    {
        "subject": "Database Management Systems",
        "unit": "Unit 2",
        "marks": 5,
        "difficulty": "Hard",
        "question": "Explain lossless-join decomposition and dependency preservation, stating why both properties matter during normalization.",
        "answer": "Lossless-join guarantees reconstructing the original relation without spurious tuples. Dependency preservation ensures constraints can be checked within individual tables without costly joins.",
    },
    # --- Operating Systems | Unit 1 | 5 Marks | Medium (4 questions) ---
    {
        "subject": "Operating Systems",
        "unit": "Unit 1",
        "marks": 5,
        "difficulty": "Medium",
        "question": "Compare user-level threads and kernel-level threads in terms of scheduling, blocking behavior, and context-switch overhead.",
        "answer": "User-level threads switch fast without kernel involvement, but a blocking system call can block the entire process. Kernel-level threads allow true multicore parallelism and independent blocking, with higher context-switch overhead.",
    },
    {
        "subject": "Operating Systems",
        "unit": "Unit 1",
        "marks": 5,
        "difficulty": "Medium",
        "question": "Describe the five-state process lifecycle model and the transitions triggered by scheduling and I/O events.",
        "answer": "States are New, Ready, Running, Waiting (Blocked), and Terminated. Admission moves New -> Ready; dispatch moves Ready -> Running; preemption moves Running -> Ready; I/O wait moves Running -> Waiting; I/O completion moves Waiting -> Ready.",
    },
    {
        "subject": "Operating Systems",
        "unit": "Unit 1",
        "marks": 5,
        "difficulty": "Medium",
        "question": "Explain what happens during a context switch and why excessive context switching degrades system throughput.",
        "answer": "The OS saves the current process's CPU registers, program counter, and PCB state, then loads the next process's state and switches address space mappings. Frequent switches waste CPU cycles on overhead and flush TLB/cache entries.",
    },
    {
        "subject": "Operating Systems",
        "unit": "Unit 1",
        "marks": 5,
        "difficulty": "Medium",
        "question": "Contrast monolithic kernels and microkernels, giving one benefit and one drawback of each.",
        "answer": "Monolithic kernels run services in kernel space for high performance but lower fault isolation. Microkernels keep only minimal IPC/scheduling in kernel space, improving modularity and security at the cost of IPC overhead.",
    },
]


def seed_database(db: Session) -> int:
    """Insert sample questions if they are not already present. Returns count inserted."""
    inserted = 0
    for item in SAMPLE_QUESTIONS:
        exists = (
            db.query(Question.id)
            .filter(
                func.lower(func.trim(Question.subject)) == item["subject"].lower(),
                func.lower(func.trim(Question.unit)) == item["unit"].lower(),
                func.lower(func.trim(Question.question)) == item["question"].strip().lower(),
            )
            .first()
        )
        if exists:
            continue
        db.add(
            Question(
                subject=item["subject"],
                unit=item["unit"],
                question=item["question"].strip(),
                answer=item["answer"].strip(),
                marks=item["marks"],
                difficulty=item["difficulty"],
                source="database",
                review_status="approved",
            )
        )
        inserted += 1

    if inserted > 0:
        db.commit()
    return inserted


if __name__ == "__main__":
    init_db()
    session = SessionLocal()
    try:
        count = seed_database(session)
        print(f"Seed complete. Inserted {count} new sample question(s).")
    finally:
        session.close()
