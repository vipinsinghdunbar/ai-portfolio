"""Gold-label review for the P1 evaluation sets (P1-D3).

The generator writes each layout template's gold mapping as a draft. A person with the
approver role reviews it and approves or rejects it; every decision is stored with an audit
event. ``apply`` then marks dataset items ``approved`` only where the approved hash still
matches the gold mapping in the item, so a changed template falls back to draft.
"""
