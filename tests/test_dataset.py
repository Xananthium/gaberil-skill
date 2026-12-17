"""The players' words, and the notes they were given, stay exactly as sent.

The players were promised that nobody would edit their words. This test is
how the repository keeps that promise. Everything listed in
dataset/SHA256SUMS must match its checksum, and nothing may be added to or
removed from the frozen places without the list saying so.

Frozen: the pilot data, the two folders of notes that pilot players were
given, and the word list they were given. The rest of the kit (its scripts,
its READ-ME, the notes for command-line players) is living code.
"""
import hashlib
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
DATASET = os.path.join(os.path.dirname(HERE), "dataset")
FROZEN_FOLDERS = ("gaberil-dataset-pilot", "gaberil-dataset-kit/pilot",
                  "gaberil-dataset-kit/pilot-mixed")
FROZEN_FILES = ("gaberil-dataset-kit/wordlist-frozen.txt",)


def listed():
    sums = {}
    with open(os.path.join(DATASET, "SHA256SUMS"), encoding="utf-8") as fh:
        for row in fh:
            if row.strip():
                digest, name = row.rstrip("\n").split("  ", 1)
                sums[name] = digest
    return sums


def on_disk():
    found = set(f for f in FROZEN_FILES
                if os.path.exists(os.path.join(DATASET, *f.split("/"))))
    for folder in FROZEN_FOLDERS:
        for root, _, files in os.walk(os.path.join(DATASET,
                                                   *folder.split("/"))):
            for name in files:
                full = os.path.join(root, name)
                found.add(os.path.relpath(full, DATASET).replace(os.sep, "/"))
    return found


class TheDatasetIsAsItWasSent(unittest.TestCase):
    def test_every_listed_file_is_unchanged(self):
        changed = []
        for name, digest in listed().items():
            path = os.path.join(DATASET, *name.split("/"))
            if not os.path.exists(path):
                continue  # reported by the next test
            with open(path, "rb") as fh:
                if hashlib.sha256(fh.read()).hexdigest() != digest:
                    changed.append(name)
        self.assertEqual(changed, [], "these files were edited")

    def test_nothing_was_added_or_removed(self):
        sums, found = set(listed()), on_disk()
        self.assertEqual(sorted(sums - found), [], "listed but missing")
        self.assertEqual(sorted(found - sums), [], "present but not listed")

    def test_the_list_covers_every_frozen_place(self):
        names = list(listed())
        self.assertGreater(len(names), 200)
        for folder in FROZEN_FOLDERS:
            self.assertTrue(any(n.startswith(folder + "/") for n in names))
        for name in FROZEN_FILES:
            self.assertIn(name, names)

    def test_every_exchange_in_the_pilot_is_listed(self):
        turns = [n for n in listed()
                 if n.startswith("gaberil-dataset-pilot/exchanges/")
                 and n.endswith("/turns.jsonl")]
        self.assertEqual(len(turns), 28)

    def test_the_folder_says_its_own_licence(self):
        with open(os.path.join(DATASET, "LICENSE.md"), encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("CC-BY-4.0", text)
        self.assertIn("Margaret Corvid and Claude, with the Gaberil "
                      "community, gaberil.lorepunk.ai", text)


if __name__ == "__main__":
    unittest.main()
