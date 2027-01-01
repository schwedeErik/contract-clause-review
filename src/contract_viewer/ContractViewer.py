# AUTO GENERATED FILE - DO NOT EDIT

import typing  # noqa: F401
from typing_extensions import TypedDict, NotRequired, Literal # noqa: F401
from dash.development.base_component import Component, _explicitize_args
try:
    from dash.types import NumberType  # noqa: F401
except ImportError:
    # Backwards compatibility for dash<=4.1.0
    if typing.TYPE_CHECKING:
        raise
    NumberType = typing.Union[  # noqa: F401
        typing.SupportsFloat, typing.SupportsInt, typing.SupportsComplex
    ]

ComponentSingleType = typing.Union[str, int, float, Component, None]
ComponentType = typing.Union[
    ComponentSingleType,
    typing.Sequence[ComponentSingleType],
]


class ContractViewer(Component):
    """A ContractViewer component.
Shows a contract, marks a passage in it and scrolls to it. Without a passage it says that no
clause was found. With a passage that is not in the contract it shows an error.

Keyword arguments:

- id (string; optional):
    The ID of this component, used to identify it in callbacks.

- end (number; optional):
    Index after the last character of the passage, counted as Python
    counts.

- label (string; default 'Contract text'):
    Name of the text region for screen readers.

- quote (string; optional):
    The text of the passage. If given, the viewer marks the position
    only if the contract has exactly this text there, and shows an
    error otherwise.

- start (number; optional):
    Index of the first character of the passage, counted as Python
    counts. Leave out `start` and `end` if there is no passage.

- text (string; required):
    The full text of the contract."""
    _children_props: typing.List[str] = []
    _base_nodes = ['children']
    _namespace = 'contract_viewer'
    _type = 'ContractViewer'


    def __init__(
        self,
        id: typing.Optional[typing.Union[str, dict]] = None,
        text: typing.Optional[str] = None,
        start: typing.Optional[typing.Union[NumberType]] = None,
        end: typing.Optional[typing.Union[NumberType]] = None,
        quote: typing.Optional[typing.Union[str]] = None,
        label: typing.Optional[str] = None,
        **kwargs
    ):
        self._prop_names = ['id', 'end', 'label', 'quote', 'start', 'text']
        self._valid_wildcard_attributes =            []
        self.available_properties = ['id', 'end', 'label', 'quote', 'start', 'text']
        self.available_wildcard_properties =            []
        _explicit_args = kwargs.pop('_explicit_args')
        _locals = locals()
        _locals.update(kwargs)  # For wildcard attrs and excess named props
        args = {k: _locals[k] for k in _explicit_args}

        for k in ['text']:
            if k not in args:
                raise TypeError(
                    'Required argument `' + k + '` was not specified.')

        super(ContractViewer, self).__init__(**args)

setattr(ContractViewer, "__init__", _explicitize_args(ContractViewer.__init__))
