"""Exercise the public feeds as a client would see them."""
import json
from pathlib import Path
import unittest
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
ACTIVE = {'yomira-curated', 'yomira-nsfw', 'yomira-novels'}


RECOVERY = {name + '-recovery' for name in ACTIVE}


def read(path):
    return json.loads((ROOT / path).read_text())


class ActiveCatalogTests(unittest.TestCase):
    def test_active_feeds_do_not_advertise_the_archive(self):
        entries = read('repository.json')['sourcePacks']
        self.assertCountEqual([p['packId'] for p in entries], ACTIVE)
        previews = read('repository-canary.json')['sourcePacks']
        candidates = [p for p in entries if p['releaseChannel'] == 'canary']
        # A repository with no entries is invalid in the app. Between previews,
        # the canary index must mirror the exact stable bytes and URLs.
        self.assertEqual(previews, candidates or entries)
        if not candidates:
            self.assertIn('stable', read('repository-canary.json')['releasePolicy']['channels'])
            self.assertTrue(all(p['releaseChannel'] == 'stable' and p['contractStatus'] == 'passed'
                                for p in entries))
        self.assertEqual({p.parent.name for p in ROOT.glob('packs/*/source-pack.json')}, ACTIVE | RECOVERY)

    def test_recovery_profiles_match_their_original_identities_and_show_warnings(self):
        import hashlib
        live = {d['sourceId'] for p in ACTIVE for d in read(f'packs/{p}/source-pack.json')['definitions'] if 'recoveryStatus' not in d}
        holds = {h['sourceId']: h for h in read('source-master/reader-holds.json')['sources']}
        recovered = set()
        for entry in read('repository.json')['sourcePacks']:
            pid = entry['packId']
            self.assertIn(pid, ACTIVE)
            self.assertEqual(entry['contractTier'], 'live')
            path = f"releases/{entry['version']}/{pid}/source-pack.json"
            self.assertEqual(entry['manifestUrl'], 'https://raw.githubusercontent.com/Seanghost117/yomira-sources/main/' + path)
            raw = (ROOT / path).read_bytes()
            self.assertEqual(raw, (ROOT / f'packs/{pid}/source-pack.json').read_bytes())
            self.assertEqual('sha256:' + hashlib.sha256(raw).hexdigest(), entry['checksum'])
            pack = read(path)
            report = read(f'packs/{pid}/validation-report.json')
            self.assertEqual(report['state'], 'Valid')
            self.assertEqual(report['installableCount'], len(pack['definitions']))
            self.assertEqual(entry['verifiedSourceCount'], sum(
                'recoveryStatus' not in d for d in pack['definitions']))
            for d in pack['definitions']:
                if 'recoveryStatus' not in d:
                    continue
                sid = d['sourceId']
                self.assertNotIn(sid, live | recovered)
                recovered.add(sid)
                h = holds[sid]
                original = ROOT / f'source-master/definitions/{sid}.json'
                before = read(original) if original.exists() else next(
                    x for x in read(h['previousManifest'])['definitions'] if x['sourceId'] == sid)
                for key in ['id','sourceId','baseUrl','base_url','endpoints','connectorEngine','headers']:
                    self.assertEqual(before.get(key), d.get(key), (sid, key))
                status = d['recoveryStatus']
                warning = {
                    'browser_verification': 'Verify',
                    'migration_only': 'Offline',
                    'retest': 'Retesting',
                    'partial': 'Limited',
                }[status]
                self.assertEqual(d['name'], d['displayName'])
                self.assertTrue(d['name'].endswith(warning))
                if status == 'browser_verification':
                    self.assertIs(d['browserVerificationRequired'], True)
                    self.assertEqual(d['recoveryCheck']['result'], 'BROWSER_VERIFICATION_REQUIRED')
                if status == 'partial':
                    self.assertEqual(d['recoveryCheck']['result'], 'PARTIAL')
                    self.assertTrue(d['recoveryCheck']['diagnostic'].strip())
                    self.assertTrue(d['recoveryCheck']['unavailableHost'].endswith('.' + urlsplit(d['baseUrl']).hostname))
                if status == 'retest':
                    self.assertEqual(d['recoveryCheck']['result'], 'ok')
        self.assertSetEqual(recovered, set(holds))

    def test_manhwatop_recovers_in_place_with_original_library_identity(self):
        def profiles(path):
            return {d['sourceId']: d for d in read(path)['definitions']}
        old = profiles('releases/2026.12.31.2/yomira-curated-recovery/source-pack.json')
        current = profiles('packs/yomira-curated/source-pack.json')
        sid = 'keiyoushi.en.manhwatop'
        self.assertEqual(old[sid]['recoveryStatus'], 'migration_only')
        self.assertEqual(current[sid]['recoveryStatus'], 'partial')
        self.assertEqual(current[sid]['recoveryCheck']['diagnostic'], 'HTTP_521')
        self.assertGreater(tuple(map(int, current[sid]['version'].split('.'))),
                           tuple(map(int, old[sid]['version'].split('.'))))
        self.assertEqual(current['keiyoushi.en.s2manga']['recoveryStatus'], 'migration_only')

    def test_chikari_novel_has_a_separate_text_catalog(self):
        novel = next(d for d in read('packs/yomira-novels/source-pack.json')['definitions']
                     if d['sourceId'] == 'yomira.en.chikarinovel')
        self.assertEqual(novel['contentKind'], 'light_novel')
        self.assertTrue(novel['capabilities']['textPages'])
        self.assertFalse(novel['capabilities']['imagePages'])
        self.assertFalse(novel['adultContent'])
        self.assertTrue(novel['provenance']['mayContainMatureContent'])
        for name in ('popular', 'latest', 'search'):
            url = novel['endpoints'][name]['url']
            self.assertIn('type=novel', urlsplit(url).query.split('&'))
        self.assertEqual(novel['endpoints']['details']['url'], '{base}/api/novels/{id}')
        self.assertEqual(novel['endpoints']['pages']['url'], '{base}/api/novels/{id}/chapters/{chapter_url}/read')

    def test_each_active_source_has_a_reader_contract(self):
        ids = set()
        hosts = set()
        for pack in sorted(ACTIVE):
            with self.subTest(pack=pack):
                defs = read(f'packs/{pack}/source-pack.json')['definitions']
                for source in defs:
                    if 'recoveryStatus' in source:
                        continue
                    host = urlsplit(source['baseUrl']).hostname.removeprefix('www.')
                    self.assertNotIn(host, hosts, source['sourceId'])
                    hosts.add(host)
                for filename in ['pack-summary', 'validation-report']:
                    metadata = read(f'packs/{pack}/{filename}.json')
                    self.assertEqual(metadata['sourceCount'], len(defs))
                    self.assertEqual(metadata['installableCount'], len(defs))
                path = f'contracts/{pack}.json'
                self.assertTrue((ROOT / path).exists(), path)
                cases = read(path)['contracts']
                self.assertCountEqual([c['sourceId'] for c in cases], [d['sourceId'] for d in defs if 'recoveryStatus' not in d])
                for case in cases:
                    self.assertNotIn(case['sourceId'], ids)
                    ids.add(case['sourceId'])
                    self.assertTrue(case['searchQuery'].strip())
                    expected = {'search', 'details', 'chapters', 'pages',
                                'textPages' if pack == 'yomira-novels' else 'imagePages'}
                    self.assertFalse(expected - set(case['requiredCapabilities']), case['sourceId'])

    def test_pending_overlays_are_published_only_as_previews(self):
        packs = {p: read(f'packs/{p}/source-pack.json') for p in ACTIVE}
        master = read('source-master/curation.json')
        published = {d['sourceId']: (p, d) for p in packs.values() for d in p['definitions']
                     if 'recoveryStatus' not in d}
        ids = list(published)
        self.assertCountEqual([d['sourceId'] for d in master['readyDefinitions']], ids)
        holds = read(master['readerHolds'])['sources']
        self.assertEqual(len(holds), len({h['sourceId'] for h in holds}))
        for hold in holds:
            self.assertNotIn(hold['sourceId'], ids)
            if hold['retainIfSaved']:
                prior = read(hold['previousManifest'])
                self.assertEqual(hold['packId'], prior['packId'])
                self.assertIn(hold['sourceId'], {d['sourceId'] for d in prior['definitions']})
            else:
                path = 'source-master/definitions/' + hold['sourceId'] + '.json'
                self.assertEqual(hold['definitionPath'], path)
                self.assertEqual(read(path)['sourceId'], hold['sourceId'])
            self.assertNotIn(hold['lastStep'], ('', 'read'))
            self.assertNotIn(hold['diagnostic'], ('', 'passed'))
        for entry in master['readyDefinitions']:
            with self.subTest(source=entry['sourceId']):
                pack, definition = published[entry['sourceId']]
                if entry['status'] == 'verified':
                    self.assertEqual(pack['releaseChannel'], 'stable')
                    self.assertEqual(pack['contractStatus'], 'passed')
                else:
                    self.assertEqual(entry['status'], 'pending_live_validation')
                    self.assertEqual(pack['releaseChannel'], 'canary')
                    self.assertEqual(pack['contractStatus'], 'pending')
                overlay = read(entry['definitionPath'].removeprefix('extensions/'))
                self.assertEqual(overlay['sourceId'], entry['sourceId'])
                if overlay.get('nsfw') and not definition['nsfw']:
                    overlay.setdefault('provenance', {})['mayContainMatureContent'] = True
                for key in ('nsfw', 'adultContent', 'version'):
                    overlay[key] = definition[key]
                self.assertEqual(overlay, definition)

    def test_priority_index_tracks_matches_and_holds(self):
        index = read(read('source-master/curation.json')['priorityIndex'])
        ids = {d['sourceId'] for p in ACTIVE for d in read(f'packs/{p}/source-pack.json')['definitions'] if 'recoveryStatus' not in d}
        for section in ['manga', 'manhwa', 'manhuaReview']:
            rows = index[section]
            self.assertEqual(len({r['name'] for r in rows}), 20)
            if section != 'manhuaReview':
                self.assertEqual([r['rank'] for r in rows], list(range(1, 21)))
            else:
                self.assertFalse(any('rank' in r for r in rows))
            for row in rows:
                self.assertNotEqual('sourceId' in row, 'holdReason' in row)
                if 'sourceId' in row:
                    self.assertIn(row['sourceId'], ids)
                else:
                    self.assertTrue(row['holdReason'].strip())

    def test_three_packs_preserve_every_source_once_and_separate_explicit_sites(self):
        rules = read('source-master/catalog-placement.json')
        prior = []
        for pid in ACTIVE:
            prior.extend(read(f'releases/2026.12.26.8/{pid}/source-pack.json')['definitions'])
            prior.extend(read(f'packs/{pid}-recovery/source-pack.json')['definitions'])
        current = []
        for entry in read('repository.json')['sourcePacks']:
            pid = entry['packId']
            pack = read(f'packs/{pid}/source-pack.json')
            self.assertEqual(pack['displayName'], entry['displayName'])
            self.assertEqual(entry['nsfw'], pid == 'yomira-nsfw')
            for d in pack['definitions']:
                sid = d['sourceId']
                current.append(sid)
                self.assertEqual(sid in rules['novels'], pid == 'yomira-novels')
                self.assertEqual(sid in rules['explicitOnly'], pid == 'yomira-nsfw')
                self.assertIs(d['nsfw'], entry['nsfw'])
                self.assertIs(d['adultContent'], entry['nsfw'])
        self.assertEqual(len(current), len(set(current)))
        self.assertCountEqual(current, [d['sourceId'] for d in prior])
