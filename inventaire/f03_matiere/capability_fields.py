"""Explicit capability schemas and overrides; no executable catalogue entries.

Each caller declares supported fields and units (unit strings are labels, not
conversions). Overrides including zero are authoritative for the result only.
This helper neither allocates resources nor executes the declared services.
"""
from dataclasses import dataclass
from collections.abc import Mapping
from ..numeric import scalar


def label(value):
    if not isinstance(value,str) or not value or value.strip()!=value:
        raise ValueError('invalid label')
    return value


@dataclass(frozen=True)
class Field:
    kind: str
    unit: str | None = None
    minimum: float | None = None
    maximum: float | None = None

    def __post_init__(self):
        if self.kind not in ('number','flag','label','rates'):
            raise ValueError('unknown field kind')
        if self.unit is not None:
            label(self.unit)
        for key in ('minimum','maximum'):
            x=getattr(self,key)
            if x is not None:
                if self.kind not in ('number','rates'):
                    raise ValueError('bounds require numeric field')
                object.__setattr__(self,key,scalar(x))
        if self.minimum is not None and self.maximum is not None and self.minimum>self.maximum:
            raise ValueError('inverted bounds')

    def number(self,value):
        x=scalar(value)
        if (self.minimum is not None and x<self.minimum) or (self.maximum is not None and x>self.maximum):
            raise ValueError('field outside bounds')
        return x

    def validate(self,value):
        if self.kind=='number': return self.number(value)
        if self.kind=='label': return label(value)
        if self.kind=='flag':
            if type(value) is not bool: raise TypeError('expected boolean')
            return value
        if not isinstance(value,Mapping): raise TypeError('expected rate mapping')
        return {label(k):self.number(v) for k,v in value.items()}


def resolve(schema,base,overrides=None):
    if any(not isinstance(f,Field) for f in schema.values()):
        raise TypeError('schema requires Field values')
    for key in schema: label(key)
    result={}
    for layer in (base,overrides if overrides is not None else {}):
        if not isinstance(layer,Mapping): raise TypeError('expected declaration mapping')
        for key,value in layer.items():
            if key not in schema: raise ValueError('unknown capability: '+str(key))
            result[key]=schema[key].validate(value)
    return result
