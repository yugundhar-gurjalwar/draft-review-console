"""Small synthetic seed data. All policies and tickets are invented for this demo."""

POLICIES = [
    ("POL-FIN-2026-001", "Financial aid appeal window",
     "Students may appeal a financial aid decision within 30 days of the decision letter by submitting the appeal form to the Financial Aid Office.",
     "2026-01-01", "current"),
    ("POL-FIN-2025-001", "Financial aid appeal window (2025 version)",
     "Students may appeal a financial aid decision within 14 days of the decision letter.",
     "2025-01-01", "expired"),
    ("POL-REG-2026-001", "Course add/drop deadline",
     "Students may add or drop a course without penalty until the end of week 2 of the term. After that a withdrawal grade is recorded.",
     "2026-01-01", "current"),
    ("POL-REG-2026-002", "Registration holds",
     "A registration hold must be cleared with the office that placed it. The Registrar cannot remove a hold placed by another office.",
     "2026-01-01", "current"),
    ("POL-IT-2026-001", "Password reset",
     "Passwords can be reset at the self-service portal. If the portal is unavailable, the IT Helpdesk verifies identity before issuing a temporary password.",
     "2026-01-01", "current"),
    ("POL-IT-2026-002", "Wi-Fi access for visitors",
     "Visitors receive guest Wi-Fi access valid for 24 hours, requested through the front desk.",
     "2026-01-01", "current"),
    ("POL-ACC-2026-001", "Exam accommodations",
     "Students with approved accommodations must submit an exam accommodation request at least 7 days before the exam date.",
     "2026-01-01", "current"),
    ("POL-ACC-2026-002", "Accessible course materials",
     "Instructors provide accessible versions of course materials within 5 working days of an approved request.",
     "2026-01-01", "current"),
]

# (title, body, category, priority, policy_id)
ITEMS = [
    ("Appeal deadline for aid decision", "I got my aid decision letter 20 days ago. Can I still appeal?", "financial_aid", "urgent", "POL-FIN-2026-001"),
    ("How long do I have to appeal aid?", "How many days do I have to appeal my financial aid decision?", "financial_aid", "normal", "POL-FIN-2025-001"),
    ("Drop a course after week 2", "I want to drop a course in week 4. Will it show on my record?", "registration", "normal", "POL-REG-2026-001"),
    ("Registration hold from the library", "There is a hold on my account and I cannot register. Can the registrar remove it?", "registration", "urgent", "POL-REG-2026-002"),
    ("Cannot log in, portal is down", "I forgot my password and the reset portal is not loading.", "it", "urgent", "POL-IT-2026-001"),
    ("Guest Wi-Fi for a speaker", "We have a guest speaker next week. How does she get Wi-Fi?", "it", "normal", "POL-IT-2026-002"),
    ("Exam accommodation timing", "My exam is in 3 days. Can I still request my accommodation?", "accessibility", "urgent", "POL-ACC-2026-001"),
    ("Accessible slides for lecture", "Please share an accessible version of the week 3 slides.", "accessibility", "normal", "POL-ACC-2026-002"),
]


def seed_if_empty(conn) -> None:
    if conn.execute("SELECT COUNT(*) FROM policies").fetchone()[0]:
        return
    conn.executemany(
        "INSERT INTO policies (policy_id, title, body, effective_date, status) VALUES (?,?,?,?,?)", POLICIES
    )
    conn.executemany(
        "INSERT INTO items (title, body, category, priority, policy_id) VALUES (?,?,?,?,?)", ITEMS
    )
