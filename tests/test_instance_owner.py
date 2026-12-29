"""Ownership RPC contracts without launching an Office process or desktop."""

import os
import threading
import unittest
from unittest.mock import patch
from xmlrpc.client import Fault, ServerProxy
from xmlrpc.server import SimpleXMLRPCRequestHandler

from gotedo_unoserver.server import XMLRPCServer


class InstanceOwnerTests(unittest.TestCase):
    """Use real loopback RPC with disposable servers and no fixed port range."""

    def server(self, owner):
        """Start one isolated server while its launch environment is frozen."""
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("GOTEDO_IMPRESS_UNO_OWNER", None)
            if owner is not None:
                os.environ["GOTEDO_IMPRESS_UNO_OWNER"] = owner
            server = XMLRPCServer(("127.0.0.1", 0))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        def stop():
            server.shutdown()
            thread.join(timeout=5)
            server.server_close()
            self.assertFalse(thread.is_alive())

        self.addCleanup(stop)
        return server

    def read_owner(self, server):
        """Call the versioned RPC rather than inspecting a Python attribute."""
        with ServerProxy("http://127.0.0.1:%d" % server.server_address[1]) as proxy:
            return proxy.impress_instance_owner()

    def test_standalone_launch_returns_empty_string(self):
        """An unset marker cannot accidentally attest another launch."""
        self.assertEqual(self.read_owner(self.server(None)), "")

    def test_identity_is_frozen_for_the_server_instance(self):
        """Later environment changes never transfer an existing server's owner."""
        server = self.server("first-owned-fixture")
        with patch.dict(os.environ, {"GOTEDO_IMPRESS_UNO_OWNER": "later-fixture"}):
            self.assertEqual(self.read_owner(server), "first-owned-fixture")

    def test_concurrent_servers_have_distinct_owners(self):
        """Two worktrees can independently attest their separate helpers."""
        first = self.server("first-fixture")
        second = self.server("second-fixture")
        self.assertEqual(self.read_owner(first), "first-fixture")
        self.assertEqual(self.read_owner(second), "second-fixture")

    def test_rpc_is_read_only_and_does_not_log_the_marker(self):
        """Arguments cannot replace identity, and request logs omit the value."""
        with patch("gotedo_unoserver.server.logger") as application_logs, patch.object(
            SimpleXMLRPCRequestHandler, "log_message"
        ) as logged:
            server = self.server("private-fixture-owner")
            with ServerProxy("http://127.0.0.1:%d" % server.server_address[1]) as proxy:
                with self.assertRaises(Fault):
                    proxy.impress_instance_owner("replacement")
                self.assertEqual(
                    proxy.impress_instance_owner(), "private-fixture-owner"
                )
            self.assertNotIn("private-fixture-owner", str(logged.call_args_list))
            self.assertNotIn("private-fixture-owner", str(application_logs.mock_calls))


if __name__ == "__main__":
    unittest.main()
