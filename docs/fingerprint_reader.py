"""Ciclo de conexión para lectores USB de la familia ZKFinger."""


class ZkFingerReader:
    def __init__(self, factory, index):
        if index < 0:
            raise ValueError('ZKFINGER_DEVICE_INDEX debe ser mayor o igual a 0.')
        self.index = index
        self.sdk = factory()
        self.initialized = False
        self.opened = False

    def connected(self):
        if not self.opened:
            return False
        try:
            if self.sdk.GetDeviceCount() > self.index:
                return True
        except Exception:
            pass
        self.mark_disconnected()
        return False

    def mark_disconnected(self):
        if self.opened:
            try:
                self.sdk.CloseDevice()
            except Exception:
                pass
        self.opened = False

    def connect(self):
        """Devuelve True si abrió el dispositivo y requiere recargar plantillas."""
        if self.connected():
            return False
        if not self.initialized:
            self.sdk.Init()
            self.initialized = True
        if self.sdk.GetDeviceCount() <= self.index:
            raise RuntimeError('No se encontró un lector ZKFinger en el puerto configurado.')
        self.sdk.OpenDevice(self.index)
        self.opened = True
        return True
