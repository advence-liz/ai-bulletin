import unittest

import deepseek_probe as p


class ProbeTests(unittest.TestCase):
    def test_valid_output(self):
        p.validate({'items': [{'source_id': 'a', 'summary': '公开发布说明', 'evidence_type': 'publisher_claim'}]}, {'a'})

    def test_invented_source_is_rejected(self):
        with self.assertRaises(ValueError):
            p.validate({'items': [{'source_id': 'fake', 'summary': 'x', 'evidence_type': 'publisher_claim'}]}, {'a'})

    def test_omission_and_duplicate_are_rejected(self):
        with self.assertRaises(ValueError):
            p.validate({'items': []}, {'a'})
        with self.assertRaises(ValueError):
            p.validate({'items': [{'source_id': 'a', 'summary': 'x', 'evidence_type': 'publisher_claim'}] * 2}, {'a'})

    def test_extra_links_and_unsupported_evidence_are_rejected(self):
        with self.assertRaises(ValueError):
            p.validate({'items': [{'source_id': 'a', 'summary': 'x', 'evidence_type': 'independently_verified'}]}, {'a'})
        with self.assertRaises(ValueError):
            p.validate({'items': [{'source_id': 'a', 'summary': 'x', 'evidence_type': 'publisher_claim', 'url': 'https://fake.test'}]}, {'a'})
