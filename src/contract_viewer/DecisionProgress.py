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


class DecisionProgress(Component):
    """A DecisionProgress component.
Shows how many answers the visitor has decided and where the decisions are kept, and resets them
after a confirmation.

Keyword arguments:

- id (string; optional):
    The ID of this component, used to identify it in callbacks.

- answerIds (list of strings; required):
    The ids of all answers that can be decided."""
    _children_props: typing.List[str] = []
    _base_nodes = ['children']
    _namespace = 'contract_viewer'
    _type = 'DecisionProgress'


    def __init__(
        self,
        id: typing.Optional[typing.Union[str, dict]] = None,
        answerIds: typing.Optional[typing.Sequence[str]] = None,
        **kwargs
    ):
        self._prop_names = ['id', 'answerIds']
        self._valid_wildcard_attributes =            []
        self.available_properties = ['id', 'answerIds']
        self.available_wildcard_properties =            []
        _explicit_args = kwargs.pop('_explicit_args')
        _locals = locals()
        _locals.update(kwargs)  # For wildcard attrs and excess named props
        args = {k: _locals[k] for k in _explicit_args}

        for k in ['answerIds']:
            if k not in args:
                raise TypeError(
                    'Required argument `' + k + '` was not specified.')

        super(DecisionProgress, self).__init__(**args)

setattr(DecisionProgress, "__init__", _explicitize_args(DecisionProgress.__init__))
