import unittest
from datetime import date

from app.tasks import TaskStore


class TaskStoreTests(unittest.TestCase):
    def setUp(self):
        self.store = TaskStore()

    def test_add_and_get(self):
        t = self.store.add("Write onboarding email", "ayla")
        self.assertEqual(self.store.get(t.id).title, "Write onboarding email")

    def test_empty_title_rejected(self):
        with self.assertRaises(ValueError):
            self.store.add("   ", "ayla")

    def test_complete_and_filter(self):
        a = self.store.add("A", "ayla", date(2026, 1, 10))
        self.store.add("B", "deniz")
        self.store.complete(a.id)
        self.assertEqual(len(self.store.list(include_done=False)), 1)


if __name__ == "__main__":
    unittest.main()
