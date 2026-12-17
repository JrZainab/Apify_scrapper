# Apify scraper

Scrapes Instagram and Facebook posts with Apify, filters the Changan-related
ones, adds sentiment and reasoning with Qwen, and saves them in MySQL.

## Setup

Run this in the project folder. It installs everything, including torch:

```powershell
& "$env:LOCALAPPDATA\anaconda3\python.exe" -m pip install -r requirements.txt
```

Use the same Python to run the project, for example
`& "$env:LOCALAPPDATA\anaconda3\python.exe" main.py`. In an Anaconda Prompt,
plain `python` works too.

Copy `.env.example` to `.env` and `config.example.ini` to `config.ini`, then fill
in your own values. `requirements.txt` installs the CPU build of torch.

## Run

### First time only

Fetches the old posts (Instagram from 2026-06-01, Facebook from 2026-10-01),
**removes every row in `meta_sources`** and saves everything in one go:

```powershell
python main.py --historic --reset-database
```

### Every day

Adds new posts and updates the ones already saved. Nothing is removed:

```powershell
python main.py
```

Never put `--reset-database` in a scheduled task.

| Command | What it does |
| --- | --- |
| `python main.py` | Daily pipeline |
| `python main.py filter sentiment` | No fetching and no database |
| `python main.py filter sentiment --limit 20` | Analyse only 20 new posts |
| `python main.py pictures database` | Save pictures and database only |
| `python main.py --help` | List all steps |

## Instagram accounts and report

Each account costs about $0.026 per page, so the daily file gives busy accounts more
pages (`maxPagesPerAccount`) and every other account `maxPages` (1 page = 12 posts).
The accounts are listed in `inputs/instagram_input.json` (daily) and
`inputs/instagram_historic.json` (first load). One page is about 12 posts.
The actor is set by `ACTOR_ID` in `config.ini`; `IG_ACTOR_ID` in `.env` is no
longer used.

Campaign, topic and content theme come from the words in
`inputs/instagram_labels.json`: the first label with a word in the caption wins.

`/api/instagram/report` returns the business columns for the Changan posts.
Reach and Impressions are always "N/A", and photos have no shares or saves.
Set your own usernames in `OWNED_ACCOUNTS`. Videos are saved in `data/videos/`;
set `DOWNLOAD_VIDEOS = no` to stop. Serve that folder like the pictures.

## Sources (which groups and accounts)

The scraper reads its sources from MySQL: Facebook groups from `sentiment_analysis_name`
(`source_key` = the group number or short name) and Instagram accounts from
`meta_sources_name` (`platform`, `source_key` = the username). Adding a row adds a source
on the next run. `name` is also saved in the `input` column of the posts table.
The input files (`targets`, `accounts`) are used only if the table has no rows for
that platform or cannot be read. APIs: `/api/sources`, `/api/facebook/sources`,
`/api/instagram/sources`.

## Videos

Videos are saved in `data/videos/<platform>/` and the database column
`video_path` holds the relative path. `routes.py` serves `/post-images/<path>`
and `/post-videos/<path>`. To run one platform only:
`python main.py --platform facebook`.

## Facebook groups

The daily input lists the groups in `inputs/facebook_input.json`. The same rule
applies to every group and page: a post is kept only if it contains a Changan
keyword from `scraper/common/keywords.py`.

To add a group, put its address in the input file. Its name is saved in the
database column `input` automatically.
Only public groups can be read. A run stops at 1000 posts per group
and 3000 in total.

## Posts that are left out

These are never analysed or saved to the database: posts with no text and no
readable writing in their picture, and "welcome our new members" posts.

The database step saves a repeated post (same text, different address) only
once.

If one platform's fetch fails, the other steps still run for the posts that
arrived, and the run ends with exit code 1.

## Pictures for the frontend

1. `pictures` downloads each Changan post's pictures to
   `data/images/<platform>/` (change `IMAGE_DIR` in `config.ini`). Video posts
   give their preview picture. At most 3 pictures per post.
2. `database` stores their relative paths in `image_paths` as a JSON list, for
   example `["instagram/ABC123_1.jpg"]`. It is empty if no picture was saved.
3. Your web server or backend must serve the `IMAGE_DIR` folder, for example at
   `/post-images/`.
4. The frontend shows `/post-images/` + each path. Use these, not the `image`
   column: that holds the original link, which expires.

Back up the picture folder together with the database.

## Which posts count as Changan

`scraper/common/keywords.py` lists brand and model names in English, Roman Urdu and
Urdu. A post containing any of them counts. Words such as Hunter or کاروان have
other meanings too, so some unrelated posts can be included.

A post with no text is checked using the writing inside its picture. This reads
words only; a photo without writing cannot be understood.

## Daily run on a Windows server

1. Copy the project folder, including `.env`, `config.ini`, `data/` .
2. Install the packages: `python -m pip install -r requirements.txt`
3. Check the setup, which runs nothing: `python main.py --help`
4. First load, once, by hand: `python main.py --historic --reset-database`
5. Schedule a batch file that runs `python main.py` daily at 00:30. For Task
   Scheduler it must not contain `pause`, which waits for a key press, and it
   must never contain `--reset-database`.

## Historic and daily inputs

| File | Used by | Fetches |
| --- | --- | --- |
| `facebook_historic.json` | `--historic` | Since 2026-10-01, up to 5000 posts |
| `facebook_input.json` | daily | Last 2 days, up to 3000 posts |
| `instagram_historic.json` | `--historic` | Since 2026-06-01, up to 100 pages per account |
| `instagram_input.json` | daily | Newest 6 pages per account |

Each fetch updates the same `data/<platform>/all_posts.json`: previous posts stay, and a
post fetched again is replaced. If a daily run is missed or late, raise `postsNewerThan` once.

## Sentiment output

Only Facebook posts get sentiment, reasoning and tags Instagram has no sentiment
step, and its rows are saved without them.

`data/facebook/sentiment_results.json` has one entry per post:

```json
{
  "platform": "facebook",
  "post_id": "...",
  "url": "...",
  "posted_at": "...",
  "text": "<START> the post <END>",
  "sentiment": "Positive | Negative | Neutral",
  "reasoning": "What the post is about and why",
  "model": "Qwen/Qwen2.5-1.5B-Instruct"
}
```

Picture-only posts also
have `image_text`.

The model is set in `[SENTIMENT]` in `config.ini`. It is currently Qwen2.5-1.5B. It makes mistakes, especially on Urdu and Roman
Urdu, so check a sample. The code runs on CPU only; using a GPU needs a change
in `scraper/facebook/sentiment.py`.

In MySQL, `meta_sources` holds the plain caption or text in `title` (no tags),
plus the `sentiment` and `reasoning` columns.

## JSON files

| Platform | File | Contents |
| --- | --- | --- |
| Facebook | `data/facebook/all_posts.json` | Every fetched post |
| Facebook | `data/facebook/filtered_posts.json` | Changan posts only |
| Facebook | `data/facebook/sentiment_results.json` | Final result with sentiment |
| Instagram | `data/instagram/all_posts.json` | Every fetched post |
| Instagram | `data/instagram/filtered_posts.json` | Changan posts only |

`data/cache/` holds internal files (writing read from pictures, saved picture
paths). All paths are set in `config.ini`.

## How the files connect

```
Instagram: fetch -> all_posts -> filter -> filtered_posts -> pictures -> database
Facebook:  fetch -> all_posts -> filter -> filtered_posts -> pictures
                                    -> sentiment -> sentiment_results -> database
```

The two platforms are saved in separate MySQL tables:

| Table | Holds |
| --- | --- |
| `meta_sources` | Instagram posts |
| `meta_sources_name` | Instagram accounts (`source_key` = username, `name` = shown name) |
| `sentiment_analysis` | Facebook posts with sentiment, reasoning, pictures and video |
| `sentiment_analysis_name` | Facebook groups (`source_key` = group number, `name` = shown name) |

All SQL for the Facebook tables and the API is in `scraper/queries.py`; `routes.py` has none.

## APIs

`routes.py` is read only: the JSON files, and the database tables through `scraper/queries.py`. Start it with:

```powershell
python routes.py
```

| Address (http://127.0.0.1:5000) | Returns |
| --- | --- |
| `/api/facebook/posts` | All fetched Facebook posts |
| `/api/facebook/filtered` | Filtered Facebook posts |
| `/api/facebook/sentiment` | Facebook posts and sentiment from the table `sentiment_analysis` (optional `?sentiment=Negative` and `?name=<group name>`) |
| `/api/facebook/sentiment/file` | The sentiment JSON file, before the database step |
| `/api/instagram/posts` | All fetched Instagram posts |
| `/api/instagram/filtered` | Filtered Instagram posts |
| `/api/instagram/report` | Changan posts with the business columns |
| `/api/sources` | Facebook groups and Instagram accounts, by platform |
| `/api/facebook/sources` | Facebook groups, from `sentiment_analysis_name` |
| `/api/instagram/sources` | Instagram accounts, from `meta_sources_name` |

It only accepts requests from the same computer and has no login. Add one
before opening it to a network.

## Code

| Path | Contents |
| --- | --- |
| `main.py` | Runs the pipeline for both platforms |
| `routes.py` | All APIs |
| `scraper/facebook/` | Facebook only: fetch, filtering, pictures, sentiment, database |
| `scraper/instagram/` | Instagram only: fetch, filtering, pictures, database |
| `scraper/common/` | Shared by both: Apify runs, keyword rules, picture reading, MySQL table |
| `scraper/pipeline.py` | Calls the platform code for each step of `main.py` |
| `inputs/` | Apify actor inputs |
| `logs/` | Fetch log |
| `archive/` | Previous code and old output files |
