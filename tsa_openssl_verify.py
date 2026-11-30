"""RFC 3161 verification with OpenSSL (Git for Windows). Root = DigiCert Trusted Root G4 downloaded from DigiCert's
official CA page (cacerts.digicert.com), cached in tsa\\ with its SHA-256 fingerprint; intermediates = certs embedded in
the token. Usage: python tsa_openssl_verify.py FILE TSR [FILE TSR ...]  (exit 1 unless every pair prints Verification: OK)"""
import os, sys, shutil, subprocess, hashlib
import requests

BASE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(BASE, "tsa")
ROOT_URL = "https://cacerts.digicert.com/DigiCertTrustedRootG4.crt"
CANDIDATES = [r"C:\Program Files\Git\mingw64\bin\openssl.exe", r"C:\Program Files\Git\usr\bin\openssl.exe"]


def openssl():
    for c in CANDIDATES:
        if os.path.exists(c):
            return c
    return shutil.which("openssl")


def run(*a):
    r = subprocess.run(list(a), capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()


def root_pem(o):
    os.makedirs(D, exist_ok=True)
    der, pem = os.path.join(D, "DigiCertTrustedRootG4.crt"), os.path.join(D, "DigiCertTrustedRootG4.pem")
    if not os.path.exists(der):
        r = requests.get(ROOT_URL, timeout=30)
        r.raise_for_status()
        with open(der, "wb") as f:
            f.write(r.content)
    run(o, "x509", "-inform", "DER", "-in", der, "-out", pem)
    _, fp = run(o, "x509", "-in", pem, "-noout", "-fingerprint", "-sha256", "-subject")
    with open(der, "rb") as f:
        h = hashlib.sha256(f.read()).hexdigest()
    return pem, fp, h


def verify(o, data, tsr, root):
    tok = os.path.join(D, os.path.basename(tsr) + ".token.der")
    certs = os.path.join(D, os.path.basename(tsr) + ".embedded.pem")
    run(o, "ts", "-reply", "-in", tsr, "-token_out", "-out", tok)
    run(o, "pkcs7", "-inform", "DER", "-in", tok, "-print_certs", "-out", certs)
    rc, out = run(o, "ts", "-verify", "-in", tsr, "-data", data, "-CAfile", root, "-untrusted", certs)
    return rc, out


def main(args):
    o = openssl()
    if not o:
        print("openssl not found"); return 2
    pem, fp, der_sha = root_pem(o)
    print("openssl:", o)
    print("root:", ROOT_URL, "|", fp.replace("\n", " | "), "| file sha256", der_sha)
    ok = True
    for data, tsr in zip(args[0::2], args[1::2]):
        rc, out = verify(o, data, tsr, pem)
        last = [l for l in out.splitlines() if l.startswith("Verification")]
        print(data, tsr, "rc=%d" % rc, last[-1] if last else out[-300:])
        ok &= rc == 0 and bool(last) and last[-1].strip() == "Verification: OK"
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
