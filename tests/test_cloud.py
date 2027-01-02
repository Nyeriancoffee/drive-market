"""Cloud boundary tests. No network or provider credentials required."""
import os
import unittest
from unittest.mock import patch, Mock

import cloud_store


class CloudTests(unittest.TestCase):
    def test_explicit_configuration(self):
        with patch.dict(os.environ, {"MARKETPLACE_BACKEND": "supabase"}, clear=True):
            self.assertTrue(cloud_store.enabled())
            with self.assertRaises(RuntimeError):
                cloud_store.validate()
            os.environ["MARKETPLACE_BACKEND"] = "unknown"
            with self.assertRaises(ValueError):
                cloud_store.enabled()

    def test_private_photo_requests(self):
        with patch.dict(os.environ, {"SUPABASE_URL": "https://demo.supabase.co",
                                     "DATABASE_URL": "unused", "SUPABASE_SECRET_KEY": "mock"}), \
                patch("cloud_store.urllib.request.urlopen") as send:
            cloud_store.validate()
            name = "a"*32 + ".jpg"
            for method in ("POST", "GET", "DELETE"):
                cloud_store.photo_request(method, name)
                request = send.call_args.args[0]
                self.assertEqual(request.get_method(), method)
                self.assertEqual(request.get_header("Apikey"), "mock")
                self.assertEqual(request.full_url, "https://demo.supabase.co/storage/v1/object/drive-market-photos/" + name)
            with self.assertRaises(ValueError):
                cloud_store.photo_request("GET", "../private")
            self.assertEqual(send.call_count, 3)

    def test_postgres_parameter_binding(self):
        connection = Mock()
        db = cloud_store.Postgres(connection)
        db.execute("SELECT name FROM customers WHERE email=?", ("a?@example.test",))
        connection.execute.assert_called_once_with("SELECT name FROM customers WHERE email=%s", ("a?@example.test",))
