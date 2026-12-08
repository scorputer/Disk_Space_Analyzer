"""Unit test suite for the TreePulse Disk Space & Directory Analyzer."""

import os
import tempfile
import unittest

from src.scanner import (
    compute_root_disk_slices,
    delete_node_with_confirmation,
    format_size,
    scan_directory_tree,
)


class TestDiskSpaceAnalyzer(unittest.TestCase):
    """Verify hierarchical size aggregation, percentage mapping, and safe deletion."""

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root_path = self.temp_dir.name

        # Create subfolder A (600 bytes total) and subfolder B (400 bytes total)
        self.dir_a = os.path.join(self.root_path, "folder_a")
        self.dir_b = os.path.join(self.root_path, "folder_b")
        os.makedirs(self.dir_a, exist_ok=True)
        os.makedirs(self.dir_b, exist_ok=True)

        self.file_a1 = os.path.join(self.dir_a, "alpha.bin")
        self.file_a2 = os.path.join(self.dir_a, "beta.bin")
        self.file_b1 = os.path.join(self.dir_b, "gamma.bin")

        with open(self.file_a1, "wb") as f:
            f.write(b"x" * 450)
        with open(self.file_a2, "wb") as f:
            f.write(b"x" * 150)
        with open(self.file_b1, "wb") as f:
            f.write(b"x" * 400)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_tree_sizes_and_parent_percentages(self) -> None:
        """Verify each folder and file maps exact % contribution to its parent."""
        simulated_disk_total = 10_000
        root = scan_directory_tree(self.root_path, total_disk_bytes=simulated_disk_total)

        self.assertEqual(root.size_bytes, 1000)
        self.assertAlmostEqual(root.pct_of_disk, 10.0, places=2)
        self.assertAlmostEqual(root.pct_of_parent, 10.0, places=2)

        folder_a = next(ch for ch in root.children if ch.name == "folder_a")
        folder_b = next(ch for ch in root.children if ch.name == "folder_b")

        self.assertEqual(folder_a.size_bytes, 600)
        self.assertAlmostEqual(folder_a.pct_of_parent, 60.0, places=2)
        self.assertEqual(folder_b.size_bytes, 400)
        self.assertAlmostEqual(folder_b.pct_of_parent, 40.0, places=2)

        alpha = next(ch for ch in folder_a.children if ch.name == "alpha.bin")
        beta = next(ch for ch in folder_a.children if ch.name == "beta.bin")
        self.assertAlmostEqual(alpha.pct_of_parent, 75.0, places=2)
        self.assertAlmostEqual(beta.pct_of_parent, 25.0, places=2)

    def test_root_disk_pie_slices(self) -> None:
        """Verify root folder pie chart slices include children, other used, and free space."""
        root = scan_directory_tree(self.root_path, total_disk_bytes=5000)
        slices = compute_root_disk_slices(root, total_disk_bytes=5000, used_disk_bytes=2500)
        labels = {label: (size, pct) for label, size, pct in slices}

        self.assertIn("folder_a", labels)
        self.assertIn("folder_b", labels)
        self.assertIn("Other Disk Used (Outside Root)", labels)
        self.assertIn("Free Disk Space", labels)
        self.assertEqual(labels["Other Disk Used (Outside Root)"][0], 1500)
        self.assertEqual(labels["Free Disk Space"][0], 2500)

    def test_delete_with_make_sure_confirmation(self) -> None:
        """Verify deletion respects confirmation callback and recalculates parent percentages."""
        root = scan_directory_tree(self.root_path, total_disk_bytes=10_000)
        folder_b = next(ch for ch in root.children if ch.name == "folder_b")

        # 1. User cancels the 'make sure' prompt -> item is NOT deleted
        deleted_cancel = delete_node_with_confirmation(
            folder_b, root, total_disk_bytes=10_000, confirm_callback=lambda _node: False
        )
        self.assertFalse(deleted_cancel)
        self.assertTrue(os.path.exists(self.dir_b))
        self.assertEqual(root.size_bytes, 1000)

        # 2. User confirms the 'make sure' prompt -> item is deleted & parent recalculated
        deleted_ok = delete_node_with_confirmation(
            folder_b, root, total_disk_bytes=10_000, confirm_callback=lambda _node: True
        )
        self.assertTrue(deleted_ok)
        self.assertFalse(os.path.exists(self.dir_b))
        self.assertEqual(root.size_bytes, 600)

        folder_a = next(ch for ch in root.children if ch.name == "folder_a")
        self.assertAlmostEqual(folder_a.pct_of_parent, 100.0, places=2)

    def test_format_size_helper(self) -> None:
        self.assertEqual(format_size(0), "0 B")
        self.assertEqual(format_size(512), "512 B")
        self.assertEqual(format_size(2048), "2.0 KB")


if __name__ == "__main__":
    unittest.main()
