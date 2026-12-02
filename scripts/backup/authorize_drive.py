"""Run locally on the administrator's computer, never on a public server.
Requires: python -m pip install google-auth-oauthlib
Only grants access to files created/opened with this OAuth app (drive.file).
Does not upload backups, read member data, or print credentials.
"""
import json
import os
from pathlib import Path
import tkinter as tk
from tkinter import filedialog

from google_auth_oauthlib.flow import InstalledAppFlow


def main():
    root = tk.Tk()
    root.withdraw()
    print('Pilih JSON client Desktop GMPI Backup. Jangan bagikan isinya.')
    selected = filedialog.askopenfilename(
        title='Pilih JSON client GMPI Backup',
        initialdir=str(Path.home() / 'Downloads'),
        filetypes=[('OAuth client JSON', '*.json')],
    )
    root.destroy()
    if not selected:
        print('Dibatalkan. Tidak ada perubahan.')
        return
    config = json.loads(Path(selected).read_text(encoding='utf-8-sig'))
    client = config.get('installed', {})
    if (client.get('project_id') != 'gmpi-backup'
            or client.get('auth_uri') != 'https://accounts.google.com/o/oauth2/auth'
            or client.get('token_uri') != 'https://oauth2.googleapis.com/token'):
        raise ValueError('Wrong client configuration')
    destination = Path.home() / 'GMPI-Backup-Private' / 'drive-credentials.json'
    if destination.exists():
        print('File izin sudah ada di GMPI-Backup-Private. Tidak ditimpa.')
        return
    print('Browser akan membuka Google. Pilih gmpisda@gmail.com dan periksa izin.')
    flow = InstalledAppFlow.from_client_config(
        config, scopes=['https://www.googleapis.com/auth/drive.file'],
        autogenerate_code_verifier=True,
    )
    credentials = flow.run_local_server(
        host='localhost', port=0, open_browser=True, timeout_seconds=300,
        authorization_prompt_message='',
        success_message='Izin diterima. Tutup tab ini dan kembali ke PowerShell. Jangan bagikan URL.',
        access_type='offline', prompt='consent',
        login_hint='gmpisda@gmail.com',
    )
    if not credentials.refresh_token:
        raise ValueError('No offline authorization')
    destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    # Exclusive create avoids replacing an existing authorization accidentally.
    fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as output:
        output.write(credentials.to_json())
    print('BERHASIL: izin disimpan di folder pribadi GMPI-Backup-Private, file drive-credentials.json.')
    print('File berisi token rahasia. Jangan kirim ke chat, repository, atau folder bersama.')
    print('Backup belum berjalan. Jangan hapus file sebelum tahap konfigurasi Secrets selesai.')


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('Dibatalkan.')
    except Exception:
        # OAuth exception text may contain codes, URLs or tokens: never echo it.
        print('Proses belum berhasil. Tidak ada detail token yang ditampilkan.')
        print('Pastikan JSON berasal dari client Desktop proyek gmpi-backup dan izin Google disetujui.')
        raise SystemExit(1)
