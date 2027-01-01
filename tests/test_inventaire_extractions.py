"""CI bridge for the reserve; no admission to the core implied."""
from pathlib import Path
import json
import unittest
from inventaire.tests.test_extractions import (
    Composition, EquipmentExtraction, ExchangeExtraction, GraphicExtraction,
    SocialExtraction, SpatialExtraction,
)


class ReserveIndex(unittest.TestCase):
    def test_inventory_paths_and_dependencies(self):
        root=Path(__file__).resolve().parents[1]
        index=json.loads((root/'inventaire/index.json').read_text(encoding='utf-8'))
        entries=[]
        for family in index['families']:
            record=json.loads((root/family['index']).read_text(encoding='utf-8'))
            self.assertEqual(family['family'],record['family'])
            self.assertEqual(family['count'],len(record['entries']))
            entries.extend(record['entries'])
        identities={entry['id'] for entry in entries}
        self.assertEqual(len(identities),len(entries))
        for item in entries:
            self.assertTrue((root/item['path']).exists(),item['id'])
            self.assertTrue((root/item['path']).resolve().is_relative_to(root))
            self.assertTrue(item['world_genres'])
            if item['kind']=='operator':
                self.assertEqual(item['world_genres'],['all'])
                self.assertIsNone(item['universe'])
                self.assertTrue(set(item['dependencies'])<=identities)

if __name__=='__main__': unittest.main()
