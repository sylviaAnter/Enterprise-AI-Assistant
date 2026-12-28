"""Local demo authentication and bounded, per-user in-memory conversations.
Replace demo login with OIDC/SSO and a shared encrypted store for deployment."""
import hmac
import secrets
import threading
import time
from dataclasses import dataclass,field
from ..config import Settings

@dataclass
class Session:
    role: str
    expires: float
    previous: object=None
    results: dict=field(default_factory=dict)
    lock: object=field(default_factory=threading.Lock)

class Sessions:
    def __init__(self,s: Settings):
        self.s=s; self.sessions={}; self.lock=threading.Lock()
    def login(self,username,password):
        if username not in {"public","staff"}: return None
        expected=self.s.public_password if username=="public" else self.s.staff_password
        if not hmac.compare_digest(password.encode(),expected.encode()): return None
        with self.lock:
            self.prune()
            if len(self.sessions)>=100: return None
            token=secrets.token_urlsafe(32)
            self.sessions[token]=Session(username,time.monotonic()+3600)
            return token
    def prune(self):
        for key,s in list(self.sessions.items()):
            if s.expires<time.monotonic(): self.sessions.pop(key,None)
    def get(self,token):
        with self.lock:
            self.prune()
            return self.sessions.get(token)
    def logout(self,token):
        with self.lock: self.sessions.pop(token,None)
