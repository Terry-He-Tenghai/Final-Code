"""Provenance is descriptive, not a claim of stage-specific efficacy."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Evidence:
    rule: str
    reference: str
    strength: str
    validation: str = "unvalidated_for_this_system"


RULES = (
    Evidence("music_may_improve_subjective_sleep_quality", "Jespersen et al. 2022, Cochrane CD010459", "systematic_review"),
    Evidence("avoid_unnecessary_arousal", "Dickson & Schubert 2019, Sleep Medicine 63:142-150", "indirect_mechanism"),
    Evidence("individual_preferences_matter", "Scarratt et al. 2023, PLOS ONE, sleep playlist audio features", "observational"),
    Evidence("n1_reduce_new_onsets", "SomnoSync stage-dependent design hypothesis", "exploratory"),
    Evidence("n2_n3_default_silence", "SomnoSync conservative design hypothesis", "exploratory"),
)


def validate_registry():
    if len({r.rule for r in RULES}) != len(RULES) or any(not r.reference or not r.strength for r in RULES):
        raise ValueError("Invalid evidence registry")
