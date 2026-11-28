"""The games an APK carries by default: nxGames is the profiles whose readiness.tsv has a status row.
A playable profile must ship shader_map.tsv for targeted Prepare; a bring-up profile may omit it and let the on-device packer do a full scan from the dump."""
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
PROPS = REPO / 'android/app/gradle.properties'


def default_games():
    for line in PROPS.read_text(encoding='utf-8').splitlines():
        if line.startswith('nxGames='): return [g.strip() for g in line[len('nxGames='):].split(',') if g.strip()]
    return []


def android_profiles():
    out = {}
    for t in (REPO / 'dm/games').glob('*/readiness.tsv'):
        for line in t.read_text(encoding='utf-8').splitlines():
            c = line.split('\t')
            if len(c) >= 2 and c[0] == 'status' and c[1].strip() in ('playable', 'bring-up'):
                out[t.parent.name] = c[1].strip()
    return out


class Games(unittest.TestCase):
    def test_every_supported_game_by_default(self):
        games = default_games()
        self.assertTrue(games, 'gradle.properties has no nxGames row')
        self.assertEqual(len(games), len(set(games)), 'a game twice in nxGames')
        profiles = android_profiles()
        self.assertEqual(set(games), set(profiles), 'nxGames must be the profiles with a readiness.tsv status row')
        self.assertEqual(games[0], '040074A01BF12000', 'the first (the default game, the self-test\'s host) stays Donkey Kong Bananza')

    def test_listed_games_have_what_the_build_reads(self):
        profiles = android_profiles()
        for g in default_games():
            d = REPO / 'dm/games' / g
            self.assertTrue((d / 'game.tsv').is_file(), f'{g}: no game.tsv')
            self.assertTrue(any(l.startswith('build\t') for l in (d / 'game.tsv').read_text(encoding='utf-8').splitlines()), f'{g}: no build row (Prepare checks dumps against them)')
            if profiles[g] == 'playable':
                self.assertTrue((d / 'shader_map.tsv').is_file(), f'{g}: playable profile has no shader_map.tsv (targeted Prepare needs it)')

    def test_no_single_game_default(self):   # the old one-game default (nxGame) is gone: build.gradle reads nxGames
        self.assertNotIn('\nnxGame=', '\n' + PROPS.read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
