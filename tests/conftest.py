import os

# Testlerde gerçek pencere açılmasın.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
