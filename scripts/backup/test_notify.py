import os
import unittest
from unittest.mock import patch, MagicMock
from notify_backup import build_message, main, ACCOUNT


class NotificationTests(unittest.TestCase):
    def test_all_results_and_fixed_recipient(self):
        for status in ('success', 'failure', 'cancelled', 'skipped'):
            message = build_message(status, 'owner/repo', '123')
            self.assertEqual(message['To'], ACCOUNT)
            self.assertIn('/owner/repo/actions/runs/123', message.get_content())
            self.assertFalse(message.is_multipart())
        self.assertIn('BERHASIL', build_message('success', 'owner/repo', '123')['Subject'])
        self.assertIn('GAGAL', build_message('failure', 'owner/repo', '123')['Subject'])

    def test_invalid_metadata_rejected(self):
        for args in [('unknown', 'owner/repo', '123'), ('success', 'bad\nTo: other', '123'),
                     ('success', 'owner/repo', 'abc')]:
            with self.assertRaises(ValueError):
                build_message(*args)

    @patch.dict(os.environ, {}, clear=True)
    @patch('notify_backup.smtplib.SMTP_SSL')
    @patch('notify_backup.report')
    def test_missing_secret_does_not_connect(self, report, smtp):
        self.assertEqual(main(), 0)
        smtp.assert_not_called()
        self.assertIn('NOT CONFIGURED', report.call_args.args[0])

    @patch.dict(os.environ, {'BACKUP_GMAIL_APP_PASSWORD': 'fake', 'BACKUP_RESULT': 'failure',
                            'GITHUB_REPOSITORY': 'owner/repo', 'GITHUB_RUN_ID': '123'}, clear=True)
    @patch('notify_backup.smtplib.SMTP_SSL')
    @patch('notify_backup.report')
    def test_delivery_and_safe_failure(self, report, smtp):
        client = smtp.return_value.__enter__.return_value
        client.send_message.return_value = {}
        self.assertEqual(main(), 0)
        client.login.assert_called_once_with(ACCOUNT, 'fake')
        client.login.side_effect = RuntimeError('sensitive error')
        self.assertEqual(main(), 1)
        self.assertNotIn('sensitive', report.call_args.args[0])
