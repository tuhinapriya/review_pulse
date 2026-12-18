from datetime import UTC, datetime

import pytest

from app.api.routes.authors import _list_books_with_stats
from app.services.trends import get_book_comparison


@pytest.mark.asyncio
async def test_catalog_positive_pct_uses_analyzed_rows_only(
    db_session, author_factory, book_factory, review_factory
):
    author = author_factory()
    db_session.add(author)
    await db_session.flush()

    book = book_factory(author_id=author.id)
    db_session.add(book)
    await db_session.flush()

    analyzed = review_factory(
        book_id=book.id,
        reviewer_name="Analyzed",
        body="Positive analyzed review",
        review_date=datetime.now(UTC),
        sentiment="positive",
    )
    unanalyzed = review_factory(
        book_id=book.id,
        reviewer_name="Pending",
        body="Pending analysis review",
        review_date=datetime.now(UTC),
        sentiment=None,
    )
    db_session.add_all([analyzed, unanalyzed])
    await db_session.commit()

    rows = await _list_books_with_stats(str(author.id), db_session)
    assert len(rows) == 1
    assert rows[0]["review_count"] == 2
    assert float(rows[0]["positive_pct"]) == 1.0


@pytest.mark.asyncio
async def test_comparison_sentiment_percentages_use_analyzed_rows_only(
    db_session, author_factory, book_factory, review_factory
):
    author = author_factory()
    db_session.add(author)
    await db_session.flush()

    book = book_factory(author_id=author.id)
    db_session.add(book)
    await db_session.flush()

    db_session.add_all(
        [
            review_factory(
                book_id=book.id,
                reviewer_name="Positive",
                body="Positive analyzed review",
                review_date=datetime.now(UTC),
                sentiment="positive",
                is_ai_generated=True,
            ),
            review_factory(
                book_id=book.id,
                reviewer_name="Pending",
                body="Unanalyzed review",
                review_date=datetime.now(UTC),
                sentiment=None,
                is_ai_generated=None,
            ),
        ]
    )
    await db_session.commit()

    rows = await get_book_comparison(db_session, [book.id], author.id)
    assert len(rows) == 1
    assert rows[0]["review_count"] == 2
    assert float(rows[0]["positive_pct"]) == 1.0
    assert float(rows[0]["mixed_pct"]) == 0.0
    assert float(rows[0]["negative_pct"]) == 0.0
    assert float(rows[0]["ai_flagged_rate"]) == 1.0
