"""Governance tests: RFC 3161 tokens verify with OpenSSL against the DigiCert Trusted Root G4 (skipped if openssl absent)."""
import os, unittest
import tsa_openssl_verify as V

BASE = V.BASE
PAIRS = [("FROZEN_SPEC.sha256", "FROZEN_SPEC.sha256.digicert.tsr"),                       # current frozen spec (v1.8)
         ("FROZEN_SPEC_v1.4.sha256", "FROZEN_SPEC_v1.4.sha256.digicert.tsr"),             # archived v1.4 stamp (byte copies)
         ("FROZEN_SPEC_v1.6.sha256", "FROZEN_SPEC_v1.6.sha256.digicert.tsr"),             # archived v1.6 stamp (byte copies)
         ("FROZEN_SPEC_v1.7.sha256", "FROZEN_SPEC_v1.7.sha256.digicert.tsr"),             # archived v1.7 stamp (byte copies)
         ("governance_hashes.stamped.txt", "governance_hashes.stamped.txt.digicert.tsr")]
if os.path.exists(os.path.join(BASE, "governance_hashes.stamped_v16.txt.digicert.tsr")):
    PAIRS.append(("governance_hashes.stamped_v16.txt", "governance_hashes.stamped_v16.txt.digicert.tsr"))
for _v in ("v17", "v18"):
    if os.path.exists(os.path.join(BASE, "governance_hashes.stamped_%s.txt.digicert.tsr" % _v)):
        PAIRS.append(("governance_hashes.stamped_%s.txt" % _v, "governance_hashes.stamped_%s.txt.digicert.tsr" % _v))
if os.path.exists(os.path.join(BASE, "FROZEN_SPEC_v2.sha256.digicert.tsr")):   # t123u: frozen spec v2 (PLAN_v2)
    PAIRS.append(("FROZEN_SPEC_v2.sha256", "FROZEN_SPEC_v2.sha256.digicert.tsr"))
if os.path.exists(os.path.join(BASE, "FROZEN_SPEC_v2.1.sha256.digicert.tsr")):   # t127u: frozen spec v2.1 amendment
    PAIRS.append(("FROZEN_SPEC_v2.1.sha256", "FROZEN_SPEC_v2.1.sha256.digicert.tsr"))
if os.path.exists(os.path.join(BASE, "FROZEN_SPEC_v2.2.sha256.digicert.tsr")):   # t128u: frozen spec v2.2 amendment
    PAIRS.append(("FROZEN_SPEC_v2.2.sha256", "FROZEN_SPEC_v2.2.sha256.digicert.tsr"))
if os.path.exists(os.path.join(BASE, "SPEC_v2.3.sha256.digicert.tsr")):   # t138u: frozen SPEC_v2.3 (sign-off #2)
    PAIRS.append(("SPEC_v2.3.sha256", "SPEC_v2.3.sha256.digicert.tsr"))


class TestTSA(unittest.TestCase):
    def test_tsr_verification_ok(self):
        o = V.openssl()
        if not o:
            self.skipTest("openssl not found")
        pem, fp, _ = V.root_pem(o)
        for data, tsr in PAIRS:
            with self.subTest(tsr=tsr):
                rc, out = V.verify(o, os.path.join(BASE, data), os.path.join(BASE, tsr), pem)
                self.assertEqual(rc, 0, out)
                self.assertIn("Verification: OK", out)

    def test_tampered_data_fails(self):
        o = V.openssl()
        if not o:
            self.skipTest("openssl not found")
        pem, _, _ = V.root_pem(o)
        p = os.path.join(V.D, "tampered.tmp")
        with open(os.path.join(BASE, "FROZEN_SPEC.sha256"), "rb") as f:
            b = f.read()
        with open(p, "wb") as f:
            f.write(b + b" ")
        rc, out = V.verify(o, p, os.path.join(BASE, "FROZEN_SPEC.sha256.digicert.tsr"), pem)
        os.remove(p)
        self.assertNotEqual(rc, 0)
        self.assertNotIn("Verification: OK", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
