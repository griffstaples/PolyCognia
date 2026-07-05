"""One-time migration: convert UserTopicRecord data to the new knowledge graph model.

Run from the backend directory:
    python -m app.migrate_knowledge
"""
from sqlmodel import Session, select
from app.database import engine
from app.models import (
    SQLModel, Topic, UserTopicRecord, QuizAttempt,
    KnowledgeNode, TopicConceptLink, UserKnowledge,
)


def migrate():
    # Ensure new tables exist
    SQLModel.metadata.create_all(engine)

    with Session(engine) as db:
        records = db.exec(select(UserTopicRecord)).all()
        if not records:
            print("No UserTopicRecord rows to migrate.")
            return

        migrated = 0
        for r in records:
            topic = db.get(Topic, r.topic_id)
            if not topic:
                print(f"  Skipping record {r.id}: topic {r.topic_id} not found")
                continue

            # Check if topic already has a concept link
            existing_link = db.exec(
                select(TopicConceptLink).where(TopicConceptLink.topic_id == topic.id)
            ).first()

            if existing_link:
                node = db.get(KnowledgeNode, existing_link.node_id)
            else:
                # Create KnowledgeNode
                node = KnowledgeNode(name=topic.title, description=topic.description)
                db.add(node)
                db.commit()
                db.refresh(node)

                # Create link
                link = TopicConceptLink(topic_id=topic.id, node_id=node.id)
                db.add(link)
                db.commit()

            # Check if UserKnowledge already exists for this node
            existing_uk = db.exec(
                select(UserKnowledge).where(UserKnowledge.node_id == node.id)
            ).first()

            if not existing_uk:
                uk = UserKnowledge(
                    node_id=node.id,
                    mastery_score=r.mastery_score,
                    stability=r.stability,
                    review_count=r.review_count,
                    weak_points_json=r.weak_points_json,
                )
                # Set created_at to last_reviewed_at so decay calculates correctly
                if r.last_reviewed_at:
                    uk.created_at = r.last_reviewed_at
                db.add(uk)
                db.commit()

            # Backfill QuizAttempt.node_id
            attempts = db.exec(
                select(QuizAttempt).where(
                    QuizAttempt.topic_id == topic.id,
                    QuizAttempt.node_id == None,  # noqa: E711
                )
            ).all()
            for attempt in attempts:
                attempt.node_id = node.id
            db.commit()

            migrated += 1

        print(f"Migrated {migrated} UserTopicRecord(s) to UserKnowledge.")


if __name__ == "__main__":
    migrate()
