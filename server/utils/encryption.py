from config import Config

Config()

import os

from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes


class AESGCMDecryptor:
    def __init__(self):
        self.algorithm = "aes-256-gcm"
        self.key_length = 32  # 256 bits
        self.iv_length = 16  # 128 bits
        self.tag_length = 16  # 128 bits
        self.iv_position = self.iv_length * 2
        self.tag_position = self.iv_position + (self.tag_length * 2)

        self.key = bytes.fromhex(Config.ENCRYPTION_KEY)

    def encrypt(self, plain_text: str | None):
        if not plain_text:
            return plain_text

        try:
            iv = os.urandom(self.iv_length)

            cipher = Cipher(
                algorithms.AES(self.key),
                modes.GCM(iv),
                backend=default_backend(),
            )
            encryptor = cipher.encryptor()

            ciphertext = encryptor.update(plain_text.encode("utf-8")) + encryptor.finalize()
            tag = encryptor.tag

            # Final format: IV + TAG + CIPHERTEXT (all hex)
            encrypted_hex = iv.hex() + tag.hex() + ciphertext.hex()

            return encrypted_hex

        except Exception as e:
            print(f"Encryption failed: {e}")
            return plain_text

    def decrypt(self, encrypted_text: str | None):
        if not encrypted_text:
            return encrypted_text

        try:
            iv = bytes.fromhex(encrypted_text[: self.iv_position])
            tag = bytes.fromhex(encrypted_text[self.iv_position : self.tag_position])
            ciphertext = bytes.fromhex(encrypted_text[self.tag_position :])

            cipher = Cipher(
                algorithms.AES(self.key),
                modes.GCM(iv, tag),
                backend=default_backend(),
            )
            decryptor = cipher.decryptor()

            decrypted = decryptor.update(ciphertext) + decryptor.finalize()
            return decrypted.decode("utf-8")

        except Exception as e:
            print(f"Decryption failed, returning original value: {e}")
            return encrypted_text


decryptor = AESGCMDecryptor()
