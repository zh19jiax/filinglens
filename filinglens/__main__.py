"""Allows `python -m filinglens ...` to invoke the CLI."""

from filinglens.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
