"""Popula o banco com itens DEMO fictícios: `uv run python -m app.seed [--force]`."""
import sys
from datetime import date, timedelta

from sqlalchemy import func, select

from app.ai.base import RawItem
from app.db import SessionLocal, init_db
from app.models import Item, utcnow
from app.services import build_item

DEMO_JOURNAL = "Demo — dados fictícios"
URL = "https://pubmed.ncbi.nlm.nih.gov/?term=artificial+intelligence"

DEMOS = [
    ("Prospective multicenter validation of a deep learning model for chest radiograph triage",
     "Background: Chest radiograph backlogs delay care. Methods: We prospectively enrolled 4,200 patients across five hospitals and externally validated a deep learning triage model on radiograph images. Results: Sensitivity for critical findings was 94%. Conclusions: The tool may shorten reporting times."),
    ("Large language models for summarizing discharge notes: a randomized evaluation",
     "Large language model summaries of discharge notes were compared with clinician summaries in a randomized reader study with 120 participants. Generative AI drafts were rated acceptable in most cases, though omissions occurred."),
    ("Machine learning to predict atrial fibrillation from single-lead ECG in primary care in Brazil",
     "We trained a model on electrocardiogram recordings from a Brazil primary care network and tested it on an independent cohort. Heart rhythm classification reached an AUC of 0.91."),
    ("Algorithmic bias in dermatology image classifiers across skin tones",
     "This study audits fairness and bias of dermoscopy classifiers. Performance dropped for darker skin tones; we discuss regulation, transparency and governance of medical AI."),
    ("AI-assisted detection of lung nodules on CT: a systematic review and meta-analysis",
     "A systematic review and meta-analysis of 38 studies on computed tomography imaging and AI detection of lung cancer nodules. Pooled sensitivity was high but heterogeneity was substantial."),
    ("ChatGPT as a study aid for medical students: perceptions and exam performance",
     "In this cross-sectional survey of 310 medical students, we examined the use of chatbot tools in medical education and curriculum design. Students reported benefits and concerns about accuracy."),
    ("Chatbot-delivered cognitive behavioral support for depression and anxiety",
     "A pilot trial of a conversational agent for mental health support. Participants with depression and anxiety symptoms showed modest improvement; sample size was small."),
    ("Predicting emergency department crowding with machine learning for hospital workflow planning",
     "We developed a model to forecast emergency department triage load and optimize scheduling and resource allocation in a health system."),
    ("Genomic variant prioritization with deep learning for rare disease diagnosis",
     "A deep learning approach to sequencing data and variant interpretation supporting precision medicine in rare genetic disease cohorts of 850 patients."),
    ("Foundation model for histopathology slides in breast cancer subtyping",
     "A foundation model trained on pathology slide images for tumor classification in breast cancer, with external validation on three independent datasets."),
    ("Implementation of AI scribes in Unified Health System (SUS) clinics: workflow and documentation burden",
     "We describe a pilot of ambient documentation tools reducing documentation burden in SUS primary care clinics in Brazil. Electronic health record integration was a key challenge."),
    ("Narrative perspectives on AI in healthcare",
     ""),
]


def seed(force: bool = False) -> int:
    init_db()
    with SessionLocal() as db:
        if not force and db.scalar(select(func.count(Item.id))):
            print("Tabela de itens não está vazia; use --force para inserir os dados demo mesmo assim.")
            return 0
        existing = set(db.scalars(select(Item.source_id).where(Item.source == "pubmed")))
        now = utcnow()
        added = 0
        for i, (title, abstract) in enumerate(DEMOS, 1):
            sid = f"demo-{i:03d}"
            if sid in existing:
                continue
            raw = RawItem("pubmed", sid, URL, title, abstract, ["Silva A", "Souza B", "Oliveira C"],
                          DEMO_JOURNAL, date.today() - timedelta(days=i * 3))
            # espalha em 3 semanas para o seletor de semana ter o que mostrar
            db.add(build_item(raw, collected_at=now - timedelta(weeks=0 if i <= 7 else 1 if i <= 10 else 2)))
            added += 1
        db.commit()
    print(f"{added} itens demo inseridos.")
    return added


if __name__ == "__main__":
    seed(force="--force" in sys.argv)
