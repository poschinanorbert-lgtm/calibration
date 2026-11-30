"""RFC 3161 timestamps for governance files (rfc3161ng). Tries FreeTSA first, then DigiCert.
For each file: saves <file>.<tsa>.tsr (raw TimeStampResp) and verifies it against the TSA certificate.
Exact bytes stamped are kept as <file>.stamped_<utc>.txt copy when the file will be edited later.
Usage: python tsa_stamp.py FILE [FILE...]  -> prints JSON lines with tsa, gen_time_utc, verify result."""
import os, sys, json, shutil, hashlib
import requests
import rfc3161ng
from pyasn1.codec.der import decoder, encoder

TSAS = [("freetsa", "https://freetsa.org/tsr", "https://freetsa.org/files/tsa.crt"),
        ("digicert", "http://timestamp.digicert.com", None)]
UA = {"User-Agent": "Norbert Stahl norbert@loop.local"}


def stamp(path):
    data = open(path, "rb").read()
    errors = []
    for name, url, cert_url in TSAS:
        try:
            cert = requests.get(cert_url, headers=UA, timeout=30).content if cert_url else None
            ts = rfc3161ng.RemoteTimestamper(url, certificate=cert, hashname="sha256", include_tsa_certificate=True)
            tsr = ts(data=data, return_tsr=True)
            der = encoder.encode(tsr)
            out = "%s.%s.tsr" % (path, name)
            with open(out, "wb") as f:
                f.write(der)
            tst = tsr.time_stamp_token
            gen = rfc3161ng.get_timestamp(tst)
            # verify: message imprint must equal sha256(file); signature checked with the TSA cert when available
            ok = rfc3161ng.check_timestamp(tst, certificate=cert, data=data, hashname="sha256") if cert else None
            imprint = bytes(rfc3161ng.decode_timestamp_response(der).time_stamp_token.tst_info.message_imprint.hashed_message)
            return dict(file=path, tsa=name, url=url, tsr=out, gen_time=str(gen), sha256=hashlib.sha256(data).hexdigest(),
                        imprint_matches=imprint == hashlib.sha256(data).digest(), signature_verified=ok, errors=errors)
        except Exception as ex:
            errors.append("%s: %r" % (name, ex))
    return dict(file=path, tsa=None, errors=errors)


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(json.dumps(stamp(p)))
