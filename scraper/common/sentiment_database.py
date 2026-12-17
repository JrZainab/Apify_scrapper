"""Saves Facebook posts and their sentiment into the table `sentiment_analysis`.

Daily:       new posts are added and posts already there are updated.
First time:  `--reset-database` removes every row, then saves all stored posts.
The SQL itself is in scraper/queries.py.
"""

from .. import queries
from .database import create_db_engine, merge_repeated_posts, wait_for_database


def save(records, reset=False):
    if not records:
        raise ValueError("No valid posts available for insertion. The database was not changed.")

    total = len(records)
    print(f"\nValidated Facebook records ready: {total}")

    rows = [{column: record.get(column) for column in queries.SENTIMENT_COLUMNS} for record in records]

    engine = create_db_engine()
    wait_for_database(engine)

    with engine.begin() as connection:
        connection.execute(queries.CREATE_SENTIMENT)
        print("\nTable 'sentiment_analysis' is ready.")

        if reset:
            removed = connection.execute(queries.SENTIMENT_DELETE_ALL).rowcount
            print(f"Reset: {removed} existing rows removed.")

        rows_before = connection.execute(queries.SENTIMENT_COUNT).scalar_one()

        existing = [dict(row) for row in connection.execute(queries.SENTIMENT_EXISTING).mappings()]
        unique, overwrites = merge_repeated_posts(rows, existing)
        repeated = total - len(unique) - len(overwrites)

        for row_id, record in overwrites:
            connection.execute(queries.OVERWRITE_SENTIMENT, {**record, "row_id": row_id})

        if unique:
            connection.execute(queries.INSERT_SENTIMENT, unique)

        rows_after = connection.execute(queries.SENTIMENT_COUNT).scalar_one()

    print("\n========== SENTIMENT_ANALYSIS IMPORT SUMMARY ==========")
    print(f"Posts prepared:               {total}")
    print(f"Repeated posts skipped:       {repeated}")
    print(f"Rows overwritten by reposts:  {len(overwrites)}")
    print(f"Records saved or updated:     {len(unique)}")
    print(f"New rows added:               {rows_after - rows_before}")
    print(f"Posts already there:          {len(unique) - (rows_after - rows_before)}")
    print(f"Total rows in sentiment_analysis: {rows_after}")
    print("\nDatabase saved successfully.")

    engine.dispose()
