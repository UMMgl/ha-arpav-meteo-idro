# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Gianluca Nardin (@UMMgl)
"""Configuration shared by the tests.

The Home Assistant fixtures (``hass``, ``enable_custom_integrations``, ...) come from
``pytest-homeassistant``, the test package published by Home Assistant core, whose
pytest plugin loads automatically: it must not be registered here (its bootstrap
hook runs before conftest files are imported). The Home Assistant test modules skip
themselves on systems without ``fcntl`` (e.g. Windows), where only the parser tests run.
"""
