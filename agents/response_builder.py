FRIENDLY_MESSAGES = {
    "NOT_IN_DB": "This information isn't available in the current database.",
    "AMBIGUOUS": "Your question could mean a few things. Could you be more specific?",
    "NO_RESULTS": "No records found matching your criteria.",
    "DB_ERROR": "There was a database issue. Please try again.",
    "OUT_OF_SCOPE": "I can only answer questions about university data and policies.",
}

def build_response(success: bool, route: str, reason: str = None, message: str = None, data: any = None) -> dict:
    """
    Standardize the response payload.
    Never show raw errors to the user.
    """
    if not success and not message and reason in FRIENDLY_MESSAGES:
        message = FRIENDLY_MESSAGES[reason]
        
    return {
        "success": success,
        "route": route,
        "reason": reason,
        "message": message,
        "data": data
    }
