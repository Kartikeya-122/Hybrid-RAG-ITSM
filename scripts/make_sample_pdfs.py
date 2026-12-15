"""Generate the two sample PDF corpus files (so the repo has no opaque binaries).

Run: uv run python scripts/make_sample_pdfs.py
"""

from pathlib import Path

from fpdf import FPDF

OUT = Path(__file__).resolve().parent.parent / "data" / "corpus" / "reference"

DOCS = {
    "ref-service-lifecycle.pdf": [
        (
            "ITIL Service Lifecycle Overview",
            [
                "The service lifecycle has five stages: Strategy, Design, Transition, Operation and Continual Improvement.",
                "Incident, problem and request fulfilment belong to Operation. Change enablement and release belong to Transition.",
            ],
        ),
        (
            "Service Desk",
            [
                "The service desk is the single point of contact between users and IT. It logs, categorises and prioritises incidents and fulfils standard requests.",
                "Key measures include first contact resolution rate and average speed to answer.",
            ],
        ),
        (
            "Continual Improvement",
            [
                "Findings from post-incident reviews, problem records and SLA reports feed a continual improvement register. Each improvement has an owner and a target date.",
            ],
        ),
    ],
    "chg-change-calendar-guide.pdf": [
        (
            "Change Calendar Guide",
            [
                "The change calendar shows all scheduled changes and blackout windows. It is the first place to check before proposing a date.",
                "Changes are shown by planned start and end date. Overlapping changes to the same CI are highlighted as conflicts.",
            ],
        ),
        (
            "Booking a Slot",
            [
                "Standard changes may be booked directly. Normal changes must have an approved risk assessment before a slot is confirmed.",
                "The calendar is reviewed at the weekly CAB meeting every Wednesday at 10:00.",
            ],
        ),
    ],
}

for filename, sections in DOCS.items():
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    for heading, paragraphs in sections:
        pdf.set_font("Helvetica", "B", 14)
        pdf.multi_cell(0, 8, heading, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 11)
        for p in paragraphs:
            pdf.multi_cell(0, 6, p, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)
    pdf.output(str(OUT / filename))
    print("wrote", filename)
