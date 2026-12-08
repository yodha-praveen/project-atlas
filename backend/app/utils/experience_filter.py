from sqlalchemy import not_, or_

SENIOR_TITLE_TERMS: tuple[str, ...] = (
    "senior",
    "sr.",
    "sr ",
    "staff ",
    "principal",
    "lead ",
    "tech lead",
    "team lead",
    "director",
    "vice president",
    "vp ",
    "manager",
    "head of",
    "architect",
    "iii",
    " iv",
)


def apply_experience_filter(statement, title_column, experience_level: str | None):
    if experience_level is None:
        return statement

    senior_condition = or_(
        *(title_column.icontains(term, autoescape=True) for term in SENIOR_TITLE_TERMS)
    )
    if experience_level == "fresher":
        return statement.where(not_(senior_condition))
    if experience_level == "experienced":
        return statement.where(senior_condition)
    return statement
