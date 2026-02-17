import json, sys
from backend.app.services.cninfo_service import fetch_cninfo_summary_and_announcements
code='600519'
try:
    data = fetch_cninfo_summary_and_announcements(code)
    print('summary lines:', len(data['summary'].splitlines()))
    print('first 5 lines of summary:')
    for line in data['summary'].splitlines()[:5]:
        print(line)
    print('announcements count:', len(data['announcements']))
    for ann in data['announcements'][:3]:
        print(' -', ann['date'], ann['title'], ann['url'])
except Exception as e:
    print('error', e)
