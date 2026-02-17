import sys, os
# Ensure repository root is in sys.path
repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if repo_root not in sys.path:
    sys.path.insert(0, repo_root)

from backend.app.services.cninfo_service import fetch_cninfo_summary_and_announcements

code = '600519'
try:
    data = fetch_cninfo_summary_and_announcements(code)
    print('Summary (first 10 lines):')
    for line in data['summary'].splitlines()[:10]:
        print(line)
    print('---')
    print('Announcements count:', len(data['announcements']))
    for ann in data['announcements'][:5]:
        print(f"[{ann['date']}] {ann['title']} -> {ann['url']}")
except Exception as e:
    print('Error:', e)
