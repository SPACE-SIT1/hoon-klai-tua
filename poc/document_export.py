"""Export a specific staged PDF for review and the existing add_doc workflow."""
import argparse
from .document_monitor import export_version


def main():
    parser = argparse.ArgumentParser(description='Export a staged PDF without overwriting a file')
    parser.add_argument('--db', required=True)
    parser.add_argument('--source-id', required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    export_version(args.db, args.source_id, args.sha256, args.output)
    print('Exported staged PDF for review:', args.output)


if __name__ == '__main__':
    main()
