"""Bench-specific trust checks."""

import subprocess
import tempfile
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import patch

from .bench_tls import bundle_bench_tls
from .release import BenchHTTPS, release_opener


class BenchTests(unittest.TestCase):
    def test_private_leaf_scope(self):
        with tempfile.TemporaryDirectory() as directory:
            package = Path(directory)
            key, cert = package / "key", package / "cert"
            subprocess.run(["openssl", "req", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256",
                            "-x509", "-nodes", "-subj", "/CN=bench", "-addext", "subjectAltName=IP:192.168.1.5",
                            "-keyout", key, "-out", cert], check=True, capture_output=True)
            with self.assertRaises(ValueError):
                bundle_bench_tls(package, "https://1.1.1.1:8443/ground-control", cert)
            with self.assertRaises(subprocess.CalledProcessError):
                bundle_bench_tls(package, "https://192.168.1.6:8443/ground-control", cert)
            bundle_bench_tls(package, "https://192.168.1.5:8443/ground-control", cert)
            with patch("importlib.resources.files", return_value=package):
                handler = next(h for h in release_opener().handlers if isinstance(h, BenchHTTPS))
            with patch.object(handler.bench, "https_open") as private, patch.object(urllib.request.HTTPSHandler, "https_open") as public:
                handler.https_open(urllib.request.Request("https://192.168.1.5:8443/ground-control"))
                private.assert_called_once()
                public.assert_not_called()
                handler.https_open(urllib.request.Request("https://192.168.1.5:9443/ground-control"))
                handler.https_open(urllib.request.Request("https://example.com/"))
                self.assertEqual(public.call_count, 2)
                private.assert_called_once()
