import json
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

SCOPES = ['https://www.googleapis.com/auth/drive']
creds = Credentials.from_authorized_user_file('token.json', SCOPES)
service = build('drive', 'v3', credentials=creds)

with open('drive_cache.json', 'r', encoding='utf-8') as f:
    cache = json.load(f)

total_dups = 0
for key, folder_id in cache.items():
    if not isinstance(folder_id, str) or key in ('drive_root', 'level_root', 'semester_root'):
        continue
    q = f"'{folder_id}' in parents and trashed = false"
    res = service.files().list(
        q=q, supportsAllDrives=True, includeItemsFromAllDrives=True,
        fields='files(id, name, createdTime, size, md5Checksum)'
    ).execute()
    files = res.get('files', [])
    names = [f.get('name') for f in files]
    dup_names = {n for n in names if names.count(n) > 1}
    for d in sorted(dup_names):
        matching = [f for f in files if f.get('name') == d]
        matching.sort(key=lambda x: x.get('createdTime', ''))
        total_dups += (len(matching) - 1)
        print(f"=== {key} | {d} (Count: {len(matching)}) ===")
        for idx, m in enumerate(matching):
            print(f"  [{idx}] ID: {m.get('id')} | Created: {m.get('createdTime')} | Size: {m.get('size')}")

print(f"\nTotal redundant duplicate files to delete: {total_dups}")
