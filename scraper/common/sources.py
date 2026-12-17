"""The list of Facebook groups and Instagram accounts, kept in MySQL.

  facebook   table `sentiment_analysis_name`:  source_key = the group number, name = shown in the frontend
  instagram  table `meta_sources_name`:        source_key = the username,     name = shown in the frontend

The queries are in scraper/queries.py.
The input files are only a backup for when the table is empty or unreachable.
"""

from .. import queries


def load(platform=None):
    """Rows of the tables: [{"platform", "source_key", "name"}], oldest first.

    Raises if the database cannot be read; see `load_or_empty` for the fetch step.
    """
    return queries.source_rows(platform)


def load_or_empty(platform):
    """Like `load`, but a failure gives an empty list so the input file is used."""
    try:
        return load(platform)
    except Exception as error:
        print(f"WARNING: could not read the {platform} sources ({type(error).__name__}). Using the input file.")
        return []


def names(platform):
    """{source_key: name}, empty if the table cannot be read."""
    return {row["source_key"]: row["name"] for row in load_or_empty(platform)}


def facebook_url(source_key):
    return f"https://www.facebook.com/groups/{source_key}/"
