import os
import tempfile

# Musi się wykonać przed importem app: konfiguracja czyta środowisko przy imporcie.
os.environ["RCP_DATA_DIR"] = tempfile.mkdtemp(prefix="rcp-test-")
os.environ["RCP_ADMIN_USER"] = "admin"
os.environ["RCP_ADMIN_PASSWORD"] = "zażółć"
os.environ["RCP_SYNC_INTERVAL_MINUTES"] = "0"
os.environ["RCP_MOCK_MODE"] = "false"
