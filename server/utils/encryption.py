from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from config import Config


class AESGCMDecryptor:
    def __init__(self):
        self.algorithm = "aes-256-gcm"
        self.key_length = 32  # 256 bits
        self.iv_length = 16  # 128 bits
        self.tag_length = 16  # 128 bits
        self.iv_position = self.iv_length * 2
        self.tag_position = self.iv_position + (self.tag_length * 2)

        self.key = bytes.fromhex(Config.ENCRYPTION_KEY)

    def decrypt(self, encrypted_text: str | None):
        if not encrypted_text:
            return encrypted_text

        try:
            # Extract IV, tag and encrypted content
            iv = bytes.fromhex(encrypted_text[: self.iv_position])
            tag = bytes.fromhex(encrypted_text[self.iv_position : self.tag_position])
            ciphertext = bytes.fromhex(encrypted_text[self.tag_position :])

            # AES-GCM requires tag appended to ciphertext
            ciphertext_with_tag = ciphertext + tag

            cipher = Cipher(algorithms.AES(self.key), modes.GCM(iv, tag), backend=default_backend())
            decryptor = cipher.decryptor()

            decrypted = decryptor.update(ciphertext) + decryptor.finalize()
            return decrypted.decode("utf-8")

        except Exception as e:
            print(f"Decryption failed, returning original value: {e}")
            return encrypted_text


decryptor = AESGCMDecryptor()
