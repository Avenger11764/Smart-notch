"""Publishes the staged release in next/release.json once Microsoft Store serves that version.

next/release.json:
  version    "7.3.13"
  changelog  [...]              what the app shows in Settings (same as package.json "changelog")
  notes      ["**Fixed:** ..."] bullet lines for CHANGELOG.md
  readme     "..."              the README's **Latest:** line, after the bold version label
  highlight / event             optional, copied into update.json as they are

When the Store's newest package is at least that version: update.json, CHANGELOG.md and README.md are
rewritten and next/release.json is deleted, so it runs once. A feed event (giveaway) stays until a later
release replaces it or its end date passes. Run with --dry-run to print what would change.
"""
import json, os, re, sys, urllib.request
from datetime import datetime, timezone

PRODUCT_ID = '9N1D46F5X565'
CATALOG = f'https://displaycatalog.mp.microsoft.com/v7.0/products?bigIds={PRODUCT_ID}&market=US&languages=en-us'
NEXT = os.path.join('next', 'release.json')


def ver(s):
    return tuple(int(x) for x in s.split('.'))


def store_version():
    with urllib.request.urlopen(urllib.request.Request(CATALOG, headers={'User-Agent': 'feed-publisher'}), timeout=30) as r:
        body = r.read().decode('utf8')
    found = re.findall(r'"PackageFullName":"[^"_]+_(\d+\.\d+\.\d+)\.\d+_', body)
    if not found:
        sys.exit('No package versions in the Store catalog response')
    return max(found, key=ver)


def main(dry):
    if not os.path.exists(NEXT):
        print('Nothing staged in next/release.json')
        return
    nxt = json.load(open(NEXT, encoding='utf8'))
    live = store_version()
    print(f'Store has {live}, staged {nxt["version"]}')
    if ver(live) < ver(nxt['version']):
        print('Not live yet')
        return

    old = json.load(open('update.json', encoding='utf8'))
    feed = {'version': nxt['version'], 'changelog': nxt['changelog']}
    for key in ('highlight', 'event'):
        if key in nxt:
            feed[key] = nxt[key]
    event = old.get('event')
    if 'event' not in feed and event and datetime.now(timezone.utc) < datetime.fromisoformat(event.get('until', '2000-01-01T00:00:00+00:00')):
        feed['event'] = event  # a running giveaway carries over to the next release

    changelog = open('CHANGELOG.md', encoding='utf8', newline='').read()
    nl = '\r\n' if '\r\n' in changelog else '\n'  # LF in the repo, CRLF in a Windows checkout
    head = '# Release notes' + nl + nl
    assert changelog.startswith(head)
    section = nl.join([f'## {nxt["version"]} — released', ''] + [f'- {n}' for n in nxt['notes']] + ['', ''])

    readme = open('README.md', encoding='utf8', newline='').read()
    start = readme.index('**Latest: ')
    end = readme.index('\n', start)
    end -= readme[end - 1] == '\r'
    latest = f'**Latest: {nxt["version"]} — live in Microsoft Store.** {nxt["readme"]}'

    if dry:
        print(json.dumps(feed, indent=2, ensure_ascii=False))
        print(section)
        print(latest)
        return
    open('update.json', 'w', encoding='utf8', newline='\n').write(json.dumps(feed, indent=2, ensure_ascii=False) + '\n')
    open('CHANGELOG.md', 'w', encoding='utf8', newline='').write(head + section + changelog[len(head):])
    open('README.md', 'w', encoding='utf8', newline='').write(readme[:start] + latest + readme[end:])
    os.remove(NEXT)
    print(f'Published {nxt["version"]}')


if __name__ == '__main__':
    main('--dry-run' in sys.argv)
