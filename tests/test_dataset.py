"""The dataset folders stay exactly as they were sent.

The players were promised that nobody would edit their words. This test is
how the repository keeps that promise: every file under the two dataset
folders must match dataset/SHA256SUMS, and nothing may be added or removed
without the list saying so.
"""
import hashlib
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
DATASET = os.path.join(os.path.dirname(HERE), "dataset")
FOLDERS = ("gaberil-dataset-kit", "gaberil-dataset-pilot")


def listed():
    sums = {}
    with open(os.path.join(DATASET, "SHA256SUMS"), encoding="utf-8") as fh:
        for row in fh:
            if row.strip():
                digest, name = row.rstrip("\n").split("  ", 1)
                sums[name] = digest
    return sums


# Running the kit where it sits leaves these behind. They are not part of
# what was sent, and .gitignore keeps them out of the repository.
MADE_BY_RUNNING = ("node_modules", "runs")
MADE_FILES = ("package-lock.json",)


def on_disk():
    found = set()
    for folder in FOLDERS:
        for root, dirs, files in os.walk(os.path.join(DATASET, folder)):
            dirs[:] = [d for d in dirs if d not in MADE_BY_RUNNING]
            for name in files:
                if name in MADE_FILES or (name.startswith("spent")
                                          and name.endswith(".jsonl")):
                    continue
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

    def test_the_list_covers_both_folders(self):
        names = list(listed())
        self.assertGreater(len(names), 200)
        for folder in FOLDERS:
            self.assertTrue(any(n.startswith(folder + "/") for n in names))

    def test_the_folder_says_its_own_licence(self):
        with open(os.path.join(DATASET, "LICENSE.md"), encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("CC-BY-4.0", text)
        self.assertIn("Margaret Corvid and Claude, with the Gaberil "
                      "community, gaberil.lorepunk.ai", text)


if __name__ == "__main__":
    unittest.main()
