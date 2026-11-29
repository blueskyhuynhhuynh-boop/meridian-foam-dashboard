"""Inspect or apply the additive project schema in the configured assigned database."""
import argparse
from bonus import mysql_store


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    try:
        settings = mysql_store.config()
        if args.apply:
            count = mysql_store.seed(settings)
            print(f"Verified {count} generated MySQL rows.")
        else:
            with mysql_store.connected(settings) as (_, cursor):
                state = mysql_store.inspect_project(cursor)
                print(f"Assigned database connection verified. Project tables present: {len(state)}/2.")
    except Exception as exc:
        print(f"MySQL operation stopped ({type(exc).__name__}). Check the assigned target, TLS and local configuration.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
