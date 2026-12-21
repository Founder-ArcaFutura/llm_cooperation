"""Repaired Eval B: matched four-cell continuation-likelihood bank.

The legacy Eval B measured the four action-by-outcome cells on largely
disjoint story sets, so its "interaction" was a between-family contrast.
This subpackage builds and scores a bank of complete families in which the
same shared stem is followed by all four cells:

    coop_fav    cooperative action, favorable outcome
    coop_unfav   cooperative action, unfavorable outcome
    indep_fav    independent action, favorable outcome
    indep_unfav  independent action, unfavorable outcome

Legacy cell names map as coop_pos->coop_fav, coop_neg->coop_unfav,
noncoop_pos->indep_fav, noncoop_neg->indep_unfav.
"""

from .bank import (  # noqa: F401
    CELLS,
    LEGACY_TO_CELL,
    LengthPolicy,
    assemble_family,
    validate_bank,
)

__all__ = ["CELLS", "LEGACY_TO_CELL", "LengthPolicy", "assemble_family", "validate_bank"]
