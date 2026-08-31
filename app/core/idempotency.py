"""
IdempotencyKey — value object for CONTEXT.md:35 (Primitive Obsession fix)
Wraps sha256(variantId:slotId) so idempotencyKey is not a bare string.
"""
import hashlib
from dataclasses import dataclass

@dataclass(frozen=True)
class IdempotencyKey:
    value: str

    @classmethod
    def of(cls, variant_id: str, slot_id: str) -> "IdempotencyKey":
        raw = f"{variant_id}:{slot_id}".encode()
        return cls(hashlib.sha256(raw).hexdigest())

    def __str__(self) -> str:
        return self.value

    def __hash__(self) -> int:
        return hash(self.value)
