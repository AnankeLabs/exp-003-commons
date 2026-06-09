from pathlib import Path
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from analysis.exp003_commons.validate import validate_all


class ValidationTest(unittest.TestCase):
    def test_all_paper_claims_validate(self) -> None:
        claims = validate_all(ROOT)
        failed = [claim.id for claim in claims if not claim.passed]
        self.assertEqual(failed, [])


if __name__ == "__main__":
    unittest.main()
