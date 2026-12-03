from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from app.db.database import open_database
from app.db.migrations import apply_migrations
from app.db.seeds import seed_demo_data


class SeedDemoTests(TestCase):
    def test_seed_creates_accepted_answers(self):
        with TemporaryDirectory() as temp_dir:
            database = open_database(str(Path(temp_dir) / "seed.db"))
            try:
                apply_migrations(database)
                result = seed_demo_data(database)

                self.assertGreater(result["questions"], 0)
                with database.session() as session:
                    accepted = session.query_value(
                        "SELECT COUNT(*) FROM answers WHERE is_accepted = 1"
                    )
                    solved = session.query_value(
                        "SELECT COUNT(*) FROM questions WHERE is_solved = 1"
                    )
                self.assertGreater(accepted, 0)
                self.assertEqual(accepted, solved)
            finally:
                database.close()