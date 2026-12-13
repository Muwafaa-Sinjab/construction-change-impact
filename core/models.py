# Shared constants and helper functions
import copy
import json

STATUSES = ["DRAFT", "ANALYSED", "APPROVED", "REJECTED", "NEEDS_REANALYSIS"]
OP_TYPES = ["CHANGE_DURATION", "CHANGE_MATERIAL_COST", "CHANGE_RESOURCE", "ADD_ACTIVITY"]


def load_sample(path="data/sample_project.json") -> dict:
    with open(path, encoding="utf-8") as file:
        return json.load(file)


def copy_snapshot(snapshot: dict) -> dict:
    # deep copy: changing the copy never changes the original
    return copy.deepcopy(snapshot)