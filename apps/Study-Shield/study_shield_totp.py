"""Study Shield pairing via PyOTP. No shared secrets are distributed."""
import time
import pyotp

def generate_secret(length=20):
    return pyotp.random_base32(length=max(32,(length*8+4)//5))

def format_secret(secret):
    return ' '.join(secret[i:i+4] for i in range(0,len(secret),4))

def build_otpauth_uri(secret, account, issuer):
    return pyotp.TOTP(secret).provisioning_uri(name=account, issuer_name=issuer)

def seconds_until_next_step(interval=30, now=None):
    return interval - int(time.time() if now is None else now) % interval

def verify_totp(secret, code, window=1, now_ts=None, min_step_exclusive=None):
    if not secret or not isinstance(code,str) or not code.isascii() or not code.isdigit() or len(code)!=6:
        return False,None
    current=int(time.time() if now_ts is None else now_ts)//30
    otp=pyotp.TOTP(secret)
    for step in range(current-window,current+window+1):
        if min_step_exclusive is not None and step<=min_step_exclusive:
            continue
        if otp.verify(code, for_time=step*30):
            return True,step
    return False,None
