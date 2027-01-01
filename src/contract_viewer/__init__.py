"""The contract viewer as a Dash component.

The other files in this folder are built from `viewer/`. Change them there and run `make viewer`.
"""

from importlib.metadata import version

from contract_viewer.ContractViewer import ContractViewer

__all__ = ["ContractViewer"]

# Dash reads these three names to put the files on every page. The version is part of their URL.
__version__ = version("clause-review")
_js_dist = [
    {"relative_package_path": "contract_viewer.min.js", "namespace": "contract_viewer"},
]
_css_dist = [
    {"relative_package_path": "contract_viewer.css", "namespace": "contract_viewer"},
]
