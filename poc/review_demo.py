"""Local-only review workflow demonstration; actor/role are NOT authenticated."""
import argparse
import json
from . import review_store


def main():
    parser = argparse.ArgumentParser(description='Local prototype only: actor and role are self-reported, not authenticated')
    parser.add_argument('--db', required=True, help='I2 staging SQLite COPY; never production')
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('init')
    sub.add_parser('list')
    sub.add_parser('refresh')
    history = sub.add_parser('history'); history.add_argument('--id', required=True)
    create = sub.add_parser('create')
    for arg in ('id', 'company', 'source-id', 'sha256', 'text', 'actor'):
        create.add_argument('--' + arg, required=True)
    create.add_argument('--page', type=int, required=True)
    act = sub.add_parser('act')
    act.add_argument('--id', required=True); act.add_argument('--revision', type=int, required=True)
    act.add_argument('--action', choices=('submit', 'approve', 'return', 'publish'), required=True)
    act.add_argument('--actor', required=True); act.add_argument('--role', required=True); act.add_argument('--reason', default='')
    revise = sub.add_parser('revise')
    revise.add_argument('--id', required=True); revise.add_argument('--revision', type=int, required=True)
    revise.add_argument('--actor', required=True); revise.add_argument('--text', required=True); revise.add_argument('--page', type=int, required=True)
    args = parser.parse_args()
    if args.command == 'init':
        review_store.initialize(args.db); result = {'status': 'ready', 'identity': 'not_authenticated'}
    elif args.command == 'list':
        result = review_store.list_items(args.db)
    elif args.command == 'refresh':
        result = {'changed': review_store.refresh_all(args.db)}
    elif args.command == 'history':
        result = review_store.history(args.db, args.id)
    elif args.command == 'create':
        result = review_store.create(args.db, args.id, args.company, args.source_id, args.sha256, args.page, args.text, args.actor, 'drafter')
    elif args.command == 'revise':
        result = review_store.revise(args.db, args.id, args.revision, args.actor, 'drafter', args.text, args.page)
    else:
        result = review_store.act(args.db, args.id, args.revision, args.action, args.actor, args.role, args.reason)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
