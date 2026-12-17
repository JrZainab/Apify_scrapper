"""All APIs of the project: read-only access to each platform's JSON files.

    python routes.py      then open http://127.0.0.1:5000/api/facebook/sentiment
"""

from flask import Flask, jsonify, request, send_from_directory

from scraper import queries, settings
from scraper.common.videos import video_dir
from scraper.instagram.report import ai_labels, load_labels, report_row
from scraper.utils import load_posts

app = Flask(__name__)
app.json.ensure_ascii = False


def posts_response(platform, option):
    try:
        return jsonify(load_posts(settings.platform_file(platform, option)))
    except FileNotFoundError:
        return jsonify(error="No data yet. Run main.py first."), 404


# ---------- Saved pictures and videos ----------
# The database columns image_paths and video_path are relative to these

@app.get("/post-images/<path:name>")
def post_image(name):
    return send_from_directory(settings.get_path("PATHS", "IMAGE_DIR"), name)


@app.get("/post-videos/<path:name>")
def post_video(name):
    return send_from_directory(video_dir(), name)


# ---------- Sources: Facebook groups (sentiment_analysis_name), Instagram accounts (meta_sources_name) ----------

def sources_response(platform=None):
    """Facebook groups and Instagram accounts. Read only."""
    try:
        rows = queries.source_rows(platform)
    except Exception:
        return jsonify(error="The database could not be read."), 503

    if platform:
        return jsonify(rows)

    # All sources, grouped by platform
    return jsonify({
        name: [row for row in rows if row["platform"] == name]
        for name in settings.PLATFORMS
    })


@app.get("/api/sources")
def all_sources():
    return sources_response()


@app.get("/api/facebook/sources")
def facebook_sources():
    return sources_response("facebook")


@app.get("/api/instagram/sources")
def instagram_sources():
    return sources_response("instagram")


# ---------- Facebook ----------

@app.get("/api/facebook/posts")
def facebook_posts():
    return posts_response("facebook", "ALL_POSTS")


@app.get("/api/facebook/filtered")
def facebook_filtered():
    return posts_response("facebook", "FILTERED_POSTS")


@app.get("/api/facebook/sentiment")
def facebook_sentiment():
    """Posts of the table sentiment_analysis, newest first.

    Optional filters: ?sentiment=Positive|Negative|Neutral  and  ?name=<group name>
    """
    try:
        rows = queries.facebook_sentiment(
            sentiment=request.args.get("sentiment"), name=request.args.get("name")
        )
    except Exception:
        return jsonify(error="The database could not be read."), 503

    return jsonify(rows)


@app.get("/api/facebook/sentiment/file")
def facebook_sentiment_file():
    """The JSON file the sentiment step writes, before the database step."""
    return posts_response("facebook", "SENTIMENT_RESULTS")


# ---------- Instagram ----------

@app.get("/api/instagram/posts")
def instagram_posts():
    return posts_response("instagram", "ALL_POSTS")


@app.get("/api/instagram/filtered")
def instagram_filtered():
    return posts_response("instagram", "FILTERED_POSTS")


@app.get("/api/instagram/report")
def instagram_report():
    """Changan posts with the business report columns, newest first."""
    try:
        posts = load_posts(settings.platform_file("instagram", "FILTERED_POSTS"))
    except FileNotFoundError:
        return jsonify(error="No data yet. Run main.py first."), 404

    labels = load_labels()
    ai = ai_labels()
    rows = [report_row(post, labels, ai) for post in posts]
    rows.sort(key=lambda row: row["Date Posted"], reverse=True)

    # Keep the columns in the order of the report
    app.json.sort_keys = False
    return jsonify(rows)


if __name__ == "__main__":
    # This computer only: the posts hold personal details and there is no login
    app.run(host="127.0.0.1", port=5000)
