import json
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

SCOPES = ['https://www.googleapis.com/auth/drive']
creds = Credentials.from_authorized_user_file('token.json', SCOPES)
service = build('drive', 'v3', credentials=creds)

with open('synced.json', 'r', encoding='utf-8') as f:
    synced_data = json.load(f)

with open('drive_cache.json', 'r', encoding='utf-8') as f:
    cache = json.load(f)

# Find all active drive_file_ids recorded in manifest
manifest_ids = set()
for rec in synced_data.get('records', {}).values():
    fid = rec.get('drive_file_id')
    if fid:
        manifest_ids.add(fid)

deleted_count = 0
kept_count = 0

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
        
        # Decide which one to keep: prefer the one in manifest_ids, or the newest one
        keep_cand = None
        for m in reversed(matching):
            if m.get('id') in manifest_ids:
                keep_cand = m
                break
        if not keep_cand:
            keep_cand = matching[-1]

        for m in matching:
            fid = m.get('id')
            if fid == keep_cand.get('id'):
                kept_count += 1
                print(f"KEEPING: {d} (ID: {fid}) in folder {key}")
            else:
                try:
                    # Move to trash or permanently delete
                    service.files().delete(fileId=fid, supportsAllDrives=True).execute()
                    deleted_count += 1
                    print(f"DELETED DUPLICATE: {d} (ID: {fid}) from folder {key}")
                except Exception as e:
                    print(f"ERROR deleting {fid}: {e}")

print(f"\nCleanup finished: Kept {kept_count} primary files, Deleted {deleted_count} duplicate files.")
