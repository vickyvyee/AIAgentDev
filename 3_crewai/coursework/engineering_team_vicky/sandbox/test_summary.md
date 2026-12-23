# test_backend.py
# -*- coding: utf-8 -*-
import os
import tempfile
import unittest
from unittest import mock

import backend


class BackendTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.old_cwd = os.getcwd()
        os.chdir(self.tmp.name)
        self.addCleanup(lambda: os.chdir(self.old_cwd))
        backend.IMAGE_DIR = 'art_images'

    def test_initialize_creates_tables(self):
        db = backend.ArtCuratorDB('artists.db')
        self.assertTrue(os.path.exists('artists.db'))
        self.assertTrue(os.path.isdir('art_images'))
        self.assertEqual(db.get_all_artists(), [])

    def test_upsert_and_get_artist(self):
        db = backend.ArtCuratorDB('artists.db')
        artist = db.upsert_artist('Claude Monet', 'Impressionism', 'Bio')
        self.assertEqual(artist['name'], 'Claude Monet')
        self.assertEqual(db.get_artist_by_name('Claude Monet')['id'], artist['id'])
        self.assertTrue(db.artist_exists('Claude Monet'))

    def test_add_and_fetch_artwork(self):
        db = backend.ArtCuratorDB('artists.db')
        artist = db.upsert_artist('Artist', 'Era', 'Bio')
        img = os.path.join('art_images', 'x.txt')
        with open(img, 'w', encoding='utf-8') as f:
            f.write('hello')
        art = db.add_artwork(artist['id'], 'Title', '1900', 'Analysis', img, 'manual_upload')
        artworks = db.get_artworks_for_artist(artist['id'])
        self.assertEqual(len(artworks), 1)
        self.assertEqual(artworks[0]['id'], art['id'])
        self.assertEqual(backend.build_gallery_items(artworks)[0][0], img)

    def test_build_artist_dropdown_choices(self):
        db = backend.ArtCuratorDB('artists.db')
        a = db.upsert_artist('B Artist', 'Era', 'Bio')
        db.upsert_artist('A Artist', 'Era', 'Bio')
        choices = backend.build_artist_dropdown_choices(db)
        self.assertEqual([c[0] for c in choices], ['A Artist', 'B Artist'])
        self.assertIn((a['name'], str(a['id'])), choices)

    def test_copy_image_to_library(self):
        src = 'source.jpg'
        with open(src, 'wb') as f:
            f.write(b'abc')
        dest = backend.copy_image_to_library(src, 'Artist', 'Title')
        self.assertTrue(os.path.exists(dest))
        self.assertTrue(dest.startswith('art_images'))

    def test_load_or_create_artist_existing_artist_skips_fetch(self):
        db = backend.ArtCuratorDB('artists.db')
        db.upsert_artist('Existing', 'Era', 'Bio')
        met = backend.MetMuseumClient()
        with mock.patch.object(met, 'fetch_artist_profile', side_effect=AssertionError('should not fetch')):
            artist, artworks = backend.load_or_create_artist(db, met, 'Existing')
        self.assertEqual(artist['name'], 'Existing')
        self.assertEqual(artworks, [])

    def test_load_or_create_artist_creates_fallback_on_failure(self):
        db = backend.ArtCuratorDB('artists.db')
        met = backend.MetMuseumClient()
        with mock.patch.object(met, 'fetch_artist_profile', side_effect=Exception('boom')):
            with mock.patch.object(met, 'fetch_public_domain_artworks', return_value=[]):
                artist, artworks = backend.load_or_create_artist(db, met, 'New Artist')
        self.assertEqual(artist['name'], 'New Artist')
        self.assertEqual(artworks, [])
        self.assertIn('Limited public-domain museum data', artist['biography_md'])

    def test_save_manual_artwork_and_view_model(self):
        db = backend.ArtCuratorDB('artists.db')
        artist = db.upsert_artist('Manual Artist', 'Era', 'Bio')
        src = 'upload.png'
        with open(src, 'wb') as f:
            f.write(b'pngdata')
        art = backend.save_manual_artwork(db, artist['id'], 'My Work', '2024', 'Notes', src)
        self.assertEqual(art['source'], 'manual_upload')
        vm = backend.get_artist_view_model(db, artist['id'])
        self.assertEqual(vm['artist']['id'], artist['id'])
        self.assertEqual(vm['artworks_count'], 1)
        self.assertEqual(len(vm['gallery_items']), 1)

    def test_format_helpers(self):
        self.assertEqual(backend.format_biography_md('X', '', '').splitlines()[2], 'No biography information was available yet.')
        self.assertEqual(backend.format_gallery_caption('Title', '1900', 'Analysis'), 'Title (1900) - Analysis')
        self.assertEqual(backend.slugify_name(''), 'artist')
        self.assertEqual(backend.sanitize_filename(''), 'file')


if __name__ == '__main__':
    unittest.main()
