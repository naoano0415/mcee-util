"""GUI application assembled from feature-specific mixins."""

from .ui_base import AppBaseMixin
from .ui_home import HomeMixin
from .ui_packs import PacksMixin
from .ui_world import WorldMixin
from .ui_settings import SettingsMixin


class MCEEUtilApp(
    AppBaseMixin,
    HomeMixin,
    PacksMixin,
    WorldMixin,
    SettingsMixin,
):
    """Main MCEE Util window."""
