import unittest
import test_accounts

suite = unittest.defaultTestLoader.loadTestsFromModule(test_accounts)
runner = unittest.TextTestRunner(verbosity=2)
result = runner.run(suite)
raise SystemExit(not result.wasSuccessful())
