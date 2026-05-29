from __future__ import annotations

import argparse
import os

from app import create_app
from app.collectors.data_service import collect_basic, collect_financial, collect_history, collect_realtime
from app.extensions import db
from app.services.seed import seed_demo_data


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Stock168 local rebuild management commands")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("init-db", help="Create database tables and initial admin user")
    subparsers.add_parser("seed-demo", help="Insert deterministic demo market data")

    collect_history_parser = subparsers.add_parser("collect-history", help="Collect historical data")
    collect_history_parser.add_argument("--limit", type=int, default=20)
    collect_history_parser.add_argument("--days", type=int, default=90)

    collect_financial_parser = subparsers.add_parser("collect-financial", help="Collect financial data")
    collect_financial_parser.add_argument("--limit", type=int, default=20)

    subparsers.add_parser("collect-basic", help="Collect stock basic information")
    subparsers.add_parser("collect-realtime", help="Collect realtime quotes")

    run_parser = subparsers.add_parser("run", help="Run Flask development server")
    run_parser.add_argument("--host", default=os.getenv("FLASK_RUN_HOST", "127.0.0.1"))
    run_parser.add_argument("--port", type=int, default=int(os.getenv("FLASK_RUN_PORT", "5000")))
    run_parser.add_argument("--debug", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    app = create_app()

    if args.command == "run":
        app.run(host=args.host, port=args.port, debug=args.debug)
        return

    with app.app_context():
        if args.command == "init-db":
            db.create_all()
            from app.services.users import ensure_admin_user

            user = ensure_admin_user()
            print(f"database initialized; admin user: {user.username}")
        elif args.command == "seed-demo":
            db.create_all()
            seed_demo_data()
            print("demo data seeded")
        elif args.command == "collect-basic":
            print(collect_basic())
        elif args.command == "collect-history":
            print(collect_history(limit=args.limit, days=args.days))
        elif args.command == "collect-realtime":
            print(collect_realtime())
        elif args.command == "collect-financial":
            print(collect_financial(limit=args.limit))


if __name__ == "__main__":
    main()
