import hmac


class ClientStateValidator:
    def __init__(self, secret: str) -> None:
        self._secret = secret.encode("utf-8")

    def is_valid(self, client_state: str) -> bool:
        if not client_state:
            return False
        if hmac.compare_digest(self._secret.decode("utf-8"), client_state):
            return True
        expected = hmac.new(self._secret, b"sharepoint-webhook", digestmod="sha256").hexdigest()[:32]
        return hmac.compare_digest(expected, client_state)
