"""Exercise both public deployment profiles on loopback chains with disposable keys."""
import contextlib
import os
import subprocess
import unittest
from unittest.mock import patch

from examples.local_demo import ROOT, DemoSession
from steward import Chain, Stop


class DeploymentTests(unittest.TestCase):
    def test_simulate_publish_configure_and_verify_identity(self):
        for chain_id, other in (("onyx-1", "gnoland-1"), ("gnoland-1", "onyx-1")):
            with self.subTest(chain=chain_id), contextlib.ExitStack() as stack:
                session = DemoSession(stack, chain_id=chain_id)
                deployer, worker = session.keys["maintainer"], session.keys["worker"]
                stack.enter_context(patch.dict(os.environ, DEPLOYER_ADDRESS=deployer,
                                               WORKER_ADDRESS=worker, GITHUB_REPOSITORY="owner/project",
                                               REPOSITORY_ID="123", GNO_REALM=f"gno.land/r/{deployer}/issuesteward"))
                chain = Chain()
                def deploy(network, action):
                    return subprocess.run([ROOT/"scripts/deploy.sh", network, action],
                                          check=False, capture_output=True, text=True, timeout=70)
                self.assertIn("Expected " + other, deploy(other, "publish").stderr)
                with patch.dict(os.environ, GNO_KEY="missing"):
                    self.assertIn("does not match", deploy(chain_id, "publish").stderr)
                # The fixture answers /status with HTTP 404. Abort before gnokey starts.
                with patch.dict(os.environ, GNO_RPC=f"http://127.0.0.1:{session.server.server_port}",
                                GNOKEY="/missing-test-executable"):
                    failed = deploy(chain_id, "publish")
                    self.assertNotEqual(failed.returncode, 0)
                    self.assertIn("Could not verify the RPC network", failed.stderr)
                    self.assertNotIn("Traceback", failed.stderr)
                    self.assertNotIn("missing-test-executable", failed.stderr)
                result = deploy(chain_id, "simulate")
                self.assertEqual(result.returncode, 0, result.stderr)
                with self.assertRaises(Stop):
                    chain.read_string("RepositoryID()")
                for action in ("publish", "configure"):
                    result = deploy(chain_id, action)
                    self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(chain.read_string("RepositoryID()"), "123")
