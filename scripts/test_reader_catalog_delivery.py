"""Regress delivery through existing pack identities, not a separate beta-only pack."""
import hashlib
import json
from pathlib import Path
import subprocess
import unittest
from validate_repository import git_json, source_id

ROOT = Path(__file__).resolve().parents[1]
BASELINE = 'b6a28f20293298bbd34674791f58b5a0caacd6da'
REQUESTED_READERS = {
    'keiyoushi.en.likemangain', 'keiyoushi.en.manhwatoon',
    'keiyoushi.en.xcomic', 'yomira.en.chikari', 'yomira.en.swarm',
    'yomira.en.toonverse', 'kagane',
}


class ReaderCatalogDeliveryTests(unittest.TestCase):
    def published_pack(self, pack_id):
        repository = json.loads((ROOT / 'repository.json').read_text())
        entry = next(p for p in repository['sourcePacks'] if p['packId'] == pack_id)
        prefix = 'https://raw.githubusercontent.com/Seanghost117/yomira-sources/main/'
        self.assertTrue(entry['manifestUrl'].startswith(prefix))
        raw = (ROOT / entry['manifestUrl'].removeprefix(prefix)).read_bytes()
        self.assertEqual('sha256:' + hashlib.sha256(raw).hexdigest(), entry['checksum'])
        pack = json.loads(raw)
        self.assertEqual(pack_id, pack['packId'])
        self.assertEqual(entry['sourceCount'], len(pack['definitions']))
        return entry, pack

    def existing_saved_profiles(self, pack):
        """Model an update where all previous profiles were saved locally."""
        pack_id = pack['packId']
        path = Path('packs') / pack_id / 'source-pack.json'
        raw = subprocess.check_output(['git', 'show', f'{BASELINE}:{path.as_posix()}'], cwd=ROOT)
        previous = json.loads(raw)
        snapshot = Path('releases') / previous['version'] / pack_id / 'source-pack.json'
        self.assertEqual((ROOT / snapshot).read_bytes(), raw)
        prior = {source_id(d): d for d in previous['definitions']}
        last = ROOT / 'releases/2026.12.26.8' / pack_id / 'source-pack.json'
        prior.update({source_id(d): d for d in json.loads(last.read_bytes())['definitions']})
        active = {source_id(d): d for d in pack['definitions']}
        retained = pack['retainInstalledSourceIds']
        self.assertCountEqual(retained, prior.keys() - active.keys())
        holds = json.loads((ROOT / 'source-master/reader-holds.json').read_text())['sources']
        saved = [h for h in holds if h['packId'] == pack_id and h['retainIfSaved']]
        destinations = {source_id(d) for other in ('yomira-curated', 'yomira-nsfw', 'yomira-novels')
                        if other != pack_id for d in self.published_pack(other)[1]['definitions']}
        self.assertTrue(set(retained) <= destinations)
        self.assertTrue(all(h['sourceId'] in active or h['sourceId'] in retained for h in saved))
        for row in saved:
            self.assertEqual(row['previousManifest'], snapshot.as_posix())
            self.assertTrue(row['diagnostic'] and row['diagnostic'] != 'passed')
        return {**active, **{i: prior[i] for i in retained}}

    def test_existing_curated_update_keeps_requested_saved_readers(self):
        _, pack = self.published_pack('yomira-curated')
        ids = self.existing_saved_profiles(pack).keys()
        self.assertFalse(REQUESTED_READERS - ids, 'Saved Curated readers must remain recoverable')

    def test_last_expanded_release_remains_available_for_existing_installs(self):
        path = Path("releases/2026.10.17.1/keiyoushi-core-expanded/source-pack.json")
        self.assertEqual(json.loads((ROOT / path).read_text()), git_json(BASELINE, path, ROOT))
        self.assertEqual(hashlib.sha256((ROOT / path).read_bytes()).hexdigest(),
                         "d35b661f09d0928d654d6b227f50239e739c5b5278976f39cf92b5be28ae5cb8")

    def test_updates_keep_all_prior_library_source_roots(self):
        for pack_id in ('yomira-curated', 'yomira-nsfw', 'yomira-novels'):
            with self.subTest(pack_id=pack_id):
                entry, pack = self.published_pack(pack_id)
                baseline = git_json(BASELINE, Path('packs') / pack_id / 'source-pack.json', ROOT)
                previous = {source_id(d) for d in baseline['definitions']}
                current = self.existing_saved_profiles(pack).keys()
                self.assertFalse(previous - current, 'Publication must not orphan old source identities')
                if pack == baseline:
                    continue
                self.assertGreater(tuple(map(int, entry['version'].split('.'))), tuple(map(int, baseline['version'].split('.'))))

    def test_fixed_reader_profiles_reach_existing_pack_updates(self):
        beta = json.loads((ROOT / 'releases/2026.10.15.1/yomira-reader-beta/source-pack.json').read_text())
        pack_id = 'yomira-curated'
        _, pack = self.published_pack(pack_id)
        definitions = self.existing_saved_profiles(pack)
        for fixed in beta['definitions']:
            identity = source_id(fixed)
            with self.subTest(pack=pack_id, source=identity):
                self.assertTrue(identity in definitions, identity)
                if identity not in definitions:
                    continue
                for field in ('sourceType', 'connectorEngine', 'connectorProfile', 'endpoints', 'flags', 'downloadPolicy', 'api'):
                    self.assertEqual(definitions[identity].get(field), fixed.get(field), field)

if __name__ == '__main__':
    unittest.main()
