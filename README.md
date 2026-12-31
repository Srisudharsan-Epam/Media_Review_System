# Media Review System

A CLI-based system for reviewing movies, web shows, and songs — built to exercise
Git, Python, SQL, caching, multithreading, and design patterns.

## Tech stack

| Concern              | Choice                                                                 |
|----------------------|-------------------------------------------------------------------------|
| Core language         | Python 3.10+                                                           |
| Storage               | SQLite (WAL journal mode + `busy_timeout` for concurrent writers)      |
| Caching               | Redis (via `redis-py`), with an automatic in-memory fallback          |
| Concurrency           | `concurrent.futures.ThreadPoolExecutor` for bulk review submission     |
| Media type handling   | Factory Pattern (`MediaFactory`)                                       |
| New-review alerts     | Observer Pattern (`ReviewSubject` / `ReviewObserver`)                  |
| Auth (bonus)          | Salted PBKDF2 password hashing + local session tokens                 |
| Tests                 | `pytest`                                                                |

## Project structure

```
media-review-system-v2/
├── media_review.py            # CLI entrypoint (argparse)
├── config.py                  # DB path, Redis host/port, TTLs, etc.
├── requirements.txt
├── app/
│   ├── database/               # schema.sql, connection (WAL), seed data
│   ├── models/                 # Media (+ Movie/WebShow/Song), User, Review
│   ├── factories/              # MediaFactory  <- Factory Pattern
│   ├── observers/              # ReviewSubject, FavoriteNotifierObserver <- Observer Pattern
│   ├── repositories/           # SQL data access, one class per table
│   ├── cache/                  # CacheManager (Redis + in-memory fallback)
│   ├── concurrency/            # ThreadPoolExecutor-based bulk review processor
│   ├── auth/                   # password hashing + session manager
│   └── services/               # business logic that wires the above together
├── tests/                      # pytest suite (74 tests)
└── data/                       # SQLite db (created on first run) + sample bulk file
```

## Setup

```bash
cd media-review-system-v2
python3 -m venv venv
source venv/bin/activate        # venv\Scripts\activate on Windows
pip install -r requirements.txt
```

Redis is optional. If a Redis server is reachable at `127.0.0.1:6379` (or the host/port
set via `MEDIA_REVIEW_REDIS_HOST` / `MEDIA_REVIEW_REDIS_PORT`), `CacheManager` uses it.
If the `redis` package isn't installed, or no server answers, caching transparently
falls back to an in-memory TTL cache — the CLI behaves identically either way, just
without cross-process cache sharing.

The SQLite database (`data/media_review.db`) and its schema are created automatically
the first time the CLI runs, and seeded with 9 demo media items (3 movies, 3 web shows,
3 songs) so `--list` / `--search` / `--top-rated` have something to show immediately.

## CLI commands

| Operation             | Command                                                     |
|------------------------|--------------------------------------------------------------|
| View all media          | `python media_review.py --list`                              |
| Add a review (asks for the details) | `python media_review.py --review`                 |
| Add a review in one line | `python media_review.py --review <media_id> <rating> <comment>` |
| Add multiple reviews    | `python media_review.py --bulk-review <file_name>`            |
| Search by title         | `python media_review.py --search <title>`                     |
| Get top-rated           | `python media_review.py --top-rated`                          |
| Get recommendations     | `python media_review.py --recommend <user_id>`                |
| Get notifications       | `python media_review.py --notification <media_id>`            |
| See others' reviews     | `python media_review.py --reviews <media_id>`                 |

Bulk review file format — one review per line, `media_id, rating, comment`
(an optional header row and `#`-comment lines are ignored; see
`data/sample_bulk_reviews.txt`):

```
media_id, rating, comment
1, 5, "Incredible visuals and a great score"
2, 4, Slow start but a strong finish
```

### Bonus commands (auth/session + innovation)

| Operation                | Command                                              |
|---------------------------|---------------------------------------------------------|
| Register a new user        | `python media_review.py --register`                        |
| Log in (starts a session)  | `python media_review.py --login`                           |
| Log out                    | `python media_review.py --logout`                          |
| Show current session       | `python media_review.py --whoami`                          |
| List registered users       | `python media_review.py --users`                            |
| Favorite a media item       | `python media_review.py --favorite <media_id>`              |

`--register` and `--login` ask for the username and password after you run them.
The password isn't shown while you type, and `--register` asks for it twice.

`--review` and `--bulk-review` identify the reviewer from the active login session
rather than taking a user id on the command line — log in first, or they'll raise a
clear "You must be logged in" error.

## Example walkthrough

```bash
python media_review.py --register                # create user alice
python media_review.py --login                   # log in as alice
python media_review.py --favorite 1
python media_review.py --list
python media_review.py --review 1 5 "Incredible visuals and pacing"

python media_review.py --register                # create user bob
python media_review.py --login                   # log in as bob
python media_review.py --review 1 3 "Decent but slow start"

python media_review.py --login                   # log in as alice again
python media_review.py --notification 1          # also shows alice's unread notification banner
python media_review.py --reviews 1               # see everyone's review text, not just the average
python media_review.py --search horizon
python media_review.py --top-rated
python media_review.py --recommend 1

python media_review.py --bulk-review data/sample_bulk_reviews.txt
python media_review.py --logout
```

## How the required technologies show up

- **Factory Pattern** (`app/factories/media_factory.py`): `MediaFactory.create()`
  builds a `Movie`, `WebShow`, or `Song` from a `media_type` string, so nothing
  else in the codebase branches on media type directly. Adding a fourth media
  type later means one new class + one registry entry.

- **Observer Pattern** (`app/observers/review_observer.py`): `ReviewService`
  calls `ReviewSubject.notify()` right after a review is saved.
  `FavoriteNotifierObserver` writes a `notifications` row for every user who
  favorited that media (skipping the reviewer). There's no pub-sub broker —
  per the spec, this is CLI-only: the alert is written during the review's
  CLI invocation and surfaced on a later one, both as a startup banner
  ("you have N unread notifications") and via `--notification <media_id>`.

- **Multithreading** (`app/concurrency/bulk_review_processor.py`):
  `--bulk-review` reads the file and submits every line to a
  `ThreadPoolExecutor`, so N reviews are written concurrently instead of one
  at a time; a bad line fails independently without sinking the batch.
  Multiple *separate* CLI processes (e.g. two users both running `--review`
  at once) are handled at the database layer instead — `connection.py`
  enables SQLite's WAL journal mode and a `busy_timeout` so concurrent
  writers retry instead of failing on "database is locked".

- **Redis caching** (`app/cache/cache_manager.py`): `MediaService` caches
  `--list` / `--search` / `--top-rated` reads and invalidates them whenever
  `ReviewService` saves a new review. `CacheManager` tries a real Redis
  connection on startup; any failure (not installed, no server, timeout)
  makes it fall back to a thread-safe in-memory TTL cache with the same
  interface. It makes a single
  attempt (`MEDIA_REVIEW_REDIS_CONNECT_TIMEOUT`, default 0.3s), because
  redis-py otherwise retries 10 times and delays every command by several
  seconds when no server is running. Set `MEDIA_REVIEW_DISABLE_REDIS=1` to
  skip the attempt entirely.

- **Auth / sessions (bonus)**: passwords are hashed with salted
  PBKDF2-HMAC-SHA256 (`app/auth/password_hashing.py`, 200k iterations, no
  plaintext ever stored). `--login` creates a session row in SQLite plus a
  local `.media_review_session.json` file (works like a browser cookie for
  this short-lived CLI process); `--whoami`/`--logout` read/clear it.

## Running the tests

```bash
pip install -r requirements.txt   # includes pytest
pytest tests/ -v
```

The suite (74 tests) covers the Factory and Observer pattern implementations in
isolation, the cache manager's in-memory fallback and TTL/invalidation behavior,
every repository against a disposable temp SQLite file, the services layer
(including the review → cache-invalidation → notification chain end to end),
password hashing/session auth, and the multithreaded bulk-review processor
(including CSV-style quoting and per-line failure isolation).

## Configuration

All tunables are environment variables (see `config.py` for defaults):
`MEDIA_REVIEW_DB`, `MEDIA_REVIEW_REDIS_HOST`, `MEDIA_REVIEW_REDIS_PORT`,
`MEDIA_REVIEW_REDIS_DB`, `MEDIA_REVIEW_CACHE_TTL`, `MEDIA_REVIEW_DISABLE_REDIS`,
`MEDIA_REVIEW_REDIS_CONNECT_TIMEOUT`, `MEDIA_REVIEW_SESSION_FILE`,
`MEDIA_REVIEW_SESSION_TTL_HOURS`, `MEDIA_REVIEW_BULK_WORKERS`,
`MEDIA_REVIEW_TOP_LIMIT`, `MEDIA_REVIEW_RECOMMEND_LIMIT`.
