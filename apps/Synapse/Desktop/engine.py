import ssl, socket, threading, secrets, hashlib, datetime, hmac, json
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from pathlib import Path
import os, base64, queue, tempfile, time

def rdp_pin():
    import re,subprocess
    try:
        result=subprocess.run(['/usr/bin/grdctl','status'],env=dict(os.environ,LC_ALL='C'),text=True,capture_output=True,timeout=3,check=True)
        stanza=re.split(r'(?m)^RDP:\s*$',result.stdout,maxsplit=1)[1]
        stanza=re.split(r'(?m)^\S',stanza,maxsplit=1)[0]
        if not re.search(r'(?mi)^\s*Status:\s*enabled\s*$',stanza):return ''
        if not re.search(r'(?m)^\s*Port:\s*3389\s*$',stanza):return ''
        m=re.search(r'(?mi)^\s*TLS fingerprint:\s*((?:[0-9a-f]{2}:){31}[0-9a-f]{2})\s*$',stanza)
        return m[1].lower().replace(':','') if m else ''
    except (IndexError,ValueError,OSError,subprocess.SubprocessError):return ''

class Engine:
    retry_lock=threading.RLock()

    @classmethod
    def retry_entries(cls):
        with cls.retry_lock:
            p=Path.home()/'.config/synapse/retry.json'
            try:
                return json.loads(p.read_text())
            except (OSError,ValueError):
                return []

    @classmethod
    def save_retry(cls,path,failed):
        with cls.retry_lock:
            path=str(Path(path).absolute())
            entries=cls.retry_entries()
            entries=[x for x in entries if x!=path]
            if failed:
                entries.append(path)
            p=Path.home()/'.config/synapse/retry.json'
            p.parent.mkdir(parents=True,exist_ok=True)
            fd,tmp=tempfile.mkstemp(dir=p.parent,prefix='.retry-')
            try:
                with os.fdopen(fd,'w') as out:
                    json.dump(entries,out)
                os.replace(tmp,p)
            finally:
                if os.path.exists(tmp):
                    os.unlink(tmp)

    def __init__(self, notify, approve=None, clipboard=None, notification=None, media=None):
        self.media=media
        self.phone_media_state={}
        self.phone_media_pending=None
        self.phone_media_lock=threading.Lock()
        self.phone_media_updated=0
        self.notification_received=notification or (lambda label: None)
        self.clipboard_received=clipboard or (lambda value: None)
        self.clipboard_lock=threading.Lock()
        self.clipboard_pending=None
        self.approve=approve or (lambda name,size: False); self.cancel_event=threading.Event(); self.receiving=False; self.receive_cancelled=False; self.outgoing=queue.Queue(); self.transfer_notify=notify; self.notify=notify; self.stop_event=threading.Event(); self.token=secrets.token_hex(16); self.listener=None; self.client=None
        self.state=Path.home()/'.config'/'synapse'
        self.state.mkdir(mode=0o700,parents=True,exist_ok=True)
        self.state.chmod(0o700)
        keyfile=self.state/'identity.pem'; certfile=self.state/'certificate.pem'; tokenfile=self.state/'token'
        if not keyfile.exists() or not certfile.exists():
            key=ec.generate_private_key(ec.SECP256R1()); name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'Synapse')]); now=datetime.datetime.now(datetime.timezone.utc)
            cert=x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(minutes=5)).not_valid_after(now+datetime.timedelta(days=3650)).sign(key,hashes.SHA256())
            self.write_private(keyfile,key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
            self.write_private(certfile,cert.public_bytes(serialization.Encoding.PEM))
        cert=x509.load_pem_x509_certificate(certfile.read_bytes())
        if not tokenfile.exists(): self.write_private(tokenfile,secrets.token_hex(16).encode())
        self.token=tokenfile.read_text().strip()
        if len(self.token)!=32 or any(c not in "0123456789abcdef" for c in self.token):
            raise ValueError("Invalid Synapse token. Restore your pairing backup.")
        self.fingerprint=cert.fingerprint(hashes.SHA256()).hex()
        self.context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); self.context.minimum_version=ssl.TLSVersion.TLSv1_2
        self.context.load_cert_chain(certfile,keyfile)
        self.zc=None; self.info=None
    @staticmethod
    def write_private(path,data):
        import tempfile
        with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
            f.write(data); name=f.name
        os.replace(name,path)
    def revoke(self):
        self.close(); self.write_private(self.state/'token',secrets.token_hex(16).encode())
    def start(self,ip):
        self.listener=socket.socket(); self.listener.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1); self.listener.bind((ip,8765)); self.listener.listen(2); self.listener.settimeout(1); threading.Thread(target=self.run,daemon=True).start()
        from zeroconf import Zeroconf, ServiceInfo, IPVersion
        self.zc=Zeroconf(interfaces=[ip],ip_version=IPVersion.V4Only)
        self.info=ServiceInfo('_synapse._tcp.local.', 'Synapse-'+self.fingerprint[:12]+'._synapse._tcp.local.', addresses=[socket.inet_aton(ip)],port=8765,properties={'id':self.fingerprint},server='synapse-'+self.fingerprint[:12]+'.local.')
        self.zc.register_service(self.info)
    def close(self):
        self.discard_clipboard()
        self.stop_event.set()
        if self.zc:
            self.zc.close(); self.zc=None
        for s in (self.client,self.listener):
            if s:
                try: s.shutdown(socket.SHUT_RDWR)
                except OSError: pass
                s.close()
    def queue_clipboard(self,value):
        if not isinstance(value,str) or not 0<len(value.encode())<=65536:
            raise ValueError("Text must be between 1 byte and 64 KiB")

        with self.clipboard_lock:
            self.clipboard_pending=value

    def discard_clipboard(self):
        with self.clipboard_lock:
            self.clipboard_pending=None

    def exchange_clipboard(self,d,s):
        reply={"clipboard_v":1}
        if d.get("rdp_info")==1:reply["rdp_pin"]=getattr(self,"_syn_pin","")
        ticket=d.get("relay_ticket")
        if isinstance(ticket,str) and len(ticket)==36 and getattr(self,"relay_until",0)>time.monotonic()+6:
            reply["relay_ack"]=ticket

        if "clipboard" in d:
            reply["clipboard_ack"]=False

            try:
                encoded=d["clipboard"]

                if isinstance(encoded,str) and len(encoded)<=87384:
                    raw=base64.b64decode(encoded,validate=True)

                    if 0<len(raw)<=65536:
                        value=raw.decode("utf-8")
                        self.clipboard_received(value)
                        reply["clipboard_ack"]=True

            except (ValueError,TypeError):
                pass

        with self.clipboard_lock:
            pending=self.clipboard_pending

            if pending is not None:
                reply["clipboard"]=base64.b64encode(
                    pending.encode()).decode("ascii")
                self.clipboard_pending=None

        if d.get("phone_media_v")==1:
            state=d.get("phone_media",{})
            if not isinstance(state,dict):
                state={}

            with self.phone_media_lock:
                self.phone_media_state=state
                self.phone_media_updated=time.monotonic()

                command=self.phone_media_pending
                self.phone_media_pending=None

            if (state.get("available") is True and command
                    and command.get("player")==state.get("player")
                    and time.monotonic()-command.pop("queued",0)<8):
                reply["phone_media_v"]=1
                reply["phone_media_command"]=command

        if d.get("media_v")==1 and self.media is not None:
            self.media.execute(d.get("media_command"))

            # Give queued files priority over media-only replies.
            if ("clipboard" in d or pending is not None
                    or self.outgoing.empty()):
                reply["media_v"]=1
                reply["media"]=self.media.snapshot()

        if ("clipboard" not in d and pending is None
                and "media_v" not in reply
                and "relay_ack" not in reply and "rdp_pin" not in reply and "phone_media_v" not in reply):
            return False

        s.sendall((json.dumps(reply)+"\n").encode())
        return True

    def run(self):
        while not self.stop_event.is_set():
            try: raw,_=self.listener.accept()
            except socket.timeout: continue
            except OSError: break
            try:
                with raw:
                    raw.settimeout(8)
                    with self.context.wrap_socket(raw,server_side=True) as s:
                        with s.makefile('rb') as f:
                            if not hmac.compare_digest(f.readline(100).strip(),self.token.encode()): continue
                            self.client=s
                            s.settimeout(75)
                            self._syn_pin=rdp_pin()
                            s.sendall(b'OK\n'); self.notify('Connected; waiting for telemetry')
                            while not self.stop_event.is_set():
                                line=f.readline(160000)
                                if not line: break
                                d=json.loads(line)
                                if not isinstance(d,dict):break
                                if 'file' in d:
                                    self.receive_file(d, f, s); continue
                                level=int(d['battery']); charging=d['charging'] is True
                                if not -1<=level<=100: break
                                self.notify(f'Phone connected • Battery: {level if level>=0 else "unknown"}%'+(' • Charging' if charging else ''))
                                if d.get("notifications_v")==1:
                                    notices=d.get("notifications",[])
                                    if isinstance(notices,list):
                                        for label in notices[:5]:
                                            if isinstance(label,str) and 0<len(label)<=80:
                                                self.notification_received(label)
                                if d.get("clipboard_v")==1:
                                    if self.exchange_clipboard(d,s):
                                        continue
                                try: path=self.outgoing.get_nowait()
                                except queue.Empty: s.sendall(b'OK\n')
                                else:
                                    try:
                                        self.send_file(path,f,s)
                                    except (OSError,ValueError):
                                        self.record("Failed: transfer interrupted: "+Path(path).name)
                                        raise
            except (OSError,ValueError,KeyError,TypeError): pass
            finally:
                self.client=None
                with self.phone_media_lock:
                    self.phone_media_state={}
                    self.phone_media_pending=None
                    self.phone_media_updated=0
                if not self.stop_event.is_set(): self.notify('Waiting for phone')

    def progress(self, direction, name, count, size, start):
        rate=count/max(time.monotonic()-start,0.001)
        eta=(size-count)/max(rate,1)
        self.notify(f"{direction} {name}: {count*100/max(size,1):.0f}% • {rate/1048576:.2f} MiB/s • {eta:.0f}s left")
    def cancel(self):
        if self.receiving:
            self.receive_cancelled=True
        else:
            self.cancel_event.set()

    def record(self, message):
        with (self.state/"history.jsonl").open("a",encoding="utf-8") as out:
            out.write(json.dumps({"time":datetime.datetime.now().isoformat(),"message":message})+"\n")
        self.notify(message)

    BLOCK=1048576
    LIMIT=2**31

    @staticmethod
    def digest_file(path,length):
        digest=hashlib.sha256()
        with open(path,'rb') as source:
            remaining=length
            while remaining:
                chunk=source.read(min(32768,remaining))
                if not chunk:
                    raise OSError("File changed")
                digest.update(chunk)
                remaining-=len(chunk)
        return digest.hexdigest()

    def send_file(self,path,f,s):
        path=Path(path)
        self.save_retry(path,True)

        try:
            self._send_file(path,f,s)
        except Exception:
            self.save_retry(path,True)
            raise
        else:
            self.save_retry(path,False)

    def _send_file(self,path,f,s):
        self.cancel_event.clear()
        size=path.stat().st_size

        if size>self.LIMIT:
            s.sendall(b'OK\n')
            self.record("Failed: file exceeds 2 GiB")
            return

        identity=self.digest_file(path,size)

        offer={
            'file':path.name,
            'size':size,
            'sha256':identity,
            'resume':1
        }

        s.sendall((json.dumps(offer)+'\n').encode())

        reply=f.readline(200).strip()

        if reply==b'DECLINE':
            self.record("Declined: "+path.name)
            return

        parts=reply.split()

        if len(parts)!=3 or parts[0]!=b'READY':
            raise OSError("Resume negotiation failed")

        offset=int(parts[1])

        if not 0<=offset<=size:
            raise ValueError("Invalid resume offset")

        if self.digest_file(path,offset).encode()!=parts[2]:
            s.sendall(b'RESET\n')
            offset=0
        else:
            s.sendall(b'START\n')

        if f.readline(100).strip()!=b'ACK':
            raise OSError("Resume rejected")

        count=offset
        start=time.monotonic()

        if offset:
            self.notify(f"Resuming: {offset} bytes retained")

        with path.open('rb') as source:
            source.seek(offset)

            while count<size:
                if self.cancel_event.is_set():
                    s.sendall(b'CANCEL\n')
                    if f.readline(100).strip()!=b'CANCELLED':
                        raise OSError("Cancellation not confirmed")
                    self.record("Cancelled: "+path.name)
                    return

                boundary=min(size,count+self.BLOCK)

                while count<boundary:
                    chunk=source.read(min(32768,boundary-count))

                    if not chunk:
                        raise OSError("File changed")

                    s.sendall(base64.b64encode(chunk)+b'\n')
                    count+=len(chunk)
                    self.progress("Sending",path.name,count,size,start)

                reply=f.readline(100).strip()

                if reply==b'CANCELLED':
                    self.record("Cancelled: "+path.name)
                    return

                if reply!=b'ACK':
                    raise OSError("Checkpoint interrupted")

        if self.cancel_event.is_set():
            s.sendall(b'CANCEL\n')
            if f.readline(100).strip()!=b'CANCELLED':
                raise OSError("Cancellation not confirmed")
            self.record("Cancelled: "+path.name)
            return

        s.sendall(b'FINISH\n')
        reply=f.readline(100).strip()

        if reply==b'CANCELLED':
            self.record("Cancelled: "+path.name)
            return

        if reply!=b'DONE':
            raise OSError("Verification failed")

        self.record("Sent and verified: "+path.name)

    def receive_file(self,d,f,s):
        name=d['file']
        size=d['size']
        identity=d['sha256']

        if (
            not isinstance(name,str)
            or not name
            or name in ('.','..')
            or '/' in name
            or '\\' in name
            or not isinstance(size,int)
            or not 0<=size<=self.LIMIT
            or not isinstance(identity,str)
            or len(identity)!=64
            or any(c not in '0123456789abcdef' for c in identity)
            or d.get('resume')!=1
        ):
            raise ValueError("Invalid resume offer")

        if not self.approve(name,size):
            s.sendall(b'DECLINE\n')
            self.record("Declined: "+name)
            return

        dest=Path.home()/'Documents'/'Synapse'/'Received'
        dest.mkdir(parents=True,exist_ok=True)

        partials=dest/'.resume'
        partials.mkdir(mode=0o700,exist_ok=True)

        key=hashlib.sha256(
            f"{identity}:{size}:{name}".encode()
        ).hexdigest()

        tmp=partials/(key+'.part')
        tmp.touch(mode=0o600,exist_ok=True)

        self.receive_cancelled=False
        self.receiving=True

        try:
            with tmp.open('r+b') as out:
                if tmp.stat().st_size>size:
                    out.truncate(0)

                count=tmp.stat().st_size
                prefix=self.digest_file(tmp,count)

                s.sendall(f"READY {count} {prefix}\n".encode())

                command=f.readline(100).strip()

                if command==b'RESET':
                    out.truncate(0)
                    count=0
                elif command!=b'START':
                    raise OSError("Invalid resume command")

                out.seek(count)
                s.sendall(b'ACK\n')

                start=time.monotonic()

                if count:
                    self.notify(f"Resuming: {count} bytes retained")

                while count<size:
                    boundary=min(size,count+self.BLOCK)

                    while count<boundary:
                        raw=f.readline(50000).strip()

                        if raw==b'CANCEL':
                            out.close()
                            tmp.unlink(missing_ok=True)
                            s.sendall(b'CANCELLED\n')
                            self.record("Cancelled: "+name)
                            return

                        if not raw:
                            raise OSError("Connection interrupted")

                        chunk=base64.b64decode(raw,validate=True)

                        if not chunk or count+len(chunk)>boundary:
                            raise ValueError("Invalid chunk")

                        out.write(chunk)
                        count+=len(chunk)
                        self.progress("Receiving",name,count,size,start)

                    out.flush()
                    os.fsync(out.fileno())

                    if self.receive_cancelled:
                        out.close()
                        tmp.unlink(missing_ok=True)
                        s.sendall(b'CANCELLED\n')
                        self.record("Cancelled: "+name)
                        return

                    s.sendall(b'ACK\n')

                command=f.readline(100).strip()

                if command==b'CANCEL' or self.receive_cancelled:
                    out.close()
                    tmp.unlink(missing_ok=True)
                    s.sendall(b'CANCELLED\n')
                    self.record("Cancelled: "+name)
                    return

                if command!=b'FINISH':
                    raise OSError("Transfer interrupted")

            if self.digest_file(tmp,size)!=identity:
                tmp.unlink(missing_ok=True)
                s.sendall(b'BADHASH\n')
                raise ValueError("Checksum mismatch")

            self.receiving=False

            for i in range(10000):
                target=dest/(name if i==0 else f'{i}-{name}')

                try:
                    os.link(tmp,target)
                    break
                except FileExistsError:
                    continue
            else:
                raise OSError("Too many duplicates")

            tmp.unlink()
            s.sendall(b'DONE\n')
            self.record("Received and verified: "+target.name)

        except Exception:
            if self.receive_cancelled:
                tmp.unlink(missing_ok=True)
                self.record("Cancelled: "+name)
            else:
                self.record("Failed: partial retained: "+name)
            raise

        finally:
            self.receiving=False
            self.receive_cancelled=False

