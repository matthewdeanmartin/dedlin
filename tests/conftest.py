import pytest
from hypothesis import settings

from dedlin.history_feature import STATE_DIR_VARIABLE

# A busy computer is not a bug. Without this, any property test can fail at random for being slow.
settings.register_profile("dedlin", deadline=None)
settings.load_profile("dedlin")


@pytest.fixture(autouse=True, scope="session")
def _keep_history_out_of_the_real_home(tmp_path_factory):
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv(STATE_DIR_VARIABLE, str(tmp_path_factory.mktemp("state")))
        yield
