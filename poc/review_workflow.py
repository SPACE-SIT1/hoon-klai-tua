"""I3 review rules. Actor and role must come from a trusted authentication layer.

This module does not authenticate callers, persist records, or publish content.
"""
import re

HASH = re.compile(r'^[0-9a-f]{64}$')
ACTIONS = {
    'submit': ({'draft', 'returned', 'needs_review'}, {'drafter'}, 'pending_review'),
    'approve': ({'pending_review'}, {'reviewer'}, 'approved'),
    'return': ({'pending_review'}, {'reviewer'}, 'returned'),
    'publish': ({'approved'}, {'publisher'}, 'published'),
}


def _valid_hash(value):
    return isinstance(value, str) and bool(HASH.fullmatch(value))


def transition(item, action, actor, role, current_source_hash, at, reason=''):
    if not isinstance(actor, str) or not actor.strip() or action not in ACTIONS:
        raise PermissionError('invalid actor or action')
    allowed_states, roles, target = ACTIONS[action]
    if role not in roles:
        raise PermissionError('role cannot perform this action')
    if item.get('status') not in allowed_states:
        raise ValueError('invalid state transition')
    if action == 'publish' and (not item.get('reviewed_by') or not item.get('reviewed_at')):
        raise ValueError('publication requires recorded review evidence')
    if not _valid_hash(item.get('source_hash')) or not _valid_hash(current_source_hash):
        raise ValueError('valid source hashes are required')
    if item['source_hash'] != current_source_hash:
        raise ValueError('source changed; update the item before submitting or approving')
    if not isinstance(at, str) or not at.strip():
        raise ValueError('timestamp is required')
    if not isinstance(reason, str) or len(reason) > 1000 or (action == 'return' and not reason.strip()):
        raise ValueError('return requires a reason of at most 1000 characters')
    updated = {**item, 'status': target, 'revision': item['revision'] + 1,
               'reviewed_by': actor.strip() if action == 'approve' else item.get('reviewed_by') if action == 'publish' else None,
               'reviewed_at': at if action == 'approve' else item.get('reviewed_at') if action == 'publish' else None}
    event = {'item_id': item['id'], 'actor': actor.strip(), 'role': role, 'action': action,
             'from_status': item['status'], 'to_status': target, 'source_hash': item['source_hash'],
             'at': at, 'reason': reason.strip(), 'revision': updated['revision']}
    return updated, event


def source_changed(item, new_source_hash, at):
    if not _valid_hash(item.get('source_hash')) or not _valid_hash(new_source_hash):
        raise ValueError('valid source hashes are required')
    if new_source_hash == item.get('observed_source_hash', item['source_hash']):
        return dict(item), None
    updated = {**item, 'status': 'needs_review', 'revision': item['revision'] + 1,
               'observed_source_hash': new_source_hash, 'reviewed_by': None, 'reviewed_at': None}
    event = {'item_id': item['id'], 'actor': 'system', 'action': 'source_changed',
             'from_status': item['status'], 'to_status': 'needs_review',
             'source_hash': item['source_hash'], 'new_source_hash': new_source_hash,
             'at': at, 'revision': updated['revision']}
    return updated, event


def revise(item, actor, role, text, page, source_hash, at):
    if not isinstance(actor, str) or not actor.strip() or role != 'drafter':
        raise PermissionError('only a drafter may revise an item')
    if item.get('status') not in {'draft', 'returned', 'needs_review'}:
        raise ValueError('item cannot be revised in this state')
    if not isinstance(text, str) or not text.strip() or len(text) > 10000:
        raise ValueError('text must be 1-10000 characters')
    if isinstance(page, bool) or not isinstance(page, int) or page < 1 or not _valid_hash(source_hash):
        raise ValueError('page and source version are required')
    if not isinstance(at, str) or not at.strip():
        raise ValueError('timestamp is required')
    updated = {**item, 'text': text.strip(), 'page': page, 'source_hash': source_hash,
               'status': 'draft', 'revision': item['revision'] + 1, 'observed_source_hash': source_hash,
               'reviewed_by': None, 'reviewed_at': None}
    event = {'item_id': item['id'], 'actor': actor.strip(), 'role': role, 'action': 'revise',
             'from_status': item['status'], 'to_status': 'draft', 'source_hash': source_hash,
             'previous_source_hash': item.get('source_hash'), 'at': at, 'revision': updated['revision']}
    return updated, event
