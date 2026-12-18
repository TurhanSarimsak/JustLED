"""PyInstaller giriş noktası: paketlenmiş JustLED.exe bu dosyayı çalıştırır."""

import sys

from justled.app import main

if __name__ == "__main__":
    sys.exit(main())
