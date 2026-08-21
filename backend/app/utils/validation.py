import re
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, field_validator, ValidationError


class ValidationErrorDetail(BaseModel):
    field: str
    message: str
    value: Any = None


def validate_required_fields(data: Dict[str, Any], required: List[str]) -> List[ValidationErrorDetail]:
    errors = []
    for field in required:
        if field not in data or data[field] is None or data[field] == "":
            errors.append(ValidationErrorDetail(field=field, message="Field is required"))
    return errors


def validate_positive_amount(amount: Any, field_name: str = "amount") -> List[ValidationErrorDetail]:
    errors = []
    try:
        val = float(amount)
        if val <= 0:
            errors.append(ValidationErrorDetail(field=field_name, message="Must be positive", value=amount))
    except (TypeError, ValueError):
        errors.append(ValidationErrorDetail(field=field_name, message="Must be a valid number", value=amount))
    return errors


def validate_currency_code(code: Any, field_name: str = "currency") -> List[ValidationErrorDetail]:
    errors = []
    if not isinstance(code, str) or not re.match(r"^[A-Z]{3}$", code):
        errors.append(ValidationErrorDetail(field=field_name, message="Must be a valid 3-letter currency code", value=code))
    return errors


def validate_email(email: Any, field_name: str = "email") -> List[ValidationErrorDetail]:
    errors = []
    if not isinstance(email, str) or not re.match(r"^[^@]+@[^@]+\.[^@]+$", email):
        errors.append(ValidationErrorDetail(field=field_name, message="Must be a valid email address", value=email))
    return errors


def validate_enum(value: Any, allowed: List[str], field_name: str) -> List[ValidationErrorDetail]:
    errors = []
    if value not in allowed:
        errors.append(ValidationErrorDetail(
            field=field_name,
            message=f"Must be one of: {', '.join(allowed)}",
            value=value
        ))
    return errors


def validate_confidence_score(score: Any, field_name: str = "confidence") -> List[ValidationErrorDetail]:
    errors = []
    try:
        val = float(score)
        if not (0.0 <= val <= 1.0):
            errors.append(ValidationErrorDetail(field=field_name, message="Must be between 0.0 and 1.0", value=score))
    except (TypeError, ValueError):
        errors.append(ValidationErrorDetail(field=field_name, message="Must be a valid number", value=score))
    return errors


def validate_pydantic_model(model_class: type[BaseModel], data: Dict[str, Any]) -> List[ValidationErrorDetail]:
    try:
        model_class(**data)
        return []
    except ValidationError as e:
        return [
            ValidationErrorDetail(field=".".join(str(loc) for loc in err["loc"]), message=err["msg"], value=err.get("input"))
            for err in e.errors()
        ]


def sanitize_string(value: Any, max_length: int = 1000) -> str:
    if value is None:
        return ""
    s = str(value).strip()
    return s[:max_length]


def validate_json_structure(data: Any, required_keys: List[str]) -> List[ValidationErrorDetail]:
    errors = []
    if not isinstance(data, dict):
        errors.append(ValidationErrorDetail(field="root", message="Must be a JSON object", value=data))
        return errors
    for key in required_keys:
        if key not in data:
            errors.append(ValidationErrorDetail(field=key, message="Required key missing"))
    return errors