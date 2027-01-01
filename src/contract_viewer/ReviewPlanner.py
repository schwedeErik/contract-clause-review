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


class ReviewPlanner(Component):
    """A ReviewPlanner component.
Shows how many errors a person finds who checks only some answers, the lowest confidence first.
The visitor moves a point on the curve, or the slider below it, and opens these answers.

Keyword arguments:

- id (string; optional):
    The ID of this component, used to identify it in callbacks.

- clauses (list of dicts; required):
    Each clause type with the confidences of its right and of its
    wrong answers.

    `clauses` is a list of dicts with keys:

    - name (string; required)

    - right (list of numbers; required)

    - wrong (list of numbers; required)

- figure (dict; optional):
    The look of the chart: a Plotly figure with the traces `random`,
    `checked`, `random-checked`, `curve`, `stem` and `point`, which
    this component fills with data. Nothing is drawn without it.

- opened (string; optional):
    The address that the visitor has just asked for. Set it to `None`
    after going there.

- reviewPath (string; required):
    The address of the page that lists the answers."""
    _children_props: typing.List[str] = []
    _base_nodes = ['children']
    _namespace = 'contract_viewer'
    _type = 'ReviewPlanner'
    Clauses = TypedDict(
        "Clauses",
            {
            "name": str,
            "right": typing.Sequence[NumberType],
            "wrong": typing.Sequence[NumberType]
        }
    )


    def __init__(
        self,
        id: typing.Optional[typing.Union[str, dict]] = None,
        clauses: typing.Optional[typing.Sequence["Clauses"]] = None,
        figure: typing.Optional[dict] = None,
        reviewPath: typing.Optional[str] = None,
        opened: typing.Optional[typing.Union[str]] = None,
        **kwargs
    ):
        self._prop_names = ['id', 'clauses', 'figure', 'opened', 'reviewPath']
        self._valid_wildcard_attributes =            []
        self.available_properties = ['id', 'clauses', 'figure', 'opened', 'reviewPath']
        self.available_wildcard_properties =            []
        _explicit_args = kwargs.pop('_explicit_args')
        _locals = locals()
        _locals.update(kwargs)  # For wildcard attrs and excess named props
        args = {k: _locals[k] for k in _explicit_args}

        for k in ['clauses', 'reviewPath']:
            if k not in args:
                raise TypeError(
                    'Required argument `' + k + '` was not specified.')

        super(ReviewPlanner, self).__init__(**args)

setattr(ReviewPlanner, "__init__", _explicitize_args(ReviewPlanner.__init__))
