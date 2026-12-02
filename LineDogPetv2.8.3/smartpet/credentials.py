"""Local OS credential storage, shared with the retired remote archive."""
import hashlib


class CredentialVault:
    def __init__(self, profile, url):
        self.account = hashlib.sha256((profile+"|"+url).encode()).hexdigest()

    def read(self):
        try:
            return self.backend().get_password("LineDogPet.Remote",self.account) or ""
        except Exception:
            return ""

    def write(self, token):
        try:
            import keyring
            backend=self.backend()
            if token:
                backend.set_password("LineDogPet.Remote",self.account,token)
            else:
                try:
                    backend.delete_password("LineDogPet.Remote",self.account)
                except keyring.errors.PasswordDeleteError:
                    pass
            return True
        except Exception:
            return False

    @staticmethod
    def backend():
        import os
        if os.name=="nt":
            from keyring.backends.Windows import WinVaultKeyring
            return WinVaultKeyring()
        import keyring
        backend=keyring.get_keyring()
        if "plaintext" in type(backend).__name__.lower():
            raise RuntimeError("不允许明文凭据库")
        return backend
