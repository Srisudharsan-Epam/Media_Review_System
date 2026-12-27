"""One-time demo data seeding so the CLI is usable immediately after a
fresh checkout, without requiring a separate data-loading step."""
import json

from app.database.connection import session_scope

_MEDIA = [
    ("movie", "The Last Horizon", "Sci-Fi", 2021,
     {"director": "Elena Ruiz", "duration_minutes": 128}),
    ("movie", "Quiet Streets", "Drama", 2019,
     {"director": "Marcus Lee", "duration_minutes": 104}),
    ("movie", "Laugh Track", "Comedy", 2023,
     {"director": "Priya Nair", "duration_minutes": 97}),
    ("web_show", "Circuit City", "Thriller", 2022,
     {"creator": "Dana Okoye", "seasons": 3, "episodes": 24}),
    ("web_show", "Kitchen Wars", "Reality", 2020,
     {"creator": "Tom Harwell", "seasons": 5, "episodes": 60}),
    ("web_show", "Nebula Drift", "Sci-Fi", 2024,
     {"creator": "Sofia Alvarez", "seasons": 1, "episodes": 8}),
    ("song", "Midnight Signal", "Synth-pop", 2023,
     {"artist": "Nova Reyes", "album": "Afterglow", "duration_seconds": 214}),
    ("song", "Gravel Road", "Folk", 2018,
     {"artist": "Hank Cooper", "album": "Backroads", "duration_seconds": 198}),
    ("song", "Static Bloom", "Indie Rock", 2021,
     {"artist": "The Paper Cranes", "album": "Static Bloom", "duration_seconds": 231}),
]


def seed_if_empty() -> None:
    with session_scope() as conn:
        count = conn.execute("SELECT COUNT(*) AS c FROM media").fetchone()["c"]
        if count > 0:
            return
        for media_type, title, genre, year, details in _MEDIA:
            conn.execute(
                "INSERT INTO media (media_type, title, genre, release_year, details) "
                "VALUES (?, ?, ?, ?, ?)",
                (media_type, title, genre, year, json.dumps(details)),
            )
