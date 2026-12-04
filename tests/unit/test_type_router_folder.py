import os, sys, tempfile
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../components/apphub")))
from type_router import AppTypeRouter


def test_folder_is_reported_not_raised():
    with tempfile.TemporaryDirectory() as folder:
        result = AppTypeRouter.identify_type(folder)
    assert "folder" in result["error"]
