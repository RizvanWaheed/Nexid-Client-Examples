"""A NAS authenticating users against Nexid RADIUS (UDP 1812, PAP, Message-Authenticator, Access-Challenge for MFA).
Standard library only: the RFC 2865 / 3579 packet format is small enough to show in full.

    python radius_client.py [login] [password]
    python radius_client.py --status
"""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import socket
import struct
import sys

from nexid_examples import settings

ACCESS_REQUEST, ACCESS_ACCEPT, ACCESS_REJECT, ACCESS_CHALLENGE, STATUS_SERVER = 1, 2, 3, 11, 12
USER_NAME, USER_PASSWORD, FILTER_ID, REPLY_MESSAGE, STATE, CLASS, NAS_IDENTIFIER, MESSAGE_AUTHENTICATOR = 1, 2, 11, 18, 24, 25, 32, 80
NAMES = {ACCESS_ACCEPT: "Access-Accept", ACCESS_REJECT: "Access-Reject", ACCESS_CHALLENGE: "Access-Challenge"}

HOST = settings.optional("NEXID_RADIUS_HOST", "127.0.0.1")
PORT = int(settings.optional("NEXID_RADIUS_PORT", "1812"))
SECRET = settings.required("NEXID_RADIUS_SECRET").encode()


class Request:
    def __init__(self, code: int):
        self.code, self.identifier, self.authenticator = code, secrets.randbelow(256), os.urandom(16)
        self.attributes: list[tuple[int, bytes]] = []

    def add(self, type_: int, value: str | bytes) -> "Request":
        data = value.encode() if isinstance(value, str) else value
        if len(data) > 253:
            raise ValueError("A RADIUS attribute holds at most 253 bytes.")
        self.attributes.append((type_, data))
        return self

    def add_password(self, password: str) -> "Request":
        """User-Password hidden with the shared secret and the request authenticator (RFC 2865 §5.2)."""
        plain = password.encode()
        if len(plain) > 128:
            raise ValueError("A PAP password is at most 128 bytes.")
        padded = plain.ljust(max(16, (len(plain) + 15) // 16 * 16), b"\0")
        hidden, previous = b"", self.authenticator
        for i in range(0, len(padded), 16):
            b = hashlib.md5(SECRET + previous).digest()
            previous = bytes(x ^ y for x, y in zip(padded[i:i + 16], b))
            hidden += previous
        return self.add(USER_PASSWORD, hidden)

    def encode(self) -> bytes:
        """Message-Authenticator first (BlastRADIUS, CVE-2024-3596), HMAC-MD5 over the whole packet."""
        attrs = [(MESSAGE_AUTHENTICATOR, b"\0" * 16)] + [a for a in self.attributes if a[0] != MESSAGE_AUTHENTICATOR]
        body = b"".join(bytes([t, len(v) + 2]) + v for t, v in attrs)
        packet = bytearray(struct.pack(">BBH", self.code, self.identifier, 20 + len(body)) + self.authenticator + body)
        packet[22:38] = hmac.new(SECRET, bytes(packet), "md5").digest()
        return bytes(packet)


def decode_response(data: bytes, request: Request) -> tuple[int, list[tuple[int, bytes]]]:
    """Verifies the Response Authenticator and the Message-Authenticator against the request."""
    if len(data) < 20:
        raise ValueError("RADIUS packet too short.")
    code, identifier, length = struct.unpack(">BBH", data[:4])
    if length < 20 or length > len(data):
        raise ValueError("Invalid RADIUS length.")
    if identifier != request.identifier:
        raise LookupError("identifier mismatch")
    check = data[:4] + request.authenticator + data[20:length]
    if not hmac.compare_digest(hashlib.md5(check + SECRET).digest(), data[4:20]):
        raise PermissionError("Response Authenticator mismatch: wrong shared secret?")
    attributes, offset, mac_offset = [], 20, -1
    while offset + 2 <= length:
        type_, size = data[offset], data[offset + 1]
        if size < 2 or offset + size > length:
            raise ValueError("Malformed attribute.")
        if type_ == MESSAGE_AUTHENTICATOR:
            mac_offset = offset + 2
        attributes.append((type_, data[offset + 2:offset + size]))
        offset += size
    if mac_offset < 0:
        raise PermissionError("Response without Message-Authenticator.")
    signed = bytearray(check)
    signed[mac_offset:mac_offset + 16] = b"\0" * 16
    if not hmac.compare_digest(hmac.new(SECRET, bytes(signed), "md5").digest(), data[mac_offset:mac_offset + 16]):
        raise PermissionError("Message-Authenticator mismatch.")
    return code, attributes


def send(request: Request) -> tuple[int, list[tuple[int, bytes]]]:
    """Sends and waits for the matching response, retransmitting the same packet up to 3 times (3 s each)."""
    data = request.encode()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(3)
        for attempt in range(1, 4):
            sock.sendto(data, (HOST, PORT))
            try:
                while True:
                    try:
                        return decode_response(sock.recv(4096), request)
                    except LookupError:
                        continue  # a late answer to an earlier packet
            except socket.timeout:
                print(f"  no answer from {HOST}:{PORT} (attempt {attempt}/3)")
    raise SystemExit(f"No answer from {HOST}:{PORT}. Is this address registered as a RADIUS client (NAS) with the same secret?")


def values(attributes: list[tuple[int, bytes]], type_: int) -> list[bytes]:
    return [v for t, v in attributes if t == type_]


if "--status" in sys.argv:
    code, _ = send(Request(STATUS_SERVER).add(NAS_IDENTIFIER, "nexid-examples"))
    print(f"Status-Server → {NAMES.get(code, code)}")
    sys.exit(0 if code == ACCESS_ACCEPT else 1)

login = sys.argv[1] if len(sys.argv) > 1 else "alice@acme.test"
password = sys.argv[2] if len(sys.argv) > 2 else settings.required("EXAMPLE_USER_PASSWORD")
print(f"Access-Request for {login} to {HOST}:{PORT}")
code, attributes = send(Request(ACCESS_REQUEST).add(USER_NAME, login).add(NAS_IDENTIFIER, "nexid-examples").add_password(password))
while code == ACCESS_CHALLENGE:
    print("Access-Challenge:", " ".join(v.decode() for v in values(attributes, REPLY_MESSAGE)))
    otp = settings.optional("RADIUS_OTP") or input("Code: ").strip()
    following = Request(ACCESS_REQUEST).add(USER_NAME, login).add(NAS_IDENTIFIER, "nexid-examples").add_password(otp)
    for state in values(attributes, STATE)[:1]:
        following.add(STATE, state)
    code, attributes = send(following)

print(NAMES.get(code, f"code {code}"))
for label, type_ in (("Reply-Message", REPLY_MESSAGE), ("Filter-Id", FILTER_ID), ("Class", CLASS)):
    for value in values(attributes, type_):
        print(f"  {label}: {value.decode(errors='replace')}")
sys.exit(0 if code == ACCESS_ACCEPT else 1)
