"""GreenPulse AI - ML phase 2 (offline, reproducible analysis pipeline).

Kept separate from ``app``: the pipeline trains and validates the models offline and saves
its outputs to backend/data/ml, which the API (app/engine.py) only reads.
"""
