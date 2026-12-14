def flag_checks(snapshot, changed_activity_ids):
    """
    Return quality checks affected by changed activities.
    """

    changed_ids = set(changed_activity_ids)

    affected_checks = []

    for check in snapshot["quality_checks"]:

        check_activity_ids = set(check["activity_ids"])

        if changed_ids.intersection(check_activity_ids):
            affected_checks.append(check)

    return affected_checks