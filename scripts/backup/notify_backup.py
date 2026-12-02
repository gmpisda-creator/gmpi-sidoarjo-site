"""Fixed-recipient backup status email. No data, archive, or raw errors in mail/logs."""
import os
import re
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path

ACCOUNT = 'gmpisda@gmail.com'


def build_message(status, repository, run_id):
    if status not in {'success', 'failure', 'cancelled', 'skipped'}:
        raise ValueError('Invalid status')
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository):
        raise ValueError('Invalid repository')
    if not re.fullmatch(r'[0-9]+', run_id):
        raise ValueError('Invalid run')
    labels = {'success': 'BERHASIL', 'failure': 'GAGAL',
              'cancelled': 'DIBATALKAN', 'skipped': 'TIDAK DIJALANKAN'}
    message = EmailMessage()
    message['From'] = ACCOUNT
    message['To'] = ACCOUNT
    message['Subject'] = f'[GMPI Backup] {labels[status]} — proses #{run_id}'
    detail = ('Arsip terenkripsi berhasil diunggah; ukuran, checksum, dan izin privat diperiksa. '
              'Ini bukan uji pemulihan penuh untuk arsip baru.' if status == 'success' else
              'Backup belum dinyatakan berhasil. Periksa hasil proses sebelum mengandalkannya.')
    message.set_content(f'Status backup GMPI: {labels[status]}\n\n{detail}\n\n'
                        f'Hasil proses: https://github.com/{repository}/actions/runs/{run_id}\n\n'
                        'Email ini tidak melampirkan data anggota, foto, atau arsip backup.\n'
                        'Jadwal harian sekitar 02.00 WIB; GitHub dapat menunda jadwal.\n')
    return message


def report(text):
    print(text)
    summary = os.environ.get('GITHUB_STEP_SUMMARY')
    if summary:
        with Path(summary).open('a', encoding='utf-8') as handle:
            handle.write(text + '\n')


def main():
    password = os.environ.get('BACKUP_GMAIL_APP_PASSWORD', '').replace(' ', '').strip()
    if not password:
        report('EMAIL NOT CONFIGURED: backup result is separate; add BACKUP_GMAIL_APP_PASSWORD to enable mail.')
        return 0
    try:
        message = build_message(os.environ['BACKUP_RESULT'], os.environ['GITHUB_REPOSITORY'],
                                os.environ['GITHUB_RUN_ID'])
        with smtplib.SMTP_SSL('smtp.gmail.com', 465, context=ssl.create_default_context(), timeout=30) as smtp:
            smtp.login(ACCOUNT, password)
            refused = smtp.send_message(message)
            if refused:
                raise RuntimeError('Recipient refused')
    except Exception:
        # SMTP responses can contain addresses or credential details. Never print them.
        report('EMAIL FAILED: check the Gmail App Password and Google account settings privately. Backup result is unchanged.')
        return 1
    report('EMAIL ACCEPTED by Gmail for gmpisda@gmail.com. Inbox delivery is not guaranteed; check spam if absent.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
