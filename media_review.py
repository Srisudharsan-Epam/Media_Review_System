#!/usr/bin/env python3
"""
Media Review System -- CLI entrypoint.

    python media_review.py --list
    python media_review.py --review        (asks for media ID, rating and comment)
    python media_review.py --review <media_id> <rating> <comment>
    python media_review.py --bulk-review <file_name>
    python media_review.py --search <title>
    python media_review.py --top-rated
    python media_review.py --recommend <user_id>
    python media_review.py --notification <media_id>
    python media_review.py --reviews <media_id>

Bonus (auth/session + extras):
    python media_review.py --register      (asks for username and password)
    python media_review.py --login         (asks for username and password)
    python media_review.py --logout
    python media_review.py --whoami
    python media_review.py --users
    python media_review.py --favorite <media_id>
"""
import argparse
import getpass
import sys

from tabulate import tabulate

from app.auth.session_manager import AuthError, SessionManager
from app.database.connection import initialize_database
from app.concurrency.bulk_review_processor import process_bulk_reviews
from app.repositories.user_repository import UserRepository
from app.services.favorite_service import FavoriteService, FavoriteValidationError
from app.services.media_service import MediaService
from app.services.notification_service import NotificationService
from app.services.recommendation_service import RecommendationError, RecommendationService
from app.services.review_service import ReviewService, ReviewValidationError

session_manager = SessionManager()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="media_review.py",
        description="CLI-based Media Review System (movies, web shows, songs).",
    )
    group = parser.add_mutually_exclusive_group(required=True)

    group.add_argument("--list", action="store_true", help="View all media.")
    group.add_argument(
        "--review", nargs="*", metavar="VALUE",
        help="Add a review. Asks for the details, or give them as: MEDIA_ID RATING COMMENT."
    )
    group.add_argument("--bulk-review", metavar="FILE_NAME", help="Add multiple reviews from a file.")
    group.add_argument("--search", metavar="TITLE", help="Search media by title.")
    group.add_argument("--top-rated", action="store_true", help="Show top-rated media.")
    group.add_argument("--recommend", metavar="USER_ID", help="Get recommendations for a user.")
    group.add_argument("--notification", metavar="MEDIA_ID", help="Show notifications for a media item.")
    group.add_argument("--reviews", metavar="MEDIA_ID", help="Show everyone's individual reviews for a media item.")

    # Bonus: auth / session management
    group.add_argument(
        "--register", action="store_true", help="Create a new user account (asks for username and password)."
    )
    group.add_argument(
        "--login", action="store_true", help="Log in and start a session (asks for username and password)."
    )
    group.add_argument("--logout", action="store_true", help="Log out of the current session.")
    group.add_argument("--whoami", action="store_true", help="Show the currently logged-in user.")
    group.add_argument("--users", action="store_true", help="List all registered users.")

    # Bonus: innovation -- mark a media item as a favorite to receive
    # Observer-pattern notifications when it gets reviewed.
    group.add_argument(
        "--favorite", metavar="MEDIA_ID", help="Mark a media item as a favorite (requires login)."
    )

    return parser


def _print_media_table(media_list) -> None:
    if not media_list:
        print("No media found.")
        return
    rows = [
        [
            m.id,
            m.media_type,
            m.title,
            m.genre or "—",
            m.release_year or "—",
            f"{m.average_rating:.1f}" if m.average_rating is not None else "N/A",
            m.review_count,
            m.details_summary(),
        ]
        for m in media_list
    ]
    print(
        tabulate(
            rows,
            headers=["ID", "Type", "Title", "Genre", "Year", "Avg", "#Reviews", "Details"],
            tablefmt="simple",
        )
    )


def _print_notification_banner() -> None:
    """Observer pattern, surfaced side: every CLI invocation checks (for a
    logged-in user) whether unread notifications exist and says so."""
    user = session_manager.current_user()
    if user is None:
        return
    count = NotificationService().unread_count_for_user(user["user_id"])
    if count > 0:
        print(f"[notice] {user['username']}, you have {count} unread notification(s). "
              f"Use --notification <media_id> to view them.\n")


def cmd_list():
    _print_media_table(MediaService().list_all())


def _prompt_number(prompt: str, name: str) -> int:
    value = input(prompt).strip()
    try:
        return int(value)
    except ValueError:
        raise ReviewValidationError(f"{name} must be a whole number.") from None


def _prompt_review():
    """Asks for the review details, checking each answer before the next."""
    media_id = _prompt_number("Media ID: ", "Media ID")
    media = MediaService().get_by_id(media_id)
    if media is None:
        raise ReviewValidationError(f"No media found with id {media_id}. Use --list to see the IDs.")
    print(f"Reviewing '{media.title}'")
    rating = _prompt_number("Rating (1-5): ", "Rating")
    if not 1 <= rating <= 5:
        raise ReviewValidationError("Rating must be between 1 and 5.")
    comment = input("Comment (optional): ").strip()
    return media_id, rating, comment


def cmd_review(values):
    user = session_manager.require_current_user()
    if not values:
        media_id, rating, comment = _prompt_review()
    elif len(values) == 3:
        media_id, rating, comment = values
    else:
        raise ReviewValidationError(
            "Run --review on its own, or give all three values: "
            "--review <media_id> <rating> <comment> (put the comment in quotes)."
        )
    review = ReviewService().add_review(int(media_id), user["user_id"], int(rating), comment)
    print(f"Review #{review.id} saved: media {media_id}, rating {rating}/5, by '{user['username']}'.")


def cmd_bulk_review(file_name: str):
    user = session_manager.require_current_user()
    results = process_bulk_reviews(file_name, user["user_id"])
    rows = [[r.line_number, r.raw_line, "OK" if r.success else "FAILED", r.message] for r in results]
    print(tabulate(rows, headers=["Line", "Content", "Status", "Detail"], tablefmt="simple"))
    succeeded = sum(1 for r in results if r.success)
    print(f"\n{succeeded}/{len(results)} line(s) processed successfully (concurrently, {len(results)} tasks).")


def cmd_search(title: str):
    _print_media_table(MediaService().search_by_title(title))


def cmd_top_rated():
    _print_media_table(MediaService().top_rated())


def cmd_recommend(user_id: str):
    recommendations = RecommendationService().recommend_for_user(int(user_id))
    if not recommendations:
        print("No recommendations available yet -- try reviewing a few titles first.")
        return
    _print_media_table(recommendations)


def cmd_notification(media_id: str):
    user = session_manager.current_user()
    user_id = user["user_id"] if user else None
    notifications = NotificationService().get_and_mark_read_for_media(int(media_id), user_id)
    if not notifications:
        print(f"No notifications for media {media_id}.")
        return
    rows = [[n["id"], n["message"], n["created_at"]] for n in notifications]
    print(tabulate(rows, headers=["ID", "Message", "Created At"], tablefmt="simple"))


def cmd_reviews(media_id: str):
    media, reviews = ReviewService().get_reviews_for_media(int(media_id))
    if not reviews:
        print(f"No reviews yet for '{media.title}' (id={media.id}).")
        return
    print(f"Reviews for '{media.title}' (id={media.id}):\n")
    rows = [[r.id, r.username, f"{r.rating}/5", r.comment, r.created_at] for r in reviews]
    print(tabulate(rows, headers=["ID", "User", "Rating", "Comment", "Created At"], tablefmt="simple"))


def _prompt_username() -> str:
    username = input("Username: ").strip()
    if not username:
        raise AuthError("Username cannot be empty.")
    return username


def _prompt_password(prompt: str = "Password: ") -> str:
    """Asks for a password without showing it on screen."""
    password = getpass.getpass(prompt)
    if not password:
        raise AuthError("Password cannot be empty.")
    return password


def cmd_register():
    username = _prompt_username()
    password = _prompt_password()
    # The password is hidden while typing, so a typo would go unnoticed.
    if _prompt_password("Confirm password: ") != password:
        raise AuthError("Passwords do not match.")
    user = session_manager.register(username, password)
    print(f"User '{user.username}' registered (id={user.id}). You can now --login.")


def cmd_login():
    username = _prompt_username()
    password = _prompt_password()
    session_manager.login(username, password)
    print(f"Logged in as '{username}'.")


def cmd_logout():
    session_manager.logout()
    print("Logged out.")


def cmd_whoami():
    user = session_manager.current_user()
    print(f"Logged in as '{user['username']}' (id={user['user_id']}).") if user else print("Not logged in.")


def cmd_users():
    users = UserRepository().list_all()
    if not users:
        print("No registered users yet -- use --register to create one.")
        return
    rows = [[u.id, u.username, u.created_at] for u in users]
    print(tabulate(rows, headers=["ID", "Username", "Registered At"], tablefmt="simple"))


def cmd_favorite(media_id: str):
    user = session_manager.require_current_user()
    created = FavoriteService().mark_favorite(user["user_id"], int(media_id))
    if created:
        print(f"Media {media_id} added to '{user['username']}'s favorites.")
    else:
        print(f"Media {media_id} was already in '{user['username']}'s favorites.")


def main(argv=None) -> int:
    initialize_database()
    args = build_parser().parse_args(argv)
    if not (args.login or args.register):
        _print_notification_banner()

    try:
        if args.list:
            cmd_list()
        elif args.review is not None:  # an empty list means "ask me"
            cmd_review(args.review)
        elif args.bulk_review:
            cmd_bulk_review(args.bulk_review)
        elif args.search:
            cmd_search(args.search)
        elif args.top_rated:
            cmd_top_rated()
        elif args.recommend:
            cmd_recommend(args.recommend)
        elif args.notification:
            cmd_notification(args.notification)
        elif args.reviews:
            cmd_reviews(args.reviews)
        elif args.register:
            cmd_register()
        elif args.login:
            cmd_login()
        elif args.logout:
            cmd_logout()
        elif args.whoami:
            cmd_whoami()
        elif args.users:
            cmd_users()
        elif args.favorite:
            cmd_favorite(args.favorite)
    except (AuthError, ReviewValidationError, RecommendationError, FavoriteValidationError, FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled.", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
