import unittest
from poc import review_workflow


class ReviewWorkflowTest(unittest.TestCase):
    def setUp(self):
        self.item = {'id': 'item-1', 'company': 'cpall', 'text': 'Example', 'page': 3,
                     'source_id': 'report', 'source_hash': 'a' * 64,
                     'status': 'draft', 'revision': 1, 'reviewed_by': None, 'reviewed_at': None}

    def test_drafter_submits_and_reviewer_approves_with_trace(self):
        submitted, event = review_workflow.transition(self.item, 'submit', 'writer-1', 'drafter', self.item['source_hash'], '2026-12-17T00:00:00Z')
        self.assertEqual((submitted['status'], submitted['revision']), ('pending_review', 2))
        approved, audit = review_workflow.transition(submitted, 'approve', 'reviewer-1', 'reviewer', self.item['source_hash'], '2026-12-17T01:00:00Z')
        self.assertEqual((approved['status'], approved['reviewed_by'], approved['reviewed_at']), ('approved', 'reviewer-1', '2026-12-17T01:00:00Z'))
        self.assertEqual((audit['actor'], audit['from_status'], audit['to_status'], audit['source_hash']), ('reviewer-1', 'pending_review', 'approved', 'a' * 64))
        self.assertEqual(event['actor'], 'writer-1')

    def test_unauthorized_or_missing_actor_cannot_approve(self):
        pending = {**self.item, 'status': 'pending_review'}
        for actor, role in [('writer', 'drafter'), ('', 'reviewer'), ('stranger', 'viewer')]:
            with self.subTest(role=role), self.assertRaises(PermissionError):
                review_workflow.transition(pending, 'approve', actor, role, self.item['source_hash'], '2026-12-17T01:00:00Z')

    def test_stale_document_cannot_be_approved(self):
        pending = {**self.item, 'status': 'pending_review'}
        with self.assertRaises(ValueError):
            review_workflow.transition(pending, 'approve', 'reviewer', 'reviewer', 'b' * 64, '2026-12-17T01:00:00Z')

    def test_return_requires_reason_and_resubmission(self):
        pending = {**self.item, 'status': 'pending_review'}
        with self.assertRaises(ValueError):
            review_workflow.transition(pending, 'return', 'reviewer', 'reviewer', self.item['source_hash'], '2026-12-17T01:00:00Z')
        returned, event = review_workflow.transition(pending, 'return', 'reviewer', 'reviewer', self.item['source_hash'], '2026-12-17T01:00:00Z', reason='Check page')
        self.assertEqual((returned['status'], event['reason']), ('returned', 'Check page'))
        revised, _ = review_workflow.transition(returned, 'submit', 'writer', 'drafter', self.item['source_hash'], '2026-12-17T02:00:00Z')
        self.assertEqual(revised['status'], 'pending_review')

    def test_new_source_marks_approved_item_for_review(self):
        approved = {**self.item, 'status': 'approved', 'reviewed_by': 'reviewer', 'reviewed_at': '2026-12-17T00:00:00Z'}
        changed, event = review_workflow.source_changed(approved, 'b' * 64, '2026-12-17T02:00:00Z')
        self.assertEqual((changed['status'], changed['reviewed_by']), ('needs_review', None))
        self.assertEqual((event['source_hash'], event['new_source_hash']), ('a' * 64, 'b' * 64))
        self.assertEqual(approved['status'], 'approved')

    def test_drafter_revises_text_and_source_before_resubmission(self):
        stale = {**self.item, 'status': 'needs_review'}
        revised, event = review_workflow.revise(stale, 'writer', 'drafter', 'Updated', 4, 'b' * 64, '2026-12-17T02:00:00Z')
        self.assertEqual((revised['text'], revised['page'], revised['source_hash'], revised['status']), ('Updated', 4, 'b' * 64, 'draft'))
        self.assertEqual(event['action'], 'revise')
        submitted, _ = review_workflow.transition(revised, 'submit', 'writer', 'drafter', 'b' * 64, '2026-12-17T03:00:00Z')
        self.assertEqual(submitted['status'], 'pending_review')
        with self.assertRaises(PermissionError):
            review_workflow.revise(stale, 'reader', 'viewer', 'Bad', 4, 'b' * 64, '2026-12-17T02:00:00Z')

    def test_only_publisher_can_publish_approved_item_and_keeps_reviewer(self):
        approved = {**self.item, 'status': 'approved', 'reviewed_by': 'reviewer', 'reviewed_at': '2026-12-17T01:00:00Z'}
        with self.assertRaises(PermissionError):
            review_workflow.transition(approved, 'publish', 'writer', 'drafter', self.item['source_hash'], '2026-12-17T02:00:00Z')
        published, event = review_workflow.transition(approved, 'publish', 'publisher', 'publisher', self.item['source_hash'], '2026-12-17T02:00:00Z')
        self.assertEqual((published['status'], published['reviewed_by'], published['reviewed_at']), ('published', 'reviewer', '2026-12-17T01:00:00Z'))
        self.assertEqual(event['actor'], 'publisher')

    def test_publish_requires_evidence_of_review(self):
        approved = {**self.item, 'status': 'approved'}
        with self.assertRaises(ValueError):
            review_workflow.transition(approved, 'publish', 'publisher', 'publisher', self.item['source_hash'], '2026-12-17T02:00:00Z')

    def test_repeated_source_change_is_idempotent(self):
        approved = {**self.item, 'status': 'approved', 'reviewed_by': 'r', 'reviewed_at': '2026-12-17T01:00:00Z'}
        changed, _ = review_workflow.source_changed(approved, 'b' * 64, '2026-12-17T02:00:00Z')
        unchanged, event = review_workflow.source_changed(changed, 'b' * 64, '2026-12-17T03:00:00Z')
        self.assertEqual(unchanged['revision'], changed['revision'])
        self.assertIsNone(event)
