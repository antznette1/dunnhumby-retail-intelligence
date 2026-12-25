"""Canonical analytical scopes shared by metrics and presentations."""

TEXT_SEGMENTS = {"department", "brand", "commodity_desc", "sub_commodity_desc"}


def normalise_segment(segment=None):
    """Match business category labels regardless of case or outer whitespace.

    Product identifiers are not case-normalised. Lists retain their
    membership semantics, so ordering and duplicates do not affect scope.
    """
    normalised = {}
    for key, value in (segment or {}).items():
        is_list = isinstance(value, (list, tuple))
        values = list(value) if is_list else [value]
        if key in TEXT_SEGMENTS:
            if any(not isinstance(v, str) or not v.strip() for v in values):
                raise ValueError(f"{key} must contain non-empty text.")
            values = [v.strip().upper() for v in values]
        if is_list:
            if not values:
                raise ValueError(f"{key} requires at least one value.")
            values = sorted(set(values), key=str)
        normalised[key] = values if is_list else values[0]
    return normalised


def scope_key(scope=None):
    """Compare equality and list-membership scopes independent of list order."""
    return {
        key: sorted(value if isinstance(value, (list, tuple)) else [value], key=str)
        for key, value in (scope or {}).items()
    }


def same_scope(left, right):
    return scope_key(left) == scope_key(right)


def split_scope(filters=None, segment=None):
    """Accept an unambiguous misplaced product field at the tool boundary.

    The semantic engine still enforces the registered filter/segment split.
    Conflicting restrictions are rejected instead of silently choosing one.
    """
    filters = dict(filters or {})
    segment = normalise_segment(segment)
    for key in TEXT_SEGMENTS | {"product_id"}:
        if key not in filters:
            continue
        value = normalise_segment({key: filters.pop(key)})[key]
        if key in segment and not same_scope({key: segment[key]}, {key: value}):
            raise ValueError(f"Conflicting restrictions for {key}.")
        segment[key] = value
    return filters, segment
