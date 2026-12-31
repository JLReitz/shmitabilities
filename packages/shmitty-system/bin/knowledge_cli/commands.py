import argparse
import sys
from pathlib import Path

from .errors import KnowledgeError
from .index_validation import validate_and_publish
from .operations import (
    confidence_report,
    connections_report,
    investment_report,
    ontology_report,
    read_report,
    search_report,
    select_root,
    verification_reports,
)


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(prog="knowledge-cli")
    subcommands = result.add_subparsers(dest="command", required=True)

    def add_root(command):
        command.add_argument(
            "--root",
            type=Path,
            help=(
                "knowledge tree root (defaults to SHMIT_KNOWLEDGE_ROOT, then "
                "${HOME}/.agents/knowledge)"
            ),
        )

    investment = subcommands.add_parser("investment")
    investment.add_argument("document", type=Path)
    add_root(investment)
    investment.add_argument("--as-of")
    verify = subcommands.add_parser("verify")
    verify.add_argument("documents", nargs="+", type=Path)
    add_root(verify)
    verify.add_argument("--as-of")
    read = subcommands.add_parser("read")
    read.add_argument("documents", nargs="+", type=Path)
    add_root(read)
    connections = subcommands.add_parser("connections")
    connections.add_argument("document", type=Path)
    add_root(connections)
    confidence = subcommands.add_parser("confidence")
    confidence.add_argument("document", type=Path)
    add_root(confidence)
    confidence.add_argument("-a", "--all", action="store_true")
    search = subcommands.add_parser("search")
    add_root(search)
    search.add_argument("--tag", action="append", default=[])
    search.add_argument("--type", choices=("Concept", "Reference"))
    search.add_argument("--subtype")
    ontology = subcommands.add_parser("ontology")
    add_root(ontology)
    ontology.add_argument("report", choices=("terms", "facts", "requirements"))
    validate = subcommands.add_parser("validate")
    add_root(validate)
    subcommands.add_parser("mcp")
    return result


def main(argv=None) -> int:
    """Run one CLI invocation using argv or the process arguments.

    Write complete reports to stdout. Return zero for success and one for
    invalid checks. Operational failures return one with a stderr diagnosis
    and no report. Argument parsing exits with two for usage errors and
    zero for help. The mcp subcommand uses the server transport instead.
    """
    args = parser().parse_args(argv)
    try:
        if args.command == "mcp":
            from .mcp import serve

            return serve()
        root = select_root(args.root)
        if args.command == "validate":
            outcome = validate_and_publish(root)
            print(outcome.report, end="")
            return 0 if outcome.valid else 1
        if args.command == "ontology":
            print(ontology_report(root, args.report), end="")
            return 0
        if args.command == "search":
            print(
                search_report(root, args.tag, args.type, args.subtype),
                end="",
            )
            return 0
        if args.command == "read":
            print(
                read_report(root, tuple(str(path) for path in args.documents)),
                end="",
            )
            return 0
        if args.command == "connections":
            print(connections_report(root, str(args.document)), end="")
            return 0
        if args.command == "confidence":
            print(
                confidence_report(root, str(args.document), args.all),
                end="",
            )
            return 0
        if args.command == "investment":
            print(
                investment_report(root, str(args.document), args.as_of),
                end="",
            )
            return 0
        report, valid = verification_reports(
            root, tuple(str(path) for path in args.documents), args.as_of
        )
        print(report, end="")
        return 0 if valid else 1
    except KnowledgeError as exc:
        print(f"knowledge-cli: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
