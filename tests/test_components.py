"""
=====================================================
UniSync Component Unit Tests
=====================================================
Comprehensive unit tests for UniSync core modules:
- ProcessLock
- resolve_course mapping & canonical normalization
- SyncManifest & Backup Self-Healing
- File hashing (SHA-256)
- Configuration validation
=====================================================
"""

import os
import sys
import json
import tempfile
import unittest
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import uni_sync


class TestCourseResolver(unittest.TestCase):
    """Tests for resolve_course mapping and canonical normalization."""

    def test_exact_matches(self):
        for canonical in uni_sync.COURSES:
            resolved = uni_sync.resolve_course(canonical)
            self.assertEqual(resolved, canonical)

    def test_alias_matches(self):
        test_cases = {
            "IoT": "Internet of Things",
            "Computing Technology Inside Your Smartphone": "The Computing Technology Inside Your Smartphone",
            "Smartphone Computing": "The Computing Technology Inside Your Smartphone",
            "System Design for AI": "System Design for Artificial Intelligence",
            "IDSS": "Intelligent Decision Support Systems",
            "Decision Support Systems": "Intelligent Decision Support Systems",
            "AVPR": "Artificial Vision and Pattern Recognition",
            "Vision and Pattern Recognition": "Artificial Vision and Pattern Recognition",
            "Cognitive Psychology": "Cognitive Psychology",
            # Course codes
            "ES411": "Internet of Things",
            "BC412": "The Computing Technology Inside Your Smartphone",
            "ML411": "System Design for Artificial Intelligence",
            "ML412": "Intelligent Decision Support Systems",
            "RB411": "Artificial Vision and Pattern Recognition",
            "HU411": "Cognitive Psychology",
            # Arabic portal titles
            "BC412 | تكنولوجيا الحوسبة داخل الهاتف المحمول": "The Computing Technology Inside Your Smartphone",
            "ES411 | ﺇﻧﺘﺮﻧﺖ ﺍﻷﺷﻴﺎء": "Internet of Things",
            "HU411 | ﻋﻠﻢ ﺍﻟﻨﻔﺲ ﺍﻹﺩﺭﺍﻛﻲ": "Cognitive Psychology",
            "ML411— تصميم الأنظمة للذكاء الإصطناعي": "System Design for Artificial Intelligence",
            "ML412 | أنظمة دعم القرار ذكية": "Intelligent Decision Support Systems",
            "RB411— الرؤية الإصطناعية والتعرف على الأنماط": "Artificial Vision and Pattern Recognition",
        }
        for alias, expected in test_cases.items():
            resolved = uni_sync.resolve_course(alias)
            self.assertEqual(resolved, expected, f"Failed resolving alias: {alias}")

    def test_unmapped_course(self):
        resolved = uni_sync.resolve_course("Unknown Nonexistent Subject")
        self.assertIsNone(resolved)


class TestProcessLock(unittest.TestCase):
    """Tests for ProcessLock single-instance execution protection."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.lock_file = Path(self.temp_dir.name) / ".test_sync.lock"

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_acquire_and_release(self):
        lock = uni_sync.ProcessLock(str(self.lock_file))
        self.assertTrue(lock.acquire())
        self.assertTrue(self.lock_file.exists())
        
        # Second acquire by same/another instance should detect active lock
        lock2 = uni_sync.ProcessLock(str(self.lock_file))
        # Current PID is running, so acquire should fail
        self.assertFalse(lock2.acquire())
        
        lock.release()
        self.assertFalse(self.lock_file.exists())


class TestFileHashing(unittest.TestCase):
    """Tests for compute_sha256."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.test_file = Path(self.temp_dir.name) / "test.txt"

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_sha256_calculation(self):
        self.test_file.write_text("Hello UniSync World!", encoding="utf-8")
        computed = uni_sync.compute_sha256(self.test_file)
        self.assertTrue(len(computed) == 64)


class TestSyncManifest(unittest.TestCase):
    """Tests for SyncManifest persistence, duplicate detection, and backup recovery."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.manifest_path = Path(self.temp_dir.name) / "synced.json"
        self.manifest_bak = Path(self.temp_dir.name) / "synced.json.bak"

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_record_and_query(self):
        manifest = uni_sync.SyncManifest(str(self.manifest_path), str(self.manifest_bak))
        manifest.record_sync(
            course="Internet of Things",
            category="Lectures",
            filename="lecture1.pdf",
            local_path="D:/UNI/Fourth Level/First Semester/Internet of Things/Lectures/lecture1.pdf",
            file_hash="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            size_bytes=1024,
            drive_file_id="drive_id_999",
            drive_folder_id="folder_id_888",
            is_local=False
        )
        
        is_synced, reason = manifest.is_synced("Internet of Things", "Lectures", "lecture1.pdf", "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")
        self.assertTrue(is_synced)
        self.assertEqual(reason, "UNCHANGED")
        
        is_synced_other, reason_other = manifest.is_synced("Internet of Things", "Lectures", "other.pdf")
        self.assertFalse(is_synced_other)
        self.assertEqual(reason_other, "NEW")

    def test_auto_heal_from_backup(self):
        # Create a valid backup
        valid_data = {
            "version": "2.0",
            "updated_at": "2026-09-30T00:00:00",
            "academic_year": "2026-2027",
            "level": "Fourth Level",
            "semester": "First Semester",
            "total_records": 1,
            "records": {
                "2026-2027::Fourth Level::First Semester::Internet of Things::Lectures::backup.pdf": {
                    "academic_year": "2026-2027",
                    "level": "Fourth Level",
                    "semester": "First Semester",
                    "course": "Internet of Things",
                    "category": "Lectures",
                    "filename": "backup.pdf",
                    "sha256": "abc123hash",
                    "size_bytes": 500,
                    "local_path": "",
                    "drive_file_id": "drive_bak_123",
                    "drive_folder_id": "folder_bak_456",
                    "is_local": False,
                    "synced_at": "2026-09-30T00:00:00"
                }
            },
            "legacy_keys": []
        }
        with open(self.manifest_bak, "w", encoding="utf-8") as f:
            json.dump(valid_data, f)

        # Write corrupted primary manifest
        with open(self.manifest_path, "w", encoding="utf-8") as f:
            f.write("CORRUPTED_JSON{{{")

        # Loading manifest should heal from backup
        manifest = uni_sync.SyncManifest(str(self.manifest_path), str(self.manifest_bak))
        is_synced, _ = manifest.is_synced("Internet of Things", "Lectures", "backup.pdf")
        self.assertTrue(is_synced)


class TestConfiguration(unittest.TestCase):
    """Tests for system configuration integrity."""

    def test_config_values(self):
        cfg = uni_sync.load_config()
        self.assertIn("academic_year", cfg)
        self.assertIn("local_root", cfg)
        self.assertIn("level", cfg)
        self.assertIn("drive_level", cfg)
        self.assertIn("semester", cfg)
        self.assertIn("courses", cfg)
        self.assertIn("categories", cfg)
        
        self.assertEqual(len(cfg["courses"]), 6)
        self.assertEqual(len(cfg["categories"]), 3)
        self.assertEqual(cfg["drive_level"], "Level 4")
        self.assertEqual(cfg["level"], "Fourth Level")
        self.assertEqual(cfg["semester"], "First Semester")


if __name__ == "__main__":
    unittest.main()
